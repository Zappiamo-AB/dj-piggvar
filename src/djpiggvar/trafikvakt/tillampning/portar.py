"""Trafikvaktens portar (research R63): sajterna, trafiken, mätvärdena och mejlet."""

from datetime import datetime
from typing import Protocol

from djpiggvar.trafikvakt.doman.nodstopp import Nodstopp, Sajt
from djpiggvar.trafikvakt.doman.trafik import Matpunkt, Trafik


class StangningMisslyckades(Exception):
    """Sajten gick inte att stänga och är fortfarande öppen."""


class Sajtstyrning(Protocol):
    """Läser och stänger sajterna (CloudFront i drift)."""

    def sajter(self) -> tuple[Sajt, ...]: ...

    def stang(self, sajt: Sajt) -> None:
        """Kastar `StangningMisslyckades` om sajten inte gick att stänga."""
        ...


class Trafikmatare(Protocol):
    """Läser trafiken till en sajt, minut för minut."""

    def matpunkter(self, sajt: Sajt, *, fran: datetime, till: datetime) -> list[Matpunkt]: ...


class Larmvarden(Protocol):
    """Tar emot timmens trafik, som larmen i CloudWatch läser."""

    def skriv(self, timme: Trafik) -> None: ...


class Stoppmejl(Protocol):
    """Mejlar ägaren om ett nödstopp."""

    def skicka(self, nodstopp: Nodstopp) -> None: ...
