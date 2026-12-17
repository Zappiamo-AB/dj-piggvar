"""Strukturerade JSON-loggar utan personuppgifter (constitution, Säkerhet och drift).

Loggar innehåller referensnummer och tekniska id:n, aldrig namn, e-post, telefon eller adress.

Loggaren har egen nivå INFO. Lambdas Python-runtime sätter rotloggaren på WARNING, och utan
egen nivå skulle INFO-posterna inte nå CloudWatch (T257).
"""

import json
import logging
from typing import Any

LOGGARE = logging.getLogger("djpiggvar")
LOGGARE.setLevel(logging.INFO)
PERSONUPPGIFTER = frozenset(
    {"namn", "epost", "telefon", "adress", "fritext", "fakturaadress", "foretagsnamn", "ip"}
)


class JsonFormat(logging.Formatter):
    """En JSON-rad per loggpost: niva, handelse och fälten som skickades med."""

    def format(self, record: logging.LogRecord) -> str:
        rad: dict[str, Any] = {"niva": record.levelname, "handelse": record.getMessage()}
        rad.update(getattr(record, "falt", {}))
        return json.dumps(rad, ensure_ascii=False, default=str)


def logga(handelse: str, niva: int = logging.INFO, **falt: object) -> None:
    """Loggar en händelse. Vägrar fält som kan innehålla personuppgifter."""
    forbjudna = PERSONUPPGIFTER.intersection(falt)
    if forbjudna:
        raise ValueError(f"Fälten {sorted(forbjudna)} kan innehålla en personuppgift.")
    LOGGARE.log(niva, handelse, extra={"falt": falt})
