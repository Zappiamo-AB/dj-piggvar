"""Begränsning av anrop per avsändare (FR-018, research R7, data-model §6).

Varje regel räknar anrop per avsändare i ett tidsfönster (en timme eller ett dygn i UTC).
Avsändaren, till exempel en IP-adress, sparas bara som SHA-256. Räknaren raderas när
fönstret är slut.
"""

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal, Protocol

Fonster = Literal["timme", "dygn"]


@dataclass(frozen=True)
class Regel:
    """Högst `max_antal` anrop per avsändare och fönster."""

    namn: str
    max_antal: int
    fonster: Fonster


PRIS_IP_TIMME = Regel("pris_ip_timme", 120, "timme")


class RaknarenSvararInte(RuntimeError):
    """Räknarna går inte att nå. Anropet stoppas hellre än släpps igenom (research R7)."""


class Begransning(Protocol):
    """Porten mot lagringen av räknarna (DynamoDB i drift, minnet lokalt)."""

    def oka(self, nyckel: str, radera_efter: int) -> int:
        """Ökar räknaren för `nyckel` med ett och returnerar det nya antalet.

        `radera_efter` är tiden i sekunder sedan 1970 när räknaren får raderas.
        Kastar RaknarenSvararInte om lagringen inte svarar.
        """
        ...


def inom_gransen(begransning: Begransning, regel: Regel, avsandare: str, nu: datetime) -> bool:
    """Räknar anropet och svarar om avsändaren fortfarande är inom gränsen."""
    fonster, slut = _fonster(regel.fonster, nu)
    nyckel = f"GRANS#{regel.namn}#{_hash(avsandare)}#{fonster}"
    return begransning.oka(nyckel, slut) <= regel.max_antal


def _hash(avsandare: str) -> str:
    return hashlib.sha256(avsandare.encode("utf-8")).hexdigest()


def _fonster(fonster: Fonster, nu: datetime) -> tuple[str, int]:
    """Fönstrets början som text (`2027-06-14T20` eller `2027-06-14`) och dess slut."""
    utc = nu.astimezone(UTC)
    if fonster == "timme":
        borjan = utc.replace(minute=0, second=0, microsecond=0)
        return borjan.strftime("%Y-%m-%dT%H"), int((borjan + timedelta(hours=1)).timestamp())
    borjan = utc.replace(hour=0, minute=0, second=0, microsecond=0)
    return borjan.strftime("%Y-%m-%d"), int((borjan + timedelta(days=1)).timestamp())
