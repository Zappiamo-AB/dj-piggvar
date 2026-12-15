"""Användningsfallet: skicka mejlen till DJ Piggvar och besökaren (T075, research R6).

Användningsfallet tar händelsen `ForfraganMottagen` och hämtar förfrågan via porten
`ForfraganRepository`. Varje mejl har en egen status. Bara ett mejl som väntar skickas, och
statusen ändras villkorat efteråt, så ett omförsök aldrig skickar ett skickat mejl igen. Ett
mejl som inte går att skicka väntar till nästa försök. Vid det sista försöket blir det
`misslyckat`.

Utskicket skickas minst en gång. Om statusen redan var ändrad efter en lyckad sändning har ett
dubbelutskick skett, och det står i resultatet. Hanteraren i Lambdan loggar resultatet.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from email.message import EmailMessage

from djpiggvar.forfragningar import (
    Bokningsforfragan,
    ForfraganMottagen,
    ForfraganRepository,
    Mejlmottagare,
    Mejlstatus,
)
from djpiggvar.utskick.doman.mejlutskick import Mejlutskick, ar_sista_forsoket
from djpiggvar.utskick.tillampning.portar import MejlByggare, MejlSandare, SandningMisslyckades


@dataclass(frozen=True)
class Utskicksberoenden:
    arkiv: ForfraganRepository
    byggare: MejlByggare
    sandare: MejlSandare


@dataclass(frozen=True)
class SkickatMejl:
    mottagare: Mejlmottagare
    ses_id: str


@dataclass(frozen=True)
class Sandningsfel:
    mottagare: Mejlmottagare
    orsak: str


@dataclass(frozen=True)
class Utskicksresultat:
    """Hur utskicket gick, så att hanteraren kan logga det."""

    kvarstar: bool
    """Minst ett mejl väntar på ett nytt försök."""
    misslyckade: tuple[Mejlmottagare, ...]
    """Mejl med status `misslyckat`, vid det här försöket eller ett tidigare."""
    skickade: tuple[SkickatMejl, ...]
    sandningsfel: tuple[Sandningsfel, ...]
    dubbelutskick: tuple[Mejlmottagare, ...]
    """Mejl som skickades fast statusen redan var ändrad. De har gått iväg två gånger."""


_Bygg = Callable[[Bokningsforfragan], EmailMessage]


@dataclass
class _Utskicket:
    """Ett pågående utskick: det som behövs för att skicka mejlen och samla utfallet."""

    beroenden: Utskicksberoenden
    forfragan: Bokningsforfragan
    sista: bool
    skickade: list[SkickatMejl] = field(default_factory=list)
    sandningsfel: list[Sandningsfel] = field(default_factory=list)
    vantar: list[Mejlmottagare] = field(default_factory=list)
    misslyckade: list[Mejlmottagare] = field(default_factory=list)
    dubbelutskick: list[Mejlmottagare] = field(default_factory=list)

    def skicka(
        self, utskick: Mejlutskick, bygg: Callable[[Bokningsforfragan], EmailMessage]
    ) -> None:
        """Skickar ett mejl och uppdaterar statusen efter utfallet."""
        try:
            meddelande_id = self.beroenden.sandare.skicka(bygg(self.forfragan))
        except SandningMisslyckades as fel:
            self.sandningsfel.append(Sandningsfel(utskick.mottagare, str(fel)))
            self._efter_misslyckad_sandning(utskick)
            return
        self.skickade.append(SkickatMejl(utskick.mottagare, meddelande_id))
        if not self._sapass(utskick.mottagare, utskick.skickat().status):
            self.dubbelutskick.append(utskick.mottagare)

    def _efter_misslyckad_sandning(self, utskick: Mejlutskick) -> None:
        if self.sista:
            self._sapass(utskick.mottagare, utskick.misslyckat().status)
            self.misslyckade.append(utskick.mottagare)
        else:
            self.vantar.append(utskick.mottagare)

    def _sapass(self, mottagare: Mejlmottagare, status: Mejlstatus) -> bool:
        return self.beroenden.arkiv.satt_mejlstatus(self.forfragan.referens, mottagare, status)

    def resultat(self) -> Utskicksresultat:
        return Utskicksresultat(
            kvarstar=bool(self.vantar),
            misslyckade=tuple(self.misslyckade),
            skickade=tuple(self.skickade),
            sandningsfel=tuple(self.sandningsfel),
            dubbelutskick=tuple(self.dubbelutskick),
        )


def skicka_bekraftelser(
    handelse: ForfraganMottagen, beroenden: Utskicksberoenden
) -> Utskicksresultat:
    """Skickar de mejl som fortfarande väntar. Kastar `LookupError` om förfrågan inte finns."""
    arkiv = beroenden.arkiv
    forfragan = arkiv.hamta(handelse.referens)
    if forfragan is None:
        raise LookupError(f"Förfrågan {handelse.referens.varde} finns inte.")
    byggare = beroenden.byggare
    att_skicka = (
        (Mejlutskick("dj", forfragan.mejl_dj), byggare.till_dj),
        (Mejlutskick("besokare", forfragan.mejl_besokare), byggare.till_besokare),
    )
    utskicket = _Utskicket(beroenden, forfragan, ar_sista_forsoket(forfragan.forsok))
    for utskick, bygg in att_skicka:
        if utskick.vantar:
            utskicket.skicka(utskick, bygg)
        elif utskick.status == "misslyckat":
            utskicket.misslyckade.append(utskick.mottagare)
    if utskicket.sandningsfel:
        arkiv.oka_forsok(forfragan.referens)
    return utskicket.resultat()
