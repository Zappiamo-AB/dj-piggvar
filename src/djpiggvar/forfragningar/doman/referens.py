"""Referensnummer för en bokningsförfrågan (T065, data-model §5 Bokningsforfragan.referens).

Numret är `DP-` och sex slumpade tecken i Crockford Base32, till exempel `DP-7K3M9Q`.
Alfabetet saknar I, L, O och U, så att numret går att läsa upp utan förväxlingar.
Att numret är unikt säkras av en villkorad skrivning: krockar det provas ett nytt.
"""

import re
import secrets
from collections.abc import Callable
from dataclasses import dataclass

CROCKFORD_BASE32 = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
ANTAL_TECKEN = 6
ANTAL_FORSOK = 5

_FORMAT = re.compile(f"DP-[{CROCKFORD_BASE32}]{{{ANTAL_TECKEN}}}")

Slump = Callable[[int], int]
"""Ger ett heltal från 0 till, men inte med, argumentet. I drift `secrets.randbelow`."""


class ReferensKrock(RuntimeError):
    """Alla försök gav en referens som redan fanns."""


@dataclass(frozen=True)
class Referens:
    """Ett giltigt referensnummer."""

    varde: str

    def __post_init__(self) -> None:
        if not _FORMAT.fullmatch(self.varde):
            raise ValueError(
                f"Referensen {self.varde!r} ska vara DP- och sex tecken i Crockford Base32."
            )

    @classmethod
    def ny(cls, slump: Slump = secrets.randbelow) -> "Referens":
        """Ett nytt slumpat referensnummer."""
        tecken = [CROCKFORD_BASE32[slump(len(CROCKFORD_BASE32))] for _ in range(ANTAL_TECKEN)]
        return cls("DP-" + "".join(tecken))

    def __str__(self) -> str:
        return self.varde


def spara_med_ny_referens(
    spara: Callable[[Referens], bool], slump: Slump = secrets.randbelow
) -> Referens:
    """Provar nya referenser tills `spara` lyckas och returnerar den som sparades.

    `spara` svarar `False` om referensen redan finns. Efter fem krockar ges `ReferensKrock`.
    Med drygt en miljard möjliga nummer händer det i praktiken aldrig.
    """
    for _ in range(ANTAL_FORSOK):
        referens = Referens.ny(slump)
        if spara(referens):
            return referens
    raise ReferensKrock(f"Ingen ledig referens efter {ANTAL_FORSOK} försök.")
