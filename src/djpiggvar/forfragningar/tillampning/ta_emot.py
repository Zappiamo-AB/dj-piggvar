"""Användningsfallet ta emot en bokningsförfrågan (T069, research R5, R7 och R10, FR-056).

Ordningen är (1) honeypot, (2) läsning av dubblettnyckeln, (3) begränsningarna, (4) omräkning
och jämförelse med den visade summan och (5) sparande med nyckeln. En möjlig dubblett räknas
alltså inte mot begränsningarna. Ett väntat utfall returneras som ett värde. Tekniska fel,
som att räknarna inte svarar, är undantag.
"""

import secrets
from dataclasses import dataclass, field
from datetime import datetime

from djpiggvar.forfragningar.doman.bokningsforfragan import Bokningsforfragan, OmraknatPris
from djpiggvar.forfragningar.doman.dubblett import MojligDubblett, dubblettnyckel
from djpiggvar.forfragningar.doman.referens import Referens, Slump, spara_med_ny_referens
from djpiggvar.forfragningar.tillampning.inskick import Inskick
from djpiggvar.forfragningar.tillampning.portar import (
    ForfraganRepository,
    ReferensenFinns,
    Sparresultat,
)
from djpiggvar.forfragningar.tillampning.spamskydd import (
    Avsandare,
    ar_honeypot_ifylld,
    overskriden_regel,
)
from djpiggvar.gemensamt.tillampning.begransning import Begransning, Regel
from djpiggvar.gemensamt.tillampning.klocka import Klocka
from djpiggvar.prissattning import Prisberakning, Prisforslag


@dataclass(frozen=True)
class Mottagen:
    """Förfrågan är sparad, med referensen och det omräknade prisförslaget."""

    referens: Referens
    prisforslag: Prisforslag


@dataclass(frozen=True)
class HoneypotIfylld:
    """Inskicket är spam. Svaret ser lyckat ut, men inget sparas eller skickas (R7)."""


@dataclass(frozen=True)
class Begransad:
    """En begränsning stoppade inskicket. Inget sparas (FR-018)."""

    regel: Regel


@dataclass(frozen=True)
class PrisAndrat:
    """Det omräknade priset skiljer sig från det visade. Inget sparas (R10)."""

    prisforslag: Prisforslag


Utfall = Mottagen | HoneypotIfylld | MojligDubblett | Begransad | PrisAndrat


@dataclass(frozen=True)
class Beroenden:
    """Portarna som användningsfallet behöver. Kompositionsroten väljer adaptrarna."""

    prisberakning: Prisberakning
    begransning: Begransning
    repository: ForfraganRepository
    klocka: Klocka
    slump: Slump = secrets.randbelow


def ta_emot_forfragan(inskick: Inskick, ip: str, beroenden: Beroenden) -> Utfall:
    """Tar emot ett inskick från IP-adressen `ip` och sparar det om inget stoppar."""
    if ar_honeypot_ifylld(inskick.webbplats):
        return HoneypotIfylld()
    nu = beroenden.klocka.nu()
    nyckel = dubblettnyckel(inskick.uppgifter)
    dubblett = beroenden.repository.gallande_dubblett(nyckel, nu)
    if dubblett is not None and not dubblett.far_ersattas(nu, inskick.skicka_igen):
        return dubblett
    avsandare = Avsandare(ip=ip, epost=inskick.uppgifter.kontakt.epost)
    regel = overskriden_regel(beroenden.begransning, avsandare, nu)
    if regel is not None:
        return Begransad(regel=regel)
    pris = _omraknat_pris(inskick, beroenden.prisberakning)
    if _priset_har_andrats(inskick, pris.prisforslag):
        return PrisAndrat(prisforslag=pris.prisforslag)
    sparning = _Sparning(inskick, pris, nyckel, nu, beroenden.repository)
    return sparning.spara_med_ny_referens(beroenden.slump)


def _omraknat_pris(inskick: Inskick, prisberakning: Prisberakning) -> OmraknatPris:
    """Priset räknat på servern med de gällande prisreglerna (FR-014)."""
    return OmraknatPris(
        prisforfragan=inskick.prisforfragan,
        prisforslag=prisberakning.rakna_ut(inskick.prisforfragan),
        gallande_prisversion=prisberakning.prisregler().prisversion,
    )


def _priset_har_andrats(inskick: Inskick, prisforslag: Prisforslag) -> bool:
    """Sant om besökaren såg en annan totalsumma. Saknas den visade summan jämförs inget."""
    visad = inskick.visad_summa_inkl_moms
    return visad is not None and visad != prisforslag.summa_inkl_moms


@dataclass
class _Sparning:
    """Sparar förfrågan med en ny referens per försök och kommer ihåg det senaste utfallet."""

    inskick: Inskick
    pris: OmraknatPris
    nyckel: str
    nu: datetime
    repository: ForfraganRepository
    resultat: Sparresultat = field(default_factory=ReferensenFinns)

    def spara_med_ny_referens(self, slump: Slump) -> Mottagen | MojligDubblett:
        """Krockar referensen provas en ny. Pekar nyckeln på en annan förfrågan sparas inget."""
        referens = spara_med_ny_referens(self.forsok, slump)
        if isinstance(self.resultat, MojligDubblett):
            return self.resultat
        return Mottagen(referens=referens, prisforslag=self.pris.prisforslag)

    def forsok(self, referens: Referens) -> bool:
        """Sparar med referensen. Falskt bara om referensen redan fanns."""
        forfragan, _ = Bokningsforfragan.ta_emot(
            referens=referens, skapad=self.nu, uppgifter=self.inskick.uppgifter, pris=self.pris
        )
        self.resultat = self.repository.spara(
            forfragan, dubblettnyckel=self.nyckel, skicka_igen=self.inskick.skicka_igen
        )
        return self.resultat != ReferensenFinns()
