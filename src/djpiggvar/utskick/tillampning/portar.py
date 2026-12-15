"""Utskicks portar (T075, research R6): att skicka ett färdigt mejl."""

from email.message import EmailMessage
from typing import Protocol

from djpiggvar.forfragningar import Bokningsforfragan

__all__ = ["MejlByggare", "MejlSandare", "SandningMisslyckades"]


class SandningMisslyckades(Exception):
    """Mejlet blev inte skickat. Det går att försöka igen."""


class MejlSandare(Protocol):
    """Skickar ett mejl (SES i drift)."""

    def skicka(self, meddelande: EmailMessage) -> str:
        """Skickar mejlet till adressen i `To` och ger tjänstens meddelande-id.

        Kastar `SandningMisslyckades` om mejlet inte kunde skickas.
        """
        ...


class MejlByggare(Protocol):
    """Bygger de två mejlen för en förfrågan, utan att skicka dem."""

    def till_dj(self, forfragan: Bokningsforfragan) -> EmailMessage: ...

    def till_besokare(self, forfragan: Bokningsforfragan) -> EmailMessage: ...
