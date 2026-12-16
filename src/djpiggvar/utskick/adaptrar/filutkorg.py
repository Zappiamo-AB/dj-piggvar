"""Utkorgen för den lokala servern: varje mejl sparas som en `.eml`-fil (T078).

Ersätter SES lokalt, så att ett mejl går att öppna i en mejlläsare utan att något skickas.
Filnamnet börjar med tidpunkten, så att filerna sorteras i den ordning mejlen kom.
"""

import re
from datetime import UTC, datetime
from email.message import EmailMessage
from email.utils import parseaddr
from pathlib import Path

from djpiggvar.utskick.tillampning.portar import SandningMisslyckades

OGILTIGA_TECKEN = re.compile(r"[^A-Za-z0-9@.\-]")


class FilUtkorg:
    def __init__(self, katalog: Path) -> None:
        self._katalog = katalog

    def skicka(self, meddelande: EmailMessage) -> str:
        """Sparar mejlet och ger filens namn som meddelande-id.

        Kastar `SandningMisslyckades` om katalogen eller filen inte går att skriva.
        """
        try:
            return self._spara(meddelande)
        except OSError as fel:
            raise SandningMisslyckades(type(fel).__name__) from fel

    def _spara(self, meddelande: EmailMessage) -> str:
        self._katalog.mkdir(parents=True, exist_ok=True)
        adress = parseaddr(str(meddelande["To"]))[1]
        tid = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
        namn = f"{tid}-{OGILTIGA_TECKEN.sub('_', adress)}.eml"
        (self._katalog / namn).write_bytes(meddelande.as_bytes())
        return namn
