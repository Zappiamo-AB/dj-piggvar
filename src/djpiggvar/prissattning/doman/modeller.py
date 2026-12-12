"""Prissättningens värdeobjekt (data-model §3 och §4, ordlistan).

Valideringen av Prisforfragan läggs till i US1 (T041).
"""

from dataclasses import dataclass
from datetime import date, time
from typing import Literal

Radtyp = Literal["grundpaket", "extra_timmar", "tillval", "resa"]


@dataclass(frozen=True)
class Prisforfragan:
    """Besökarens val. Eventtyp, datum och starttid påverkar inte priset (FR-006)."""

    eventtyp: str
    datum: date
    starttid: time
    timmar: int
    postnummer: str
    tillval: frozenset[str]


@dataclass(frozen=True)
class Prisrad:
    typ: Radtyp
    id: str
    text_id: str
    antal: int
    belopp_exkl_moms: int | None
    belopp_inkl_moms: int | None


@dataclass(frozen=True)
class Prisforslag:
    """Uträknade rader, moms, totalsumma och märkningar. Aldrig bindande."""

    rader: tuple[Prisrad, ...]
    summa_exkl_moms: int
    moms: int
    summa_inkl_moms: int
    exklusive_resa: bool
    exklusive_silent_disco: bool
    kraver_kompletterande_offert: bool
    zon: str
    kommunkod: str
    prisversion: str
