"""Läser config/prisregler.toml och skapar värdeobjektet Prisregler (research R9).

Adaptern kontrollerar filens form enligt kontraktet contracts/prisregler.schema.json: vilka
fält som finns och krävs, och att typerna stämmer. Reglerna som går utöver schemat
(delbarhet med momsen, unika kommunkoder, krav utan cykler) kontrolleras i domänen.
Testerna i tests/unit/prissattning/test_regler.py håller adaptern och schemat i takt.
"""

import hashlib
import tomllib
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from djpiggvar.prissattning.doman.regler import (
    Eventtypregler,
    FelIPrisreglerna,
    Grundpaket,
    Prisregler,
    Tillval,
    Timmar,
    Zon,
    grundpaket_id_for,
)

Falt = tuple[set[str], set[str]]
"""Obligatoriska och valfria fält i en del av filen, som i kontraktet."""

_FIL: Falt = (
    {"valuta", "momssats_procent", "grundpaket", "timmar", "tillval", "zoner", "eventtyper"},
    {"eventtypregler"},
)
_GRUNDPAKET: Falt = ({"pris", "ingaende_timmar", "ingar"}, set())
_TIMMAR: Falt = ({"min", "max", "pris_per_extra_timme"}, set())
_TILLVAL: Falt = ({"id", "utloser_frakt"}, {"pris", "kraver"})
_ZON: Falt = (
    {"id", "kommuner", "rad_text_id"},
    {"pris", "pris_med_utrustning", "rad_text_id_med_utrustning", "visa_rad"},
)
_EVENTTYPREGLER: Falt = ({"eventtyp", "grundpaket", "med_tillval", "zoner"}, set())
_EVENTTYPENS_ZON: Falt = ({"id", "kommuner", "rad_text_id"}, {"pris", "visa_rad"})


class TomlPrisregelKalla:
    """Porten PrisregelKalla. Läser filen en gång, så att fel stoppar Lambdans start."""

    def __init__(self, fil: Path) -> None:
        self._regler = las_prisregler(fil)

    def prisregler(self) -> Prisregler:
        return self._regler


def las_prisregler(fil: Path) -> Prisregler:
    """Läser och validerar prisreglerna. Kastar FelIPrisreglerna vid fel."""
    innehall = fil.read_bytes()
    try:
        data = tomllib.loads(innehall.decode("utf-8"))
    except tomllib.TOMLDecodeError as fel:
        raise FelIPrisreglerna(f"{fil.name} är inte giltig TOML: {fel}") from fel
    return prisregler_fran_data(data, prisversion=prisversion(innehall))


def prisversion(innehall: bytes) -> str:
    """De första 12 tecknen av SHA-256 av filinnehållet (R9)."""
    return hashlib.sha256(innehall).hexdigest()[:12]


def prisregler_fran_data(data: Mapping[str, Any], prisversion: str) -> Prisregler:
    """Skapar Prisregler av filens innehåll, till exempel kontraktets exempel."""
    _kontrollera_falt(data, _FIL, "")
    return Prisregler(
        valuta=_text(data["valuta"], "valuta"),
        momssats_procent=_heltal(data["momssats_procent"], "momssats_procent"),
        grundpaket=_grundpaket(data["grundpaket"]),
        timmar=_timmar(data["timmar"]),
        tillval=tuple(_tillval(t, f"tillval[{i}]") for i, t in enumerate(_lista(data, "tillval"))),
        zoner=tuple(_zon(z, f"zoner[{i}]") for i, z in enumerate(_lista(data, "zoner"))),
        eventtyper=_textlista(data["eventtyper"], "eventtyper"),
        prisversion=prisversion,
        eventtypregler=tuple(
            _eventtypregler(e, f"eventtypregler[{i}]")
            for i, e in enumerate(_valfri_lista(data, "eventtypregler"))
        ),
    )


def _grundpaket(data: Any, plats: str = "grundpaket") -> Grundpaket:
    _kontrollera_falt(data, _GRUNDPAKET, plats)
    return Grundpaket(
        pris=_heltal(data["pris"], f"{plats}.pris"),
        ingaende_timmar=_heltal(data["ingaende_timmar"], f"{plats}.ingaende_timmar"),
        ingar=_textlista(data["ingar"], f"{plats}.ingar"),
    )


def _timmar(data: Any) -> Timmar:
    _kontrollera_falt(data, _TIMMAR, "timmar")
    return Timmar(
        min=_heltal(data["min"], "timmar.min"),
        max=_heltal(data["max"], "timmar.max"),
        pris_per_extra_timme=_heltal(data["pris_per_extra_timme"], "timmar.pris_per_extra_timme"),
    )


def _tillval(data: Any, plats: str) -> Tillval:
    _kontrollera_falt(data, _TILLVAL, plats)
    return Tillval(
        id=_text(data["id"], f"{plats}.id"),
        pris=_valfritt_heltal(data, "pris", plats),
        utloser_frakt=_sant_falskt(data["utloser_frakt"], f"{plats}.utloser_frakt"),
        kraver=_textlista(data.get("kraver", []), f"{plats}.kraver"),
    )


def _zon(data: Any, plats: str) -> Zon:
    _kontrollera_falt(data, _ZON, plats)
    text_med_utrustning = data.get("rad_text_id_med_utrustning")
    return Zon(
        id=_text(data["id"], f"{plats}.id"),
        kommuner=frozenset(_textlista(data["kommuner"], f"{plats}.kommuner")),
        rad_text_id=_text(data["rad_text_id"], f"{plats}.rad_text_id"),
        pris=_valfritt_heltal(data, "pris", plats),
        pris_med_utrustning=_valfritt_heltal(data, "pris_med_utrustning", plats),
        rad_text_id_med_utrustning=(
            None
            if text_med_utrustning is None
            else _text(text_med_utrustning, f"{plats}.rad_text_id_med_utrustning")
        ),
        visa_rad=_sant_falskt(data.get("visa_rad", True), f"{plats}.visa_rad"),
    )


def _eventtypregler(data: Any, plats: str) -> Eventtypregler:
    """En eventtyps egna regler. Zonerna har inget pris med utrustning (FR-060, R52)."""
    _kontrollera_falt(data, _EVENTTYPREGLER, plats)
    eventtyp = _text(data["eventtyp"], f"{plats}.eventtyp")
    grundpaket = _grundpaket(data["grundpaket"], f"{plats}.grundpaket")
    return Eventtypregler(
        eventtyp=eventtyp,
        grundpaket=replace(grundpaket, id=grundpaket_id_for(eventtyp)),
        med_tillval=_sant_falskt(data["med_tillval"], f"{plats}.med_tillval"),
        zoner=tuple(
            _eventtypens_zon(z, f"{plats}.zoner[{i}]")
            for i, z in enumerate(_lista(data, "zoner", plats=plats))
        ),
    )


def _eventtypens_zon(data: Any, plats: str) -> Zon:
    _kontrollera_falt(data, _EVENTTYPENS_ZON, plats)
    return _zon(data, plats)


# --- Formen enligt kontraktet ----------------------------------------------------------


def _kontrollera_falt(data: Any, falt: Falt, plats: str) -> None:
    """Alla obligatoriska fält finns och inga okända fält (additionalProperties: false)."""
    obligatoriska, valfria = falt
    prefix = f"{plats}." if plats else ""
    if not isinstance(data, dict):
        raise FelIPrisreglerna(f"{plats} måste vara en tabell.")
    saknas = sorted(obligatoriska - data.keys())
    if saknas:
        raise FelIPrisreglerna(f"{prefix}{saknas[0]} saknas.")
    okanda = sorted(data.keys() - obligatoriska - valfria)
    if okanda:
        raise FelIPrisreglerna(f"{prefix}{okanda[0]} är ett okänt fält.")


def _heltal(varde: Any, namn: str) -> int:
    if isinstance(varde, bool) or not isinstance(varde, int):
        raise FelIPrisreglerna(f"{namn} måste vara ett heltal.")
    return varde


def _valfritt_heltal(data: dict[str, Any], falt: str, plats: str) -> int | None:
    return None if falt not in data else _heltal(data[falt], f"{plats}.{falt}")


def _sant_falskt(varde: Any, namn: str) -> bool:
    if not isinstance(varde, bool):
        raise FelIPrisreglerna(f"{namn} måste vara true eller false.")
    return varde


def _text(varde: Any, namn: str) -> str:
    if not isinstance(varde, str) or not varde:
        raise FelIPrisreglerna(f"{namn} måste vara en text.")
    return varde


def _lista(data: Mapping[str, Any], falt: str, plats: str = "") -> list[Any]:
    varde = data[falt]
    if not isinstance(varde, list):
        prefix = f"{plats}." if plats else ""
        raise FelIPrisreglerna(f"{prefix}{falt} måste vara en lista.")
    return varde


def _valfri_lista(data: Mapping[str, Any], falt: str) -> list[Any]:
    """Fältets lista, eller en tom lista om fältet saknas."""
    return _lista(data, falt) if falt in data else []


def _textlista(varde: Any, namn: str) -> tuple[str, ...]:
    if not isinstance(varde, list):
        raise FelIPrisreglerna(f"{namn} måste vara en lista med texter.")
    return tuple(_text(del_, namn) for del_ in varde)
