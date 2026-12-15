"""Användningsfallet: skicka mejlen till DJ Piggvar och besökaren (T075, research R6).

Varje mejl har en egen status. Bara ett mejl som väntar skickas, och statusen ändras villkorat
efteråt, så ett omförsök skickar aldrig samma mejl två gånger. Ett mejl som inte går att skicka
väntar till nästa försök. Vid det sista försöket blir det `misslyckat`.
"""

import logging
from dataclasses import dataclass
from email.message import EmailMessage

from djpiggvar.forfragningar import (
    Bokningsforfragan,
    ForfraganRepository,
    Mejlmottagare,
    Referens,
)
from djpiggvar.gemensamt.adaptrar.loggning import logga
from djpiggvar.utskick.doman.mejlutskick import Mejlutskick, ar_sista_forsoket
from djpiggvar.utskick.tillampning.portar import MejlByggare, MejlSandare, SandningMisslyckades


@dataclass(frozen=True)
class Utskicksberoenden:
    arkiv: ForfraganRepository
    byggare: MejlByggare
    sandare: MejlSandare


@dataclass(frozen=True)
class Utskicksresultat:
    """Hur utskicket gick: vilka mejl som väntar på ett nytt försök och vilka som gav upp."""

    kvarstar: bool
    misslyckade: tuple[Mejlmottagare, ...]


def skicka_bekraftelser(
    forfragan: Bokningsforfragan, beroenden: Utskicksberoenden
) -> Utskicksresultat:
    """Skickar de mejl som fortfarande väntar. Kastar `LookupError` om förfrågan inte är sparad."""
    referens = forfragan.referens
    status = beroenden.arkiv.utskicksstatus(referens)
    if status is None:
        raise LookupError(f"Förfrågan {referens.varde} finns inte.")
    byggare = beroenden.byggare
    att_skicka = (
        (Mejlutskick("dj", status.mejl_dj), byggare.till_dj),
        (Mejlutskick("besokare", status.mejl_besokare), byggare.till_besokare),
    )
    sista = ar_sista_forsoket(status.forsok)
    gav_upp: list[Mejlmottagare] = []
    vantar: list[Mejlmottagare] = []
    for utskick, bygg in att_skicka:
        if not utskick.vantar or _skickades(beroenden, referens, utskick, bygg(forfragan)):
            continue
        if sista:
            beroenden.arkiv.satt_mejlstatus(referens, utskick.mottagare, "misslyckat")
            gav_upp.append(utskick.mottagare)
        else:
            vantar.append(utskick.mottagare)
    if gav_upp or vantar:
        beroenden.arkiv.oka_forsok(referens)
    return Utskicksresultat(kvarstar=bool(vantar), misslyckade=tuple(gav_upp))


def _skickades(
    beroenden: Utskicksberoenden, referens: Referens, utskick: Mejlutskick, mejl: EmailMessage
) -> bool:
    """Skickar mejlet och markerar det som skickat. Ger `False` om SES inte tog emot det."""
    try:
        meddelande_id = beroenden.sandare.skicka(mejl)
    except SandningMisslyckades as fel:
        logga("mejl_misslyckades", logging.WARNING, referens=referens.varde, orsak=str(fel))
        return False
    beroenden.arkiv.satt_mejlstatus(referens, utskick.mottagare, utskick.skickat().status)
    logga(
        "mejl_skickat", referens=referens.varde, mottagare=utskick.mottagare, ses_id=meddelande_id
    )
    return True
