"""Prissättningens värdeobjekt (data-model §3 och §4, ordlistan)."""

from dataclasses import dataclass
from datetime import date, time
from typing import Literal

from djpiggvar.prissattning.doman.regler import EXTRA_TIMME_TEXT_ID

Radtyp = Literal["grundpaket", "extra_timmar", "tillval", "resa"]


@dataclass(frozen=True)
class Prisforfragan:
    """Besökarens val. Datum och starttid påverkar inte priset, och eventtypen bara genom
    eventtypens egna prisregler (FR-006, FR-059).

    Reglerna som beror på prisreglerna, kommunkopplingen och dagens datum finns i
    `kontroll.kontrollera_forfragan`.
    """

    eventtyp: str
    datum: date
    starttid: time
    timmar: int
    postnummer: str
    tillval: frozenset[str]


@dataclass(frozen=True)
class Faltfel:
    """Ett fel i ett fält i prisförfrågan. `text_id` pekar på felmeddelandet i språkfilen."""

    falt: str
    text_id: str


class OgiltigPrisforfragan(ValueError):
    """Prisförfrågan bryter mot en eller flera regler. Inget prisförslag räknas ut."""

    def __init__(self, fel: tuple[Faltfel, ...]) -> None:
        super().__init__(", ".join(f"{f.falt}: {f.text_id}" for f in fel))
        self.fel = fel


@dataclass(frozen=True)
class Prisrad:
    """En rad i prisförslaget. Belopp som saknas lämnas i DJ Piggvars svar."""

    typ: Radtyp
    id: str
    text_id: str
    antal: int
    belopp_exkl_moms: int | None
    belopp_inkl_moms: int | None

    @property
    def visningstext_id(self) -> str:
        """Text-id för radens text. En extra timme har en egen text i singular (T330)."""
        if self.typ == "extra_timmar" and self.antal == 1:
            return EXTRA_TIMME_TEXT_ID
        return self.text_id


@dataclass(frozen=True)
class Prisforslag:
    """Uträknade rader, moms, totalsumma och märkningar. Aldrig bindande."""

    rader: tuple[Prisrad, ...]
    summa_exkl_moms: int
    moms: int
    summa_inkl_moms: int
    exklusive_resa: bool
    exklusive_tillval: tuple[str, ...]
    """Valda tillval utan pris, i prisreglernas ordning. Varje ger "exklusive <tillval>"."""
    ignorerade_tillval: tuple[str, ...]
    """Tillval i förfrågan som inte finns för eventtypen och togs bort, i prisreglernas
    ordning (FR-059, US1-15)."""
    kraver_kompletterande_offert: bool
    zon: str
    kommunkod: str
    prisversion: str
