"""Nödstoppet: sajterna som trafikvakten stänger när en gräns för stopp är nådd (US7)."""

from dataclasses import dataclass
from datetime import datetime

from djpiggvar.trafikvakt.doman.trafik import NaddGrans


@dataclass(frozen=True)
class Sajt:
    """Produktionen eller testmiljön. `id` är id:t för sajtens distribution i CloudFront."""

    id: str
    adress: str
    ar_oppen: bool
    senast_andrad: datetime
    """Trafiken räknas från den här tiden, så att trafiken före ett öppnande inte stänger
    sajten igen (US7-8)."""


@dataclass(frozen=True)
class MisslyckadStangning:
    """En sajt som inte gick att stänga och därför fortfarande är öppen (US7-9)."""

    sajt: Sajt
    orsak: str


@dataclass(frozen=True)
class Nodstopp:
    """Varför sajten stängdes och hur det gick."""

    nadda_granser: tuple[NaddGrans, ...]
    stangda: tuple[Sajt, ...]
    """Alla sajter som är stängda nu, också en som var stängd sedan tidigare."""
    misslyckade: tuple[MisslyckadStangning, ...]
