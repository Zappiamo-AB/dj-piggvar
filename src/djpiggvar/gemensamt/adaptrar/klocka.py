"""Dagens datum i Sverige. Datumgränserna i specen gäller tidszonen Europe/Stockholm (US1-10).

Tidszonsdatan kommer från paketet tzdata när systemet saknar den, som i Lambdas körmiljö.
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

STOCKHOLM = ZoneInfo("Europe/Stockholm")


def idag_i_stockholm() -> date:
    return datetime.now(STOCKHOLM).date()
