"""Klockan: dagens datum i Sverige och systemklockan för porten Klocka (ordlistan).

Datumgränserna i specen gäller tidszonen Europe/Stockholm (US1-10). Tidszonsdatan kommer från
paketet tzdata när systemet saknar den, som i Lambdas körmiljö. Systemklockan ger tiden i UTC.
"""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

STOCKHOLM = ZoneInfo("Europe/Stockholm")


def idag_i_stockholm() -> date:
    return datetime.now(STOCKHOLM).date()


class Systemklocka:
    """Porten Klocka med datorns klocka (T070)."""

    def nu(self) -> datetime:
        """Aktuell tidpunkt i UTC."""
        return datetime.now(UTC)
