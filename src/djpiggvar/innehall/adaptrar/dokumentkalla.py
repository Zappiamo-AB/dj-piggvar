"""Det som ögonblicksbilden och Sanity har gemensamt: dokument i ögonblicksbildens form görs om
till värdeobjekt, med samma felregler för båda källorna (contracts/innehallsmodell.md).

En källa hämtar dokumenten och lämnar dem i ögonblicksbildens form (tests/data/innehall/), och
`Dokumentkalla` gör resten. Blanksteg och radbrytningar först och sist i ett textfält tas bort
här, så att det gäller oavsett källa (T374).
"""

import abc
from collections.abc import Mapping
from datetime import date
from typing import Any

from djpiggvar.innehall.doman.modeller import (
    BOKNINGSVILLKOREN,
    FAKTA,
    Bild,
    Bokningsvillkor,
    DjProfil,
    Eventtyp,
    Fakta,
    FelIInnehall,
    Fraga,
    Installningar,
    Kund,
    Omrade,
    Sektion,
    Sida,
    Siffra,
    SocialLank,
    Text,
    Tillvalstext,
)

Dokument = dict[str, Any]
"""Ett dokument i ögonblicksbildens form, som det står i en JSON-fil i tests/data/innehall/."""

BESKRIVNINGENS_BORJAN = 40
"""Högsta antalet tecken av beskrivningen i felen om en tillvalstext utan id."""


def _text(varde: dict[str, Any] | None) -> Text | None:
    """Språkfältet utan blanksteg och radbrytningar först och sist (T374).

    Ett fält utan svensk text räknas som tomt, även om det har engelsk text, eftersom svenska
    är obligatoriskt och engelska inte visas än (FR-024). Är fältet obligatoriskt ger
    `_kravd_text` då fel med dokumentet och etiketten (FR-029)."""
    if varde is None:
        return None
    sv = varde.get("sv")
    if sv is None:
        return None
    en = varde.get("en")
    return Text(sv=sv.strip(), en=en.strip() if en is not None else None)


def _saknas(dokument: str, etikett: str) -> FelIInnehall:
    """Felet börjar med dokumentets namn och har fältets etikett (T379, FR-029)."""
    return FelIInnehall(f"{dokument}: {etikett} saknas.")


def _kravd_text(varde: dict[str, Any] | None, dokument: str, etikett: str) -> Text:
    """Språkfältets text. `dokument` är dokumentets namn, till exempel "Sidan 'start'"."""
    text = _text(varde)
    if text is None:
        raise _saknas(dokument, etikett)
    return text


def _ifylld_text(varde: dict[str, Any] | None, dokument: str, etikett: str) -> Text:
    """Som `_kravd_text`, men en text med bara blanksteg saknas också."""
    text = _kravd_text(varde, dokument, etikett)
    if not text.sv:
        raise _saknas(dokument, etikett)
    return text


def _kravt_falt(data: Dokument, falt: str, dokument: str, etikett: str) -> Any:
    """Fältets värde, en text utan blanksteg först och sist. Ett fält som saknas eller är tomt
    ger fel med dokumentet och etiketten."""
    varde = data.get(falt)
    if isinstance(varde, str):
        varde = varde.strip()
    if not varde:
        raise _saknas(dokument, etikett)
    return varde


def _kravd_ordning(data: Dokument, dokument: str) -> int:
    """Dokumentets ordning. 0 är en giltig ordning, så bara ett fält som saknas ger fel (T405)."""
    ordning: int | None = data.get("ordning")
    if ordning is None:
        raise _saknas(dokument, "Ordning")
    return ordning


SIDTYPERNA: Mapping[str, type[Sida]] = {"sida": Sida, "eventtyp": Eventtyp, "omrade": Omrade}
"""Dokumenttyperna som blir sidor och anges med sitt id i felen."""


def sidans_namn(typ: str, id_: str) -> str:
    """Namnet i felen för ett dokument av en typ i `SIDTYPERNA`, till exempel "Sidan 'start'"."""
    return SIDTYPERNA[typ].dokumentets_namn(id_)


def djens_namn(namn: str | None, slug: str | None) -> str:
    """DJ:ns namn i felen. En DJ utan namn anges med sin slug, som Studio visar under namnet
    (T404). Ett namn eller en slug med bara blanksteg saknas också."""
    namnet = (namn or "").strip()
    if namnet:
        return f"DJ:n '{namnet}'"
    slugen = (slug or "").strip()
    if slugen:
        return f"DJ:n med slug '{slugen}'"
    return "En DJ utan namn och slug"


def tillvalstextens_namn(tillval_id: str | None, beskrivning: dict[str, Any] | None) -> str:
    """Tillvalstextens namn i felen. En tillvalstext utan id anges med början av sin beskrivning,
    som Studio visar under namnet (T407). Ett id med bara blanksteg saknas också."""
    id_ = (tillval_id or "").strip()
    if id_:
        return f"Tillvalstexten '{id_}'"
    text = _text(beskrivning)
    if text is None or not text.sv:
        return "En tillvalstext utan id och beskrivning"
    return f"Tillvalstexten som börjar '{text.sv[:BESKRIVNINGENS_BORJAN].rstrip()}'"


def _fragans_namn(data: Dokument) -> str:
    """Frågans namn i felen: ordningen, eller frågans text när ordningen saknas (T405)."""
    ordning = data.get("ordning")
    if ordning is not None:
        return f"Frågan med ordning {ordning}"
    text = _text(data.get("fraga"))
    if text is None or not text.sv:
        return "En fråga utan text och ordning"
    return f"Frågan '{text.sv}'"


def kundens_namn(data: dict[str, Any], nummer: int) -> str:
    """Kundens namn i felen. En kund utan namn anges med sin plats i listan (T352)."""
    namn = (data.get("namn") or "").strip()
    return Kund.dokumentets_namn(namn) if namn else f"Kund nummer {nummer}"


def _bild(data: dict[str, Any] | None, dokument: str) -> Bild | None:
    if data is None:
        return None
    return Bild(fil=data["fil"], alt=_kravd_text(data.get("alt"), dokument, "Alternativtext"))


def _sektion(data: dict[str, Any], dokument: str) -> Sektion:
    return Sektion(
        rubrik=_kravd_text(data.get("rubrik"), dokument, "Sektionsrubrik"),
        stycken=tuple(_kravd_text(t, dokument, "Stycke") for t in data.get("stycken", [])),
        bild=_bild(data.get("bild"), dokument),
    )


def _sidfalt(data: Dokument, dokument: str) -> dict[str, Any]:
    """Fälten som `Sida`, `Eventtyp` och `Omrade` har gemensamt."""
    return {
        "id": data["id"],
        "uppdaterad": date.fromisoformat(data["uppdaterad"]),
        "titel": _kravd_text(data.get("titel"), dokument, "Titel"),
        "beskrivning": _kravd_text(data.get("beskrivning"), dokument, "Beskrivning"),
        "rubrik": _kravd_text(data.get("rubrik"), dokument, "Rubrik"),
        "ingress": _text(data.get("ingress")),
        "sektioner": tuple(_sektion(s, dokument) for s in data.get("sektioner", [])),
        "bild": _bild(data.get("bild"), dokument),
    }


def _sida(data: Dokument) -> Sida:
    return Sida(**_sidfalt(data, Sida.dokumentets_namn(data["id"])))


def _eventtyp(data: Dokument) -> Eventtyp:
    dokument = Eventtyp.dokumentets_namn(data["id"])
    kort_text = _kravd_text(data.get("kort_text"), dokument, "Kort text")
    return Eventtyp(**_sidfalt(data, dokument), kort_text=kort_text)


def _omrade(data: Dokument) -> Omrade:
    falten = _sidfalt(data, Omrade.dokumentets_namn(data["id"]))
    return Omrade(**falten, lokalt=_text(data.get("lokalt")))


def _bokningsvillkor(data: Dokument) -> Bokningsvillkor:
    """Texten kontrolleras först, eftersom den är det redigeraren oftast har glömt."""
    text = _text(data.get("text"))
    if text is None or not text.sv:
        raise FelIInnehall(f"{BOKNINGSVILLKOREN}: Text saknas.")
    return Bokningsvillkor(
        text=text,
        galler_fran=_datum(data, "galler_fran", "Gäller från"),
        uppdaterad=_datum(data, "uppdaterad", "Uppdaterad"),
    )


def _datum(data: Dokument, falt: str, etikett: str) -> date:
    if falt not in data:
        raise FelIInnehall(f"{BOKNINGSVILLKOREN}: {etikett} saknas.")
    return date.fromisoformat(data[falt])


def _fakta(data: Dokument) -> Fakta:
    return Fakta(
        siffror=tuple(_siffra(siffra) for siffra in data.get("siffror", [])),
        kunder=tuple(_kund(kund, nr) for nr, kund in enumerate(data.get("kunder", []), start=1)),
        uppdaterad=date.fromisoformat(data["uppdaterad"]),
    )


def _siffra(data: dict[str, Any]) -> Siffra:
    return Siffra(
        varde=_kravt_falt(data, "varde", FAKTA, "Värde"),
        etikett=_ifylld_text(data.get("etikett"), FAKTA, "Etikett"),
    )


def _kund(data: dict[str, Any], nummer: int) -> Kund:
    """Kunden på plats `nummer` i listan, räknat från 1."""
    dokument = kundens_namn(data, nummer)
    namn = _kravt_falt(data, "namn", dokument, "Namn")
    logotyp = _kravt_falt(data, "logotyp", dokument, "Logotyp")
    return Kund(
        namn=namn,
        logotyp=Bild(
            fil=logotyp["fil"],
            alt=_kravd_text(logotyp.get("alt"), dokument, "Alternativtext"),
            bredd=logotyp.get("bredd"),
            hojd=logotyp.get("hojd"),
        ),
        tillstand=data.get("tillstand") is True,
    )


def _tillvalstext(data: Dokument) -> Tillvalstext:
    dokument = tillvalstextens_namn(data.get("tillval_id"), data.get("beskrivning"))
    return Tillvalstext(
        tillval_id=_kravt_falt(data, "tillval_id", dokument, "Tillvalets id"),
        beskrivning=_kravd_text(data.get("beskrivning"), dokument, "Beskrivning"),
        uppdaterad=date.fromisoformat(data["uppdaterad"]),
        foto=_bild(data.get("foto"), dokument),
    )


def _fraga(data: Dokument) -> Fraga:
    dokument = _fragans_namn(data)
    ordning = _kravd_ordning(data, dokument)
    return Fraga(
        fraga=_kravd_text(data.get("fraga"), dokument, "Fråga"),
        svar=_kravd_text(data.get("svar"), dokument, "Svar"),
        amne=data.get("amne") or "",
        ordning=ordning,
        omraden=tuple(data.get("omraden", [])),
    )


def _dj(data: Dokument) -> DjProfil:
    dokument = djens_namn(data.get("namn"), data.get("slug"))
    return DjProfil(
        namn=_kravt_falt(data, "namn", dokument, "Namn"),
        slug=_kravt_falt(data, "slug", dokument, "Slug"),
        uppdaterad=date.fromisoformat(data["uppdaterad"]),
        kort_presentation=_kravd_text(data.get("kort_presentation"), dokument, "Kort presentation"),
        presentation=_kravd_text(data.get("presentation"), dokument, "Presentation"),
        foto=_bild(data.get("foto"), dokument),
        eventtyper=tuple(data.get("eventtyper", [])),
        genrer=tuple(genre.strip() for genre in data.get("genrer", [])),
        spelar_sedan=data.get("spelar_sedan"),
        sociala_lankar=_sociala_lankar(data.get("sociala_lankar", []), dokument),
        ordning=_kravd_ordning(data, dokument),
    )


def _sociala_lankar(lankar: list[dict[str, str]], dokument: str) -> tuple[SocialLank, ...]:
    """Länkarna i dokumentet. Ett fel i en länk får dokumentets namn först, så att
    redigeraren hittar den (FR-029)."""
    try:
        return tuple(SocialLank(**lank) for lank in lankar)
    except FelIInnehall as fel:
        raise FelIInnehall(f"{dokument}: {fel}") from fel


def _unika_namn(djar: list[DjProfil]) -> None:
    """Två DJ:ar med samma namn skulle få samma sidtitel. `DJ Ture` och `dj ture` är samma namn
    (T412)."""
    sedda: set[str] = set()
    for dj in djar:
        namn = dj.namn.lower()
        if namn in sedda:
            raise FelIInnehall(f"DJ:n '{dj.namn}': Namnet finns redan hos en annan DJ.")
        sedda.add(namn)


def _unika_slugar(djar: list[DjProfil]) -> None:
    """Två DJ:ar med samma slug skulle få samma adress (research R21)."""
    sedda: set[str] = set()
    for dj in djar:
        if dj.slug in sedda:
            raise FelIInnehall(f"DJ:n '{dj.namn}': Slug '{dj.slug}' finns redan hos en annan DJ.")
        sedda.add(dj.slug)


class Dokumentkalla(abc.ABC):
    """En innehållskälla vars dokument har ögonblicksbildens form. Källan säger hur dokumenten
    hämtas, och resten är gemensamt."""

    @abc.abstractmethod
    def _dokumenten(self, typ: str) -> list[Dokument]:
        """Alla publicerade dokument av typen."""

    @abc.abstractmethod
    def _enskilt(self, typ: str) -> Dokument | None:
        """Det enskilda dokumentet av typen, eller `None` när det saknas."""

    def sidor(self) -> Mapping[str, Sida]:
        return {sida.id: sida for sida in map(_sida, self._dokumenten("sida"))}

    def eventtyper(self) -> Mapping[str, Eventtyp]:
        eventtyper: dict[str, Eventtyp] = {}
        for eventtyp in map(_eventtyp, self._dokumenten("eventtyp")):
            if eventtyp.id in eventtyper:
                raise FelIInnehall(f"Eventtypen '{eventtyp.id}': det finns flera dokument.")
            eventtyper[eventtyp.id] = eventtyp
        return eventtyper

    def omraden(self) -> Mapping[str, Omrade]:
        return {omrade.id: omrade for omrade in map(_omrade, self._dokumenten("omrade"))}

    def fakta(self) -> Fakta | None:
        """Fakta, eller `None` när källan inte har någon (research R55)."""
        data = self._enskilt("fakta")
        if data is None:
            return None
        return _fakta(data)

    def tillvalstexter(self) -> Mapping[str, Tillvalstext]:
        texter: dict[str, Tillvalstext] = {}
        for text in map(_tillvalstext, self._dokumenten("tillval_text")):
            if text.tillval_id in texter:
                raise FelIInnehall(
                    f"Tillvalstexten '{text.tillval_id}': det finns flera texter för tillvalet."
                )
            texter[text.tillval_id] = text
        return texter

    def fragor(self) -> tuple[Fraga, ...]:
        fragor = map(_fraga, self._dokumenten("fraga"))
        return tuple(sorted(fragor, key=lambda fraga: fraga.ordning))

    def djar(self) -> tuple[DjProfil, ...]:
        djar = [_dj(data) for data in self._dokumenten("dj")]
        _unika_namn(djar)
        _unika_slugar(djar)
        return tuple(sorted(djar, key=lambda dj: dj.ordning))

    def installningar(self) -> Installningar:
        data = self._kravt_dokument("installningar", "Inställningarna")
        lankar = _sociala_lankar(data.get("sociala_lankar", []), "Inställningarna")
        return Installningar(sociala_lankar=lankar)

    def bokningsvillkor(self) -> Bokningsvillkor:
        return _bokningsvillkor(self._kravt_dokument("bokningsvillkor", BOKNINGSVILLKOREN))

    def _kravt_dokument(self, typ: str, dokument: str) -> Dokument:
        data = self._enskilt(typ)
        if data is None:
            raise FelIInnehall(f"{dokument}: dokumentet saknas.")
        return data
