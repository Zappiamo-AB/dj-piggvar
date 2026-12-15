"""Förfrågningars portar (T068, research R5, ordlistan: Förfrågningsarkiv).

Förfrågningsarkivet sparar en förfrågan och dess dubblettnyckel i samma transaktion, så att
två samtidiga inskick bara ger en förfrågan. Ett väntat utfall returneras som ett värde.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol

from djpiggvar.forfragningar.doman.bokningsforfragan import Bokningsforfragan, Mejlstatus
from djpiggvar.forfragningar.doman.dubblett import MojligDubblett
from djpiggvar.forfragningar.doman.referens import Referens

__all__ = [
    "ForfraganRepository",
    "Mejlmottagare",
    "MojligDubblett",
    "ReferensenFinns",
    "Sparad",
    "Sparresultat",
    "Utskicksstatus",
]


@dataclass(frozen=True)
class Sparad:
    """Förfrågan och dubblettnyckeln är sparade."""


@dataclass(frozen=True)
class ReferensenFinns:
    """En förfrågan med samma referens finns redan. Inget sparades. Försök med en ny."""


Sparresultat = Sparad | ReferensenFinns | MojligDubblett
"""`MojligDubblett` betyder att en gällande nyckel pekar på en annan förfrågan. Inget sparades."""

Mejlmottagare = Literal["dj", "besokare"]


@dataclass(frozen=True)
class Utskicksstatus:
    """Hur det går med mejlen för en sparad förfrågan (data-model §5)."""

    mejl_dj: Mejlstatus
    mejl_besokare: Mejlstatus
    forsok: int


class ForfraganRepository(Protocol):
    """Porten mot lagringen av förfrågningar (DynamoDB i drift, minnet lokalt)."""

    def gallande_dubblett(self, dubblettnyckel: str, nu: datetime) -> MojligDubblett | None:
        """Förfrågan som nyckeln pekar på, om nyckeln är högst 10 minuter gammal vid `nu`."""
        ...

    def spara(
        self,
        forfragan: Bokningsforfragan,
        dubblettnyckel: str,
        skicka_igen: Referens | None,
    ) -> Sparresultat:
        """Sparar förfrågan och låter nyckeln peka på den, båda eller ingen.

        Nyckeln får skrivas om den saknas, inte längre gäller eller pekar på `skicka_igen`.
        """
        ...

    def hamta(self, referens: Referens) -> Bokningsforfragan | None:
        """Den sparade förfrågan, eller `None` om den inte finns. Läser med stark konsistens."""
        ...

    def utskicksstatus(self, referens: Referens) -> Utskicksstatus | None:
        """Mejlens status och antalet försök, eller `None` om förfrågan inte finns."""
        ...

    def satt_mejlstatus(
        self, referens: Referens, mottagare: Mejlmottagare, status: Mejlstatus
    ) -> bool:
        """Ändrar mejlets status, men bara om det fortfarande väntar (`vantar`).

        Ger `False` när statusen redan var ändrad eller förfrågan saknas, så att inget mejl
        skickas två gånger.
        """
        ...

    def oka_forsok(self, referens: Referens) -> int:
        """Räknar upp antalet utskicksförsök med ett och ger det nya antalet.

        Kastar `LookupError` om förfrågan inte finns.
        """
        ...
