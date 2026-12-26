"""Innehållskälla från JSON-filer i en katalog (tests/data/innehall/), research R15."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from djpiggvar.innehall.doman.modeller import (
    BOKNINGSVILLKOREN,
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


def _text(varde: dict[str, Any] | None) -> Text | None:
    if varde is None:
        return None
    return Text(sv=varde["sv"], en=varde.get("en"))


def _kravd_text(varde: dict[str, Any] | None, dokument: str, etikett: str) -> Text:
    text = _text(varde)
    if text is None:
        raise FelIInnehall(f"Sidan '{dokument}': {etikett} saknas.")
    return text


def _utan_blanksteg_runt(text: Text) -> Text:
    """Texten utan blanksteg och radbrytningar först och sist. `DjProfil` prövar längden på
    kort presentation utan dem, så texten publiceras också utan dem (T370)."""
    en = text.en.strip() if text.en is not None else None
    return Text(sv=text.sv.strip(), en=en)


def _bild(data: dict[str, Any] | None, dokument: str) -> Bild | None:
    if data is None:
        return None
    return Bild(fil=data["fil"], alt=_kravd_text(data.get("alt"), dokument, "Alternativtext"))


def _sidfalt(data: dict[str, Any]) -> dict[str, Any]:
    """Fälten som `Sida` och `Eventtyp` har gemensamt."""
    dokument = data["id"]
    return {
        "id": dokument,
        "uppdaterad": date.fromisoformat(data["uppdaterad"]),
        "titel": _kravd_text(data.get("titel"), dokument, "Titel"),
        "beskrivning": _kravd_text(data.get("beskrivning"), dokument, "Beskrivning"),
        "rubrik": _kravd_text(data.get("rubrik"), dokument, "Rubrik"),
        "ingress": _text(data.get("ingress")),
        "sektioner": tuple(
            Sektion(
                rubrik=_kravd_text(s["rubrik"], dokument, "Sektionsrubrik"),
                stycken=tuple(_kravd_text(t, dokument, "Stycke") for t in s["stycken"]),
            )
            for s in data.get("sektioner", [])
        ),
        "bild": _bild(data.get("bild"), dokument),
    }


def _sida(data: dict[str, Any]) -> Sida:
    return Sida(**_sidfalt(data))


def _eventtyp(data: dict[str, Any]) -> Eventtyp:
    kort_text = _kravd_text(data.get("kort_text"), data["id"], "Kort text")
    return Eventtyp(**_sidfalt(data), kort_text=kort_text)


def _omrade(data: dict[str, Any]) -> Omrade:
    return Omrade(**_sidfalt(data), lokalt=_text(data.get("lokalt")))


def _bokningsvillkor(data: dict[str, Any]) -> Bokningsvillkor:
    """Texten kontrolleras först, eftersom den är det redigeraren oftast har glömt."""
    text = _text(data.get("text"))
    if text is None or not text.sv.strip():
        raise FelIInnehall(f"{BOKNINGSVILLKOREN}: Text saknas.")
    return Bokningsvillkor(
        text=text,
        galler_fran=_datum(data, "galler_fran", "Gäller från"),
        uppdaterad=_datum(data, "uppdaterad", "Uppdaterad"),
    )


def _datum(data: dict[str, Any], falt: str, etikett: str) -> date:
    if falt not in data:
        raise FelIInnehall(f"{BOKNINGSVILLKOREN}: {etikett} saknas.")
    return date.fromisoformat(data[falt])


def _fakta(data: dict[str, Any]) -> Fakta:
    return Fakta(
        siffror=tuple(_siffra(siffra) for siffra in data.get("siffror", [])),
        kunder=tuple(_kund(kund) for kund in data.get("kunder", [])),
    )


def _siffra(data: dict[str, Any]) -> Siffra:
    return Siffra(varde=data["varde"], etikett=_kravd_text(data.get("etikett"), "fakta", "Etikett"))


def _kund(data: dict[str, Any]) -> Kund:
    dokument = f"Kunden '{data['namn']}'"
    logotyp = data["logotyp"]
    return Kund(
        namn=data["namn"],
        logotyp=Bild(logotyp["fil"], _kravd_text(logotyp.get("alt"), dokument, "Alternativtext")),
        tillstand=data.get("tillstand") is True,
    )


def _tillvalstext(data: dict[str, Any]) -> Tillvalstext:
    dokument = f"Tillvalstexten '{data['tillval_id']}'"
    return Tillvalstext(
        tillval_id=data["tillval_id"],
        beskrivning=_kravd_text(data.get("beskrivning"), dokument, "Beskrivning"),
        foto=_bild(data.get("foto"), dokument),
    )


def _fraga(data: dict[str, Any]) -> Fraga:
    dokument = f"Frågan med ordning {data['ordning']}"
    return Fraga(
        fraga=_kravd_text(data.get("fraga"), dokument, "Fråga"),
        svar=_kravd_text(data.get("svar"), dokument, "Svar"),
        amne=data.get("amne") or "",
        ordning=data["ordning"],
        omraden=tuple(data.get("omraden", [])),
    )


def _dj(data: dict[str, Any]) -> DjProfil:
    namn = data["namn"]
    dokument = f"DJ:n '{namn}'"
    return DjProfil(
        namn=namn,
        slug=data["slug"],
        uppdaterad=date.fromisoformat(data["uppdaterad"]),
        kort_presentation=_utan_blanksteg_runt(
            _kravd_text(data.get("kort_presentation"), dokument, "Kort presentation")
        ),
        presentation=_kravd_text(data.get("presentation"), dokument, "Presentation"),
        foto=_bild(data.get("foto"), dokument),
        eventtyper=tuple(data.get("eventtyper", [])),
        genrer=tuple(data.get("genrer", [])),
        spelar_sedan=data.get("spelar_sedan"),
        sociala_lankar=_sociala_lankar(data.get("sociala_lankar", []), dokument),
        ordning=data["ordning"],
    )


def _sociala_lankar(lankar: list[dict[str, str]], dokument: str) -> tuple[SocialLank, ...]:
    """Länkarna i dokumentet. Ett fel i en länk får dokumentets namn först, så att
    redigeraren hittar den (FR-029)."""
    try:
        return tuple(SocialLank(**lank) for lank in lankar)
    except FelIInnehall as fel:
        raise FelIInnehall(f"{dokument}: {fel}") from fel


def _unika_slugar(djar: list[DjProfil]) -> None:
    """Två DJ:ar med samma slug skulle få samma adress (research R21)."""
    sedda: set[str] = set()
    for dj in djar:
        if dj.slug in sedda:
            raise FelIInnehall(f"DJ:n '{dj.namn}': Slug '{dj.slug}' finns redan hos en annan DJ.")
        sedda.add(dj.slug)


@dataclass(frozen=True)
class Ogonblicksbild:
    katalog: Path

    def _las(self, namn: str) -> Any:
        return json.loads((self.katalog / f"{namn}.json").read_text(encoding="utf-8"))

    def sidor(self) -> Mapping[str, Sida]:
        return {sida.id: sida for sida in map(_sida, self._las("sida"))}

    def eventtyper(self) -> Mapping[str, Eventtyp]:
        eventtyper: dict[str, Eventtyp] = {}
        for eventtyp in map(_eventtyp, self._las("eventtyp")):
            if eventtyp.id in eventtyper:
                raise FelIInnehall(f"Eventtypen '{eventtyp.id}': det finns flera dokument.")
            eventtyper[eventtyp.id] = eventtyp
        return eventtyper

    def omraden(self) -> Mapping[str, Omrade]:
        return {omrade.id: omrade for omrade in map(_omrade, self._las("omrade"))}

    def fakta(self) -> Fakta | None:
        """Fakta, eller `None` när ögonblicksbilden inte har någon fakta.json (research R55)."""
        if not (self.katalog / "fakta.json").exists():
            return None
        return _fakta(self._las("fakta"))

    def tillvalstexter(self) -> Mapping[str, Tillvalstext]:
        texter: dict[str, Tillvalstext] = {}
        for text in map(_tillvalstext, self._las("tillval_text")):
            if text.tillval_id in texter:
                raise FelIInnehall(
                    f"Tillvalstexten '{text.tillval_id}': det finns flera texter för tillvalet."
                )
            texter[text.tillval_id] = text
        return texter

    def fragor(self) -> tuple[Fraga, ...]:
        return tuple(sorted(map(_fraga, self._las("fraga")), key=lambda fraga: fraga.ordning))

    def djar(self) -> tuple[DjProfil, ...]:
        djar = [_dj(data) for data in self._las("dj")]
        _unika_slugar(djar)
        return tuple(sorted(djar, key=lambda dj: dj.ordning))

    def installningar(self) -> Installningar:
        data = self._las("installningar")
        return Installningar(
            sociala_lankar=_sociala_lankar(data["sociala_lankar"], "Inställningarna")
        )

    def bokningsvillkor(self) -> Bokningsvillkor:
        return _bokningsvillkor(self._las("bokningsvillkor"))


def las_ogonblicksbild(katalog: Path) -> Ogonblicksbild:
    return Ogonblicksbild(katalog)
