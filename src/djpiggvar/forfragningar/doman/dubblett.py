"""Dubblettnyckeln för en bokningsförfrågan (research R5, data-model §6, ordlistan: Dubblett).

Samma e-post och samma event inom 10 minuter är en möjlig dubblett (FR-056). Nyckeln
är SHA-256 av det normaliserade innehållet: e-post, datum, starttid, timmar, postnummer och
tillval. Namn, telefon, adress och fritext ingår inte. Posten `DUBBLETT#<sha256>` sparas med
referensen och tiden för förfrågan. DynamoDB raderar den efter 10 minuter, men oftast först
inom ett par dygn, så nyckeln gäller bara om den är högst 10 minuter gammal.
"""

import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta

from djpiggvar.forfragningar.doman.referens import Referens
from djpiggvar.forfragningar.doman.varden import Forfragningsuppgifter, normalisera_epost

DUBBLETT_TTL_SEKUNDER = 10 * 60
DUBBLETT_GILTIGHET = timedelta(seconds=DUBBLETT_TTL_SEKUNDER)


@dataclass(frozen=True)
class MojligDubblett:
    """Förfrågan som en dubblettnyckel pekar på, och när den sparades (FR-056)."""

    referens: Referens
    skapad: datetime

    def galler_vid(self, nu: datetime) -> bool:
        """Sant om nyckeln är högst 10 minuter gammal vid tiden `nu`."""
        return nu - self.skapad <= DUBBLETT_GILTIGHET

    def far_ersattas(self, skapad: datetime, skicka_igen: Referens | None) -> bool:
        """Sant om nyckeln får peka på en ny förfrågan som skapas vid tiden `skapad`.

        Det får den när den inte längre gäller, eller när besökaren har svarat ja på frågan
        om just den här förfrågan (research R5).
        """
        return not self.galler_vid(skapad) or self.referens == skicka_igen


def dubblettnyckel(uppgifter: Forfragningsuppgifter) -> str:
    """`DUBBLETT#` och SHA-256 av det normaliserade innehållet."""
    innehall = _normaliserat_innehall(uppgifter)
    return "DUBBLETT#" + hashlib.sha256(innehall.encode("utf-8")).hexdigest()


def dubblett_radera_efter(nu: datetime) -> int:
    """Tiden i sekunder sedan 1970 när dubblettnyckeln får raderas: 10 minuter fram."""
    return int(nu.timestamp()) + DUBBLETT_TTL_SEKUNDER


def _normaliserat_innehall(uppgifter: Forfragningsuppgifter) -> str:
    """Fälten i en fast ordning, med e-post i gemener, postnummer utan blanksteg och
    tillvalen sorterade, så att samma förfrågan alltid ger samma text."""
    event = uppgifter.event
    falt = [
        normalisera_epost(uppgifter.kontakt.epost),
        event.datum.isoformat(),
        event.starttid.strftime("%H:%M"),
        str(event.timmar),
        "".join(event.postnummer.split()),
        ",".join(sorted(event.tillval)),
    ]
    return "|".join(falt)
