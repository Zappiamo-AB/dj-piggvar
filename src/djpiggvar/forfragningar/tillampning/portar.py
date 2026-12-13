"""Förfrågningars portar (T068, research R5, ordlistan: Förfrågningsarkiv).

Förfrågningsarkivet sparar en förfrågan och dess dubblettnyckel i samma transaktion, så att
två samtidiga inskick bara ger en förfrågan. Ett väntat utfall returneras som ett värde.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from djpiggvar.forfragningar.doman.bokningsforfragan import Bokningsforfragan
from djpiggvar.forfragningar.doman.dubblett import MojligDubblett
from djpiggvar.forfragningar.doman.referens import Referens

__all__ = [
    "ForfraganRepository",
    "MojligDubblett",
    "ReferensenFinns",
    "Sparad",
    "Sparresultat",
]


@dataclass(frozen=True)
class Sparad:
    """Förfrågan och dubblettnyckeln är sparade."""


@dataclass(frozen=True)
class ReferensenFinns:
    """En förfrågan med samma referens finns redan. Inget sparades. Försök med en ny."""


Sparresultat = Sparad | ReferensenFinns | MojligDubblett
"""`MojligDubblett` betyder att en gällande nyckel pekar på en annan förfrågan. Inget sparades."""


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
