"""Porten Klocka i den delade kärnan (ordlistan).

Användningsfallen frågar klockan i stället för att läsa systemklockan, så att tester kan
styra tiden.
"""

from datetime import datetime
from typing import Protocol


class Klocka(Protocol):
    def nu(self) -> datetime:
        """Aktuell tidpunkt i UTC."""
        ...
