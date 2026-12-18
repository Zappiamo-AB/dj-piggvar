"""Strukturerade JSON-loggar utan personuppgifter (constitution, Säkerhet och drift).

Loggar innehåller referensnummer och tekniska id:n, aldrig namn, e-post, telefon eller adress.

Loggaren har egen nivå INFO och en egen hanterare med `JsonFormat`. Lambdas Python-runtime
sätter rotloggaren på WARNING, och dess hanterare skriver bara händelsens namn, så utan
det här skulle INFO-posterna och deras fält inte nå CloudWatch (T257).
"""

import json
import logging
import sys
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


def _skriv_json_till_stdout(loggare: logging.Logger) -> None:
    """Ger loggaren en egen hanterare som skriver JSON-rader till stdout, som Lambda skickar
    till CloudWatch. Posterna går inte vidare till rotloggaren, så varje rad skrivs en gång
    och Lambdas egen hanterare tappar inte fälten (T257)."""
    hanterare = logging.StreamHandler(sys.stdout)
    hanterare.setFormatter(JsonFormat())
    loggare.addHandler(hanterare)
    loggare.propagate = False


_skriv_json_till_stdout(LOGGARE)


def logga(handelse: str, niva: int = logging.INFO, **falt: object) -> None:
    """Loggar en händelse. Vägrar fält som kan innehålla personuppgifter."""
    forbjudna = PERSONUPPGIFTER.intersection(falt)
    if forbjudna:
        raise ValueError(f"Fälten {sorted(forbjudna)} kan innehålla en personuppgift.")
    LOGGARE.log(niva, handelse, extra={"falt": falt})
