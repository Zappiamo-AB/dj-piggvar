"""Trafiken till sajten och gränserna för den (US7, FR-062, research R63)."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import Enum


@dataclass(frozen=True)
class Trafik:
    """Antalet anrop och datamängden under en tid."""

    anrop: int = 0
    byte: int = 0

    def __add__(self, annan: "Trafik") -> "Trafik":
        return Trafik(anrop=self.anrop + annan.anrop, byte=self.byte + annan.byte)


@dataclass(frozen=True)
class Matpunkt:
    """Trafiken under den minut som börjar vid `start`."""

    start: datetime
    trafik: Trafik


def trafiken_sedan(tidpunkt: datetime, matpunkter: Iterable[Matpunkt]) -> Trafik:
    """Summan av de minuter som började vid `tidpunkt` eller senare."""
    return sum((punkt.trafik for punkt in matpunkter if punkt.start >= tidpunkt), Trafik())


@dataclass(frozen=True)
class Trafikgrans:
    """Ett antal anrop och en datamängd. Gränsen är nådd när något av dem är nått.

    Båda är större än 0, annars är gränsen alltid nådd.
    """

    anrop: int
    byte: int

    def __post_init__(self) -> None:
        if self.anrop <= 0 or self.byte <= 0:
            raise ValueError(
                f"Trafikgränsen {self.anrop} anrop och {self.byte} byte ska ha tal större än 0."
            )

    def ar_nadd(self, *, anrop: int, byte: int) -> bool:
        return anrop >= self.anrop or byte >= self.byte


class Period(Enum):
    """Tiden som en gräns gäller för."""

    TIMME = "timme"
    DYGN = "dygn"


@dataclass(frozen=True)
class NaddGrans:
    """En gräns för stopp som är nådd, och trafiken som nådde den."""

    period: Period
    grans: Trafikgrans
    uppmatt: Trafik


@dataclass(frozen=True)
class Trafikgranser:
    """Nivåerna i `config/trafikvakt.toml`. `larm_timme` används av larmen i `infra/`."""

    larm_timme: Trafikgrans
    stopp_timme: Trafikgrans
    stopp_dygn: Trafikgrans

    def nadda_stopp(self, *, timme: Trafik, dygn: Trafik) -> tuple[NaddGrans, ...]:
        """Gränserna för stopp som är nådda. Tom om sajten ska vara öppen."""
        granser = (
            NaddGrans(Period.TIMME, self.stopp_timme, timme),
            NaddGrans(Period.DYGN, self.stopp_dygn, dygn),
        )
        return tuple(
            nadd
            for nadd in granser
            if nadd.grans.ar_nadd(anrop=nadd.uppmatt.anrop, byte=nadd.uppmatt.byte)
        )
