"""Dubblettnyckeln för en bokningsförfrågan (research R5, data-model §6, ordlistan: Dubblett).

Samma förfrågan skickad igen inom 10 minuter är en dubblett och får samma referens. Nyckeln
är SHA-256 av det normaliserade innehållet: e-post, datum, starttid, timmar, postnummer och
tillval. Namn, telefon, adress och fritext ingår inte. Posten `DUBBLETT#<sha256>` sparas med
referensen och raderas efter 10 minuter.
"""

import hashlib
from datetime import datetime

from djpiggvar.forfragningar.doman.varden import Forfragningsuppgifter, normalisera_epost

DUBBLETT_TTL_SEKUNDER = 10 * 60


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
