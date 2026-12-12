"""Förfrågningars domänhändelser (T066, data-model §5b)."""

from dataclasses import dataclass
from datetime import datetime

from djpiggvar.forfragningar.doman.referens import Referens


@dataclass(frozen=True)
class ForfraganMottagen:
    """En förfrågan har sparats. Startar utskicken.

    Händelsen innehåller inga personuppgifter. Utskick hämtar förfrågan via porten
    `ForfraganRepository`.
    """

    referens: Referens
    tidpunkt: datetime
