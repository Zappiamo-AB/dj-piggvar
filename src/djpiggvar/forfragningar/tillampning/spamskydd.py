"""Skyddet mot missbruk för förfrågningar (FR-018, research R7, data-model §6).

Honeypot: fältet `webbplats` är dolt för människor. Är det ifyllt svarar servern som vid ett
lyckat inskick, men sparar och skickar inget. Begränsningar: högst 5 förfrågningar per
IP-adress och timme, 20 per IP-adress och dygn och 3 per e-postadress och dygn. IP-adressen
och e-postadressen sparas bara som SHA-256 i räknarna.
"""

from dataclasses import dataclass
from datetime import datetime

from djpiggvar.forfragningar.doman.varden import normalisera_epost
from djpiggvar.gemensamt.tillampning.begransning import Begransning, Regel, inom_gransen

IP_TIMME = Regel("ip_timme", 5, "timme")
IP_DYGN = Regel("ip_dygn", 20, "dygn")
EPOST_DYGN = Regel("epost_dygn", 3, "dygn")


@dataclass(frozen=True)
class Avsandare:
    """Den som skickar förfrågan: IP-adressen från CloudFront och e-postadressen i formuläret."""

    ip: str
    epost: str


def ar_honeypot_ifylld(webbplats: str) -> bool:
    """Sant om det dolda fältet har text. Då är inskicket spam."""
    return webbplats.strip() != ""


def overskriden_regel(begransning: Begransning, avsandare: Avsandare, nu: datetime) -> Regel | None:
    """Räknar förfrågan och svarar med den första regeln som är överskriden, eller None.

    Reglerna prövas i ordning, och räkningen slutar vid den första som stoppar.
    Kastar RaknarenSvararInte om räknarna inte går att nå (research R7: stoppa hellre).
    """
    epost = normalisera_epost(avsandare.epost)
    regler = ((IP_TIMME, avsandare.ip), (IP_DYGN, avsandare.ip), (EPOST_DYGN, epost))
    for regel, varde in regler:
        if not inom_gransen(begransning, regel, varde, nu):
            return regel
    return None
