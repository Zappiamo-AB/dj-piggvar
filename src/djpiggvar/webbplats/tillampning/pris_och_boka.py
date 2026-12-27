"""Sidan Pris och boka (contracts/sajt.md, FR-022). Samma mall för bygget och API:ts HTML-svar.

Bygget renderar sidan tom. API:t renderar den med besökarens val och prisförslaget eller felen,
när formuläret skickas utan JavaScript.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date

from jinja2 import Environment

from djpiggvar.gemensamt.adaptrar.mallar import kronor
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.prissattning import Eventtypregler, Prisregler, Tillval
from djpiggvar.webbplats.tillampning.meta import Meta
from djpiggvar.webbplats.tillampning.prisvisning import Prisvisning
from djpiggvar.webbplats.tillampning.strukturerad_data import Pris

SOKVAG = "/pris-och-boka/"
SID_ID = "pris-och-boka"
EXTRA_TIMME_TEXT_ID = "prisrader.extra_timme"
MALL = "sidor/pris-och-boka.html.j2"
ALLMANT = "_"
"""Nyckeln för ett fel som inte hör till ett fält (contracts/api.openapi.yaml, Valideringsfel)."""


@dataclass(frozen=True)
class Kalkylatorlage:
    """Det besökaren har valt och svaret. Tomt när sidan byggs."""

    varden: Mapping[str, object] = field(default_factory=dict)
    forslag: Prisvisning | None = None
    fel: Mapping[str, str] = field(default_factory=dict)

    @property
    def allmant_fel(self) -> str | None:
        """Felet som inte hör till ett fält, under nyckeln `ALLMANT`. Saknas det: `None`."""
        return self.fel.get(ALLMANT)


@dataclass(frozen=True)
class Foto:
    """Ett foto färdigt att visa: bildens namn utan storlek och ändelse, och alternativtexten."""

    fil: str
    alt: str


@dataclass(frozen=True)
class Tillvalsbeskrivning:
    """Texten och det valfria fotot för ett tillval från redigeringsverktyget (FR-050).

    Sidan har egna värden i stället för Innehållets `Tillvalstext`, eftersom API:t renderar
    samma sida och aldrig importerar Innehåll, så att kalkylatorn fungerar utan CMS:et (FR-031,
    T156). Bygget gör om tillvalstexterna till de här värdena. `uppdaterad` är datumet texten
    senast ändrades, som sidorna som visar texten också dateras efter (FR-052, T355)."""

    text: str
    uppdaterad: date
    foto: Foto | None = None


@dataclass(frozen=True)
class Tillvalsrad:
    id: str
    text: str
    pris: str
    kraver: str
    kraver_text: str | None
    markningsnamn: str | None
    """Namnet i märkningen "exklusive <tillval>" när tillvalet saknar pris, för skriptet."""
    beskrivning: str | None = None
    foto: Foto | None = None
    """Texten och fotot från redigeringsverktyget (FR-050). Saknas fotot visas bara texten."""


def text_id_for_sidan(regler: Prisregler) -> frozenset[str]:
    """Text-id som sidan behöver utöver de fasta, för valideringen (T047)."""
    zoner = {f"prismodell.zon_{zon.id}" for zon in regler.zoner}
    eventtyper = {t for e in regler.eventtypregler for t in _eventtypens_text_id(e)}
    return frozenset(zoner | eventtyper | {_namn_id(tillval) for tillval in regler.tillval})


def _namn_id(tillval: Tillval) -> str:
    return f"tillvalsnamn.{tillval.id}"


@dataclass(frozen=True)
class Sidunderlag:
    """Det sidan byggs av. `tillvalstexter` har bygget från innehållskällan. API:t har ingen
    innehållskälla och renderar sidan utan dem (Lambdan når inte CMS:et, FR-031)."""

    regler: Prisregler
    sprak: Sprakfil
    tillvalstexter: Mapping[str, Tillvalsbeskrivning] = field(default_factory=dict)


def tillvalstexternas_datum(underlag: Sidunderlag, tillval_id: Iterable[str]) -> list[date]:
    """Datumen för texterna till tillvalen, för de tillval som har en text (FR-052, T355)."""
    texter = underlag.tillvalstexter
    return [texter[id_].uppdaterad for id_ in tillval_id if id_ in texter]


def kalkylatorns_datum(underlag: Sidunderlag) -> list[date]:
    """Datumen för tillvalstexterna som kalkylatorn visar, en per tillval i prisreglerna."""
    return tillvalstexternas_datum(underlag, (tillval.id for tillval in underlag.regler.tillval))


def meta(sprak: Sprakfil) -> Meta:
    return Meta(sprak.text("pris_och_boka.titel"), sprak.text("pris_och_boka.beskrivning"), SOKVAG)


def rendera(miljo: Environment, underlag: Sidunderlag, lage: Kalkylatorlage) -> str:
    """Sidan som API:t svarar med, utan datum och strukturerad data."""
    return miljo.get_template(MALL).render(
        meta=meta(underlag.sprak), senast_uppdaterad=None, **sidans_varden(underlag, lage)
    )


def sidans_varden(underlag: Sidunderlag, lage: Kalkylatorlage) -> dict[str, object]:
    """Mallens värden utom `meta` och datumet, som bygget och API:t sätter var för sig."""
    regler, sprak, texter = underlag.regler, underlag.sprak, underlag.tillvalstexter
    return {
        "eventtyper": regler.eventtyper,
        "utan_tillval": " ".join(e.eventtyp for e in regler.eventtypregler if not e.med_tillval),
        "timmar": regler.timmar,
        "tillval": [
            tillvalsrad(tillval, regler, sprak, texter.get(tillval.id))
            for tillval in regler.tillval
        ],
        "prismodell": prismodell(regler, sprak),
        "lage": lage,
    }


def priser(regler: Prisregler, sprak: Sprakfil) -> list[Pris]:
    """Grundpaketet, en extra timme och tillvalen med pris, inklusive moms, med radernas text
    från prisförslaget. För den strukturerade datan (research R12)."""
    extra_timme = sprak.text(EXTRA_TIMME_TEXT_ID, antal=1)
    return [
        grundpaketets_pris(regler, sprak),
        Pris(extra_timme, regler.inkl_moms(regler.timmar.pris_per_extra_timme)),
        *tillvalens_priser(regler, sprak),
    ]


def grundpaketets_pris(regler: Prisregler, sprak: Sprakfil) -> Pris:
    """Grundpaketet inklusive moms, med radens text från prisförslaget."""
    paket = regler.grundpaket
    text = sprak.text(paket.text_id, timmar=paket.ingaende_timmar)
    return Pris(text, regler.inkl_moms(paket.pris))


def tillvalens_priser(regler: Prisregler, sprak: Sprakfil) -> list[Pris]:
    """Tillvalen med pris, inklusive moms. Ett tillval utan pris har inget pris här. Används
    också av sidan Utrustning (FR-050)."""
    return [
        Pris(sprak.text(_namn_id(tillval)), regler.inkl_moms(tillval.pris))
        for tillval in regler.tillval
        if tillval.pris is not None
    ]


def tillvalsrad(
    tillval: Tillval, regler: Prisregler, sprak: Sprakfil, text: Tillvalsbeskrivning | None
) -> Tillvalsrad:
    """Tillvalet med namn, pris, beroenden och texten från redigeringsverktyget, som i
    kalkylatorn. Används också av sidan Utrustning (FR-050)."""
    if tillval.pris is None:
        pris = sprak.text("pris.pa_forfragan")
        markningsnamn: str | None = sprak.text(tillval.markningsnamn_text_id)
    else:
        pris = "+" + kronor(regler.inkl_moms(tillval.pris))
        markningsnamn = None
    return Tillvalsrad(
        id=tillval.id,
        text=sprak.text(_namn_id(tillval)),
        pris=pris,
        kraver=" ".join(tillval.kraver),
        kraver_text=sprak.text(tillval.kraver_text_id) if tillval.kraver else None,
        markningsnamn=markningsnamn,
        beskrivning=text.text if text else None,
        foto=text.foto if text else None,
    )


def prismodell(regler: Prisregler, sprak: Sprakfil) -> "Prismodell":
    """Prismodellen i klartext med beloppen från prisreglerna (FR-022)."""

    def pris(belopp: int | None) -> str:
        return _kronor(regler, belopp)

    return Prismodell(
        grundpaket=sprak.text(
            "prismodell.grundpaket",
            pris=pris(regler.grundpaket.pris),
            timmar=regler.grundpaket.ingaende_timmar,
        ),
        extra_timme=sprak.text(
            "prismodell.extra_timme",
            pris=pris(regler.timmar.pris_per_extra_timme),
            min=regler.timmar.min,
            max=regler.timmar.max,
        ),
        moms=sprak.text("prismodell.moms", procent=regler.momssats_procent),
        omraden=[
            sprak.text(
                f"prismodell.zon_{zon.id}", pris=pris(zon.pris), frakt=pris(zon.pris_med_utrustning)
            )
            for zon in regler.zoner
        ],
        eventtyper=[_eventtypens_villkor(e, regler, sprak) for e in regler.eventtypregler],
    )


@dataclass(frozen=True)
class Eventtypvillkor:
    """Villkoren för en eventtyp med egna regler i prismodellen, som klubb (FR-022, FR-060)."""

    grundpaket: str
    omraden: str
    zoner: list[str]


@dataclass(frozen=True)
class Prismodell:
    """Prismodellen i klartext: på Pris och boka, i startsidans prisavsnitt och i `llms.txt`."""

    grundpaket: str
    extra_timme: str
    moms: str
    omraden: list[str]
    eventtyper: list[Eventtypvillkor]


def _eventtypens_villkor(
    eventtyp: Eventtypregler, regler: Prisregler, sprak: Sprakfil
) -> Eventtypvillkor:
    prefix = f"prismodell.{eventtyp.eventtyp}"
    paket = eventtyp.grundpaket
    return Eventtypvillkor(
        grundpaket=sprak.text(
            f"{prefix}_grundpaket",
            pris=_kronor(regler, paket.pris),
            ingar=", ".join(sprak.text(text_id) for text_id in paket.ingar),
            timmar=paket.ingaende_timmar,
            extra=_kronor(regler, regler.timmar.pris_per_extra_timme),
        ),
        omraden=sprak.text(f"{prefix}_omraden"),
        zoner=[
            sprak.text(f"{prefix}_zon_{zon.id}", pris=_kronor(regler, zon.pris))
            for zon in eventtyp.zoner
        ],
    )


def _eventtypens_text_id(eventtyp: Eventtypregler) -> set[str]:
    prefix = f"prismodell.{eventtyp.eventtyp}"
    zoner = {f"{prefix}_zon_{zon.id}" for zon in eventtyp.zoner}
    return zoner | {f"{prefix}_grundpaket", f"{prefix}_omraden"}


def _kronor(regler: Prisregler, belopp: int | None) -> str:
    return kronor(regler.inkl_moms(belopp or 0))
