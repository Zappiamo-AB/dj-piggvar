"""Användningsfallet: kontrollera trafiken och stäng sajten vid en attack (US7, research R63).

Trafiken till alla sajter räknas ihop. Timmens trafik skrivs till larmen före ett stopp, så att
larmet går även om stoppet misslyckas. Bara en öppen sajt stängs, så en stängd sajt ger inget
nytt mejl.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from djpiggvar.trafikvakt.doman.nodstopp import MisslyckadStangning, Nodstopp, Sajt
from djpiggvar.trafikvakt.doman.trafik import NaddGrans, Trafik, Trafikgranser, trafiken_sedan
from djpiggvar.trafikvakt.tillampning.portar import (
    Larmvarden,
    Sajtstyrning,
    StangningMisslyckades,
    Stoppmejl,
    Trafikmatare,
)

EN_TIMME = timedelta(hours=1)
ETT_DYGN = timedelta(days=1)


@dataclass(frozen=True)
class Vaktberoenden:
    granser: Trafikgranser
    styrning: Sajtstyrning
    matare: Trafikmatare
    larmvarden: Larmvarden
    mejl: Stoppmejl


@dataclass(frozen=True)
class Kontrollresultat:
    """Trafiken och ett eventuellt nödstopp, så att hanteraren kan logga dem."""

    timme: Trafik
    dygn: Trafik
    nodstopp: Nodstopp | None


def kontrollera_trafiken(beroenden: Vaktberoenden, nu: datetime) -> Kontrollresultat:
    hel_minut = nu.replace(second=0, microsecond=0)
    sajter = beroenden.styrning.sajter()
    timme, dygn = _trafiken(sajter, beroenden.matare, hel_minut)
    beroenden.larmvarden.skriv(timme)
    nadda = beroenden.granser.nadda_stopp(timme=timme, dygn=dygn)
    nodstopp = None
    if nadda and any(sajt.ar_oppen for sajt in sajter):
        nodstopp = _stang(sajter, nadda, beroenden.styrning)
        beroenden.mejl.skicka(nodstopp)
    return Kontrollresultat(timme, dygn, nodstopp)


def _trafiken(
    sajter: tuple[Sajt, ...], matare: Trafikmatare, nu: datetime
) -> tuple[Trafik, Trafik]:
    """Alla sajters trafik den senaste timmen och det senaste dygnet."""
    timme, dygn = Trafik(), Trafik()
    for sajt in sajter:
        matpunkter = matare.matpunkter(sajt, fran=nu - ETT_DYGN, till=nu)
        timme += trafiken_sedan(max(nu - EN_TIMME, sajt.senast_andrad), matpunkter)
        dygn += trafiken_sedan(max(nu - ETT_DYGN, sajt.senast_andrad), matpunkter)
    return timme, dygn


def _stang(
    sajter: tuple[Sajt, ...], nadda: tuple[NaddGrans, ...], styrning: Sajtstyrning
) -> Nodstopp:
    """Stänger varje öppen sajt. Går en inte att stänga prövas nästa ändå (US7-9)."""
    misslyckade: list[MisslyckadStangning] = []
    for sajt in sajter:
        if not sajt.ar_oppen:
            continue
        try:
            styrning.stang(sajt)
        except StangningMisslyckades as fel:
            misslyckade.append(MisslyckadStangning(sajt, str(fel)))
    oppna = [misslyckad.sajt for misslyckad in misslyckade]
    stangda = tuple(sajt for sajt in sajter if sajt not in oppna)
    return Nodstopp(nadda, stangda, tuple(misslyckade))
