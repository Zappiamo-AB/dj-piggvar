"""Kommunkopplingen: från postnummer till kommunkod (data-model §2, research R8)."""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field

OKAND_KOMMUN = "okänd"
"""Kommunkoden för ett giltigt postnummer vars kommun inte gick att avgöra."""

_POSTNUMMER = re.compile(r"[0-9]{5}")
_KOMMUNKOD = re.compile(r"[0-9]{4}")


class OgiltigtPostnummer(ValueError):
    """Postnumret är inte fem siffror."""


class OkantPostnummer(KeyError):
    """Postnumret finns inte i kommunkopplingen (US1-9)."""


def normalisera_postnummer(text: str) -> str:
    """Tar bort alla blanksteg. Resultatet måste vara exakt fem siffror: "582 22" → "58222"."""
    postnummer = "".join(text.split())
    if not _POSTNUMMER.fullmatch(postnummer):
        raise OgiltigtPostnummer(f"Inte ett postnummer: {text!r}")
    return postnummer


@dataclass(frozen=True)
class Kommunkoppling:
    """Uppslag från normaliserat postnummer till SCB:s kommunkod eller `okänd`, och från
    kommunkod till kommunens namn."""

    kommunkoder: Mapping[str, str]
    kommunnamn: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for postnummer, kommunkod in self.kommunkoder.items():
            if not _POSTNUMMER.fullmatch(postnummer):
                raise ValueError(f"Postnumret {postnummer!r} är inte normaliserat.")
            if kommunkod != OKAND_KOMMUN and not _KOMMUNKOD.fullmatch(kommunkod):
                raise ValueError(f"Kommunkoden för {postnummer} är fel: {kommunkod!r}")

    def har(self, postnummer: str) -> bool:
        try:
            self.kommunkod_for(postnummer)
        except (OgiltigtPostnummer, OkantPostnummer):
            return False
        return True

    def kommunkod_for(self, postnummer: str) -> str:
        """Kommunkoden för postnumret, i vilken skrivform som helst ("582 22" eller "58222")."""
        nyckel = normalisera_postnummer(postnummer)
        if nyckel not in self.kommunkoder:
            raise OkantPostnummer(nyckel)
        return self.kommunkoder[nyckel]

    def kommunnamn_for(self, kommunkod: str) -> str:
        """Kommunens namn, eller koden själv (till exempel `okänd`) när namnet saknas."""
        return self.kommunnamn.get(kommunkod, kommunkod)

    def plats_for(self, postnummer: str) -> str:
        """Kommunens namn, eller postnumret ("590 10") när kommunen är okänd."""
        kommunkod = self.kommunkod_for(postnummer)
        if kommunkod == OKAND_KOMMUN:
            nyckel = normalisera_postnummer(postnummer)
            return f"{nyckel[:3]} {nyckel[3:]}"
        return self.kommunnamn_for(kommunkod)
