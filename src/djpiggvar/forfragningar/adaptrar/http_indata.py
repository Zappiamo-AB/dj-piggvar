"""Indata till en bokningsförfrågan från HTTP, som JSON eller formulär (T064, data-model §5).

Pydantic kontrollerar formen med gränserna från domänens värdeobjekt. Prisförfrågans fält
läses av Prissättning. Alla fel samlas och anges per fält med ett text-id i språkfilen
(US2-5, US2-8). Tomma fält räknas som att fältet saknas, eftersom ett formulär skickar
tomma fält som tom text.
"""

from collections.abc import Mapping

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from djpiggvar.forfragningar.doman.referens import Referens
from djpiggvar.forfragningar.doman.varden import (
    ADRESS_MAX,
    ANTAL_GASTER_MAX,
    ANTAL_GASTER_MIN,
    EPOST_MAX,
    FAKTURAADRESS_MAX,
    FAKTURAREFERENS_MAX,
    FORETAGSNAMN_MAX,
    FRITEXT_MAX,
    NAMN_MAX,
    TELEFON_MONSTER,
    Eventuppgifter,
    Faktureringsuppgifter,
    Forfragningsuppgifter,
    Kontaktuppgifter,
    Kundtyp,
    ar_giltig_epost,
)
from djpiggvar.forfragningar.tillampning.inskick import Inskick
from djpiggvar.gemensamt.doman.organisationsnummer import (
    ORGANISATIONSNUMMER_MONSTER,
    FelKontrollsiffra,
    OgiltigtOrganisationsnummer,
    Organisationsnummer,
)
from djpiggvar.prissattning import Faltfel, OgiltigPrisforfragan, Prisforfragan, las_prisforfragan

FALTEN = (
    "namn",
    "epost",
    "telefon",
    "kundtyp",
    "foretagsnamn",
    "organisationsnummer",
    "fakturaadress",
    "fakturareferens",
    "faktura_epost",
    "adress",
    "antal_gaster",
    "fritext",
    "samtycke",
)
"""Förfrågans egna fält, i formulärets ordning. Felen anges i den här ordningen."""

FAKTURAFALTEN = frozenset(
    {"foretagsnamn", "organisationsnummer", "fakturaadress", "fakturareferens", "faktura_epost"}
)
"""Fälten som bara gäller företag. För en privatperson ignoreras de (FR-045)."""

ORGANISATIONSNUMMER_KONTROLLSIFFRA = "fel.forfragan.organisationsnummer_kontrollsiffra"
"""Texten när organisationsnumret har rätt format men fel kontrollsiffra (T250, R38 punkt 4)."""

FORFRAGAN_FELTEXTER = frozenset(
    {f"fel.forfragan.{falt}" for falt in FALTEN} | {ORGANISATIONSNUMMER_KONTROLLSIFFRA}
)


FALTREGLER: Mapping[str, Mapping[str, str | int]] = {
    "namn": {"maxlength": NAMN_MAX},
    "epost": {"maxlength": EPOST_MAX},
    "telefon": {"pattern": TELEFON_MONSTER.removeprefix("^").removesuffix("$")},
    "foretagsnamn": {"maxlength": FORETAGSNAMN_MAX},
    "organisationsnummer": {"pattern": ORGANISATIONSNUMMER_MONSTER},
    "fakturaadress": {"maxlength": FAKTURAADRESS_MAX},
    "fakturareferens": {"maxlength": FAKTURAREFERENS_MAX},
    "faktura_epost": {"maxlength": EPOST_MAX},
    "adress": {"maxlength": ADRESS_MAX},
    "antal_gaster": {"min": ANTAL_GASTER_MIN, "max": ANTAL_GASTER_MAX},
    "fritext": {"maxlength": FRITEXT_MAX},
}
"""Reglerna som mallen skriver ut som HTML-attribut (research R38 punkt 5). Gränserna finns
bara i domänen. Kontrollsiffran går inte att uttrycka som attribut och prövas bara av servern."""


class OgiltigForfragan(ValueError):
    """Förfrågan har fel i ett eller flera fält. Inget sparas och inget skickas."""

    def __init__(self, fel: tuple[Faltfel, ...]) -> None:
        super().__init__(", ".join(f"{f.falt}: {f.text_id}" for f in fel))
        self.fel = fel


class ForfraganIndata(BaseModel):
    """Förfrågans egna fält i `contracts/api.openapi.yaml` (Bokningsforfragan)."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True, frozen=True)

    namn: str = Field(max_length=NAMN_MAX)
    epost: str
    telefon: str = Field(pattern=TELEFON_MONSTER)
    kundtyp: Kundtyp
    foretagsnamn: str | None = Field(default=None, max_length=FORETAGSNAMN_MAX)
    organisationsnummer: str | None = None
    fakturaadress: str | None = Field(default=None, max_length=FAKTURAADRESS_MAX)
    fakturareferens: str | None = Field(default=None, max_length=FAKTURAREFERENS_MAX)
    faktura_epost: str | None = None
    adress: str = Field(max_length=ADRESS_MAX)
    antal_gaster: int | None = Field(default=None, ge=ANTAL_GASTER_MIN, le=ANTAL_GASTER_MAX)
    fritext: str | None = Field(default=None, max_length=FRITEXT_MAX)
    samtycke: bool

    @field_validator("epost", "faktura_epost")
    @classmethod
    def _giltig_epost(cls, epost: str | None) -> str | None:
        if epost is not None and not ar_giltig_epost(epost):
            raise ValueError("ogiltig e-postadress")
        return epost

    @field_validator("samtycke")
    @classmethod
    def _samtycke_kravs(cls, samtycke: bool) -> bool:
        if not samtycke:
            raise ValueError("samtycke krävs")
        return samtycke


def las_bokningsforfragan(data: Mapping[str, object]) -> Inskick:
    """Inskicket från JSON eller formulär. Kastar OgiltigForfragan med alla fel per fält."""
    ifyllda = _ifyllda_falt(data)
    fel = _fel_i_prisforfragan(ifyllda) + _fel_i_forfragan(ifyllda)
    if fel:
        raise OgiltigForfragan(fel)
    indata = ForfraganIndata.model_validate(ifyllda)
    return _inskick(indata, las_prisforfragan(ifyllda), ifyllda)


def _ifyllda_falt(data: Mapping[str, object]) -> dict[str, object]:
    """Fälten som är ifyllda och gäller kundtypen.

    Tomma fält räknas som att fältet saknas. Faktureringsfälten tas bort för andra än
    företag, eftersom gruppen alltid syns utan JavaScript och en privatperson kan råka
    fylla i den (FR-045).
    """
    ifyllda = {
        falt: varde
        for falt, varde in data.items()
        if not (isinstance(varde, str) and not varde.strip())
    }
    if ifyllda.get("kundtyp") == "foretag":
        return ifyllda
    return {falt: varde for falt, varde in ifyllda.items() if falt not in FAKTURAFALTEN}


def _fel_i_prisforfragan(data: Mapping[str, object]) -> tuple[Faltfel, ...]:
    try:
        las_prisforfragan(data)
    except OgiltigPrisforfragan as fel:
        return fel.fel
    return ()


def _fel_i_forfragan(data: Mapping[str, object]) -> tuple[Faltfel, ...]:
    """Ett fel per fält som har fel form eller saknas, i formulärets ordning."""
    felaktiga = _felaktiga_falt(data)
    if data.get("kundtyp") == "foretag":
        felaktiga |= _saknade_foretagsuppgifter(data)
    return tuple(Faltfel(falt, _text_id(falt, data)) for falt in FALTEN if falt in felaktiga)


def _text_id(falt: str, data: Mapping[str, object]) -> str:
    """Texten för fältets fel. Organisationsnumret har en egen text för kontrollsiffran."""
    if falt == "organisationsnummer" and _fel_kontrollsiffra(data.get(falt)):
        return ORGANISATIONSNUMMER_KONTROLLSIFFRA
    return f"fel.forfragan.{falt}"


def _felaktiga_falt(data: Mapping[str, object]) -> set[str]:
    try:
        ForfraganIndata.model_validate(data)
    except ValidationError as fel:
        return {str(detalj["loc"][0]) for detalj in fel.errors() if detalj["loc"]}
    return set()


def _saknade_foretagsuppgifter(data: Mapping[str, object]) -> set[str]:
    """Företagsnamn, fakturaadress och ett giltigt organisationsnummer krävs för företag."""
    saknade = {falt for falt in ("foretagsnamn", "fakturaadress") if falt not in data}
    if not _ar_giltigt_organisationsnummer(data.get("organisationsnummer")):
        saknade.add("organisationsnummer")
    return saknade


def _fel_kontrollsiffra(text: object) -> bool:
    """Sant när numret har rätt format men kontrollsiffran stämmer inte."""
    if not isinstance(text, str):
        return False
    try:
        Organisationsnummer.fran_text(text)
    except FelKontrollsiffra:
        return True
    except OgiltigtOrganisationsnummer:
        return False
    return False


def _ar_giltigt_organisationsnummer(text: object) -> bool:
    if not isinstance(text, str):
        return False
    try:
        Organisationsnummer.fran_text(text)
    except OgiltigtOrganisationsnummer:
        return False
    return True


def _inskick(
    indata: ForfraganIndata, prisforfragan: Prisforfragan, data: Mapping[str, object]
) -> Inskick:
    uppgifter = Forfragningsuppgifter(
        kontakt=Kontaktuppgifter(
            namn=indata.namn, epost=indata.epost, telefon=indata.telefon, kundtyp=indata.kundtyp
        ),
        fakturering=_fakturering(indata),
        event=Eventuppgifter.fran_prisforfragan(
            prisforfragan,
            adress=indata.adress,
            antal_gaster=indata.antal_gaster,
            fritext=indata.fritext,
        ),
        samtycke=indata.samtycke,
    )
    return Inskick(
        uppgifter=uppgifter,
        prisforfragan=prisforfragan,
        visad_summa_inkl_moms=_visad_summa(data.get("visad_summa_inkl_moms")),
        prisversion=_prisversion(data.get("prisversion")),
        webbplats=_honeypot(data.get("webbplats")),
        skicka_igen=_skicka_igen(data.get("skicka_igen")),
    )


# Jämförelsefälten, honeypot-fältet och `skicka_igen` läses utan valideringsfel. De är inga
# uppgifter som besökaren ska rätta: summan och prisversionen används bara för att jämföra
# (research R10), spam ska få samma tysta svar som ett lyckat inskick (research R7, US2-7),
# och ett `skicka_igen` utanför referensmönstret ger frågan som vanligt (ägarens beslut
# 2026-12-13, T070).


def _visad_summa(varde: object) -> int | None:
    """Ett heltal, från JSON eller som siffror i formuläret. Annars räknas summan som saknad."""
    if isinstance(varde, bool):
        return None
    if isinstance(varde, int):
        return varde
    if isinstance(varde, str) and varde.strip().isdecimal():
        return int(varde)
    return None


def _prisversion(varde: object) -> str | None:
    """Prisversionen om den är text. Annars räknas den som saknad."""
    if isinstance(varde, str):
        return varde.strip()
    return None


def _honeypot(varde: object) -> str:
    """Honeypot-fältets innehåll. Allt som inte är tomt eller null räknas som ifyllt."""
    if varde is None:
        return ""
    if isinstance(varde, str):
        return varde.strip()
    return str(varde)


def _skicka_igen(varde: object) -> Referens | None:
    """Referensen som besökaren har svarat ja på (FR-056). Annars räknas fältet som saknat."""
    if not isinstance(varde, str):
        return None
    try:
        return Referens(varde)
    except ValueError:
        return None


def _fakturering(indata: ForfraganIndata) -> Faktureringsuppgifter | None:
    """Faktureringsuppgifterna för ett företag. Fälten är redan kontrollerade."""
    if indata.kundtyp != "foretag":
        return None
    return Faktureringsuppgifter(
        foretagsnamn=indata.foretagsnamn or "",
        organisationsnummer=Organisationsnummer.fran_text(indata.organisationsnummer or ""),
        fakturaadress=indata.fakturaadress or "",
        fakturareferens=indata.fakturareferens,
        faktura_epost=indata.faktura_epost,
    )
