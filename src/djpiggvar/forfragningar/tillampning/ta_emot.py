"""Användningsfallet ta emot en bokningsförfrågan (T069, T220, T223, research R5, R7 och R10).

Ordningen är (1) omräkning av priset, där ett ogiltigt event stoppar, (2) honeypot, (3) läsning
av dubblettnyckeln, (4) begränsningarna, (5) jämförelse med den visade summan och (6) sparande
med nyckeln från steg 3. Efter steg 2 tas tillval som inte finns för eventtypen bort, så att de
inte sparas (FR-060). Priset räknas en gång. En möjlig dubblett räknas inte mot
begränsningarna (FR-056). Taket för bekräftelser räknas bara i steg 6, när förfrågan sparas, och
över taket sparas förfrågan utan bekräftelse till besökaren (FR-059). Ett väntat utfall
returneras som ett värde. Tekniska fel, som att räknarna inte svarar, är undantag.
"""

import secrets
from dataclasses import dataclass, replace
from datetime import datetime

from djpiggvar.forfragningar.doman.bokningsforfragan import Bokningsforfragan, OmraknatPris
from djpiggvar.forfragningar.doman.dubblett import MojligDubblett, dubblettnyckel
from djpiggvar.forfragningar.doman.referens import (
    ANTAL_FORSOK,
    Referens,
    ReferensKrock,
    Slump,
)
from djpiggvar.forfragningar.tillampning.inskick import Inskick
from djpiggvar.forfragningar.tillampning.portar import (
    ForfraganRepository,
    Sparad,
)
from djpiggvar.forfragningar.tillampning.spamskydd import (
    Avsandare,
    ar_honeypot_ifylld,
    over_bekraftelsetaket,
    overskriden_regel,
)
from djpiggvar.gemensamt.tillampning.begransning import Begransning, Regel
from djpiggvar.gemensamt.tillampning.klocka import Klocka
from djpiggvar.prissattning import Faltfel, OgiltigPrisforfragan, Prisberakning, Prisforslag


@dataclass(frozen=True)
class Mottagen:
    """Förfrågan är sparad, med referensen och det omräknade prisförslaget.

    `bekraftelse_skickas` är falskt när taket för bekräftelser per dygn var nått (FR-059).
    """

    referens: Referens
    prisforslag: Prisforslag
    bekraftelse_skickas: bool = True


@dataclass(frozen=True)
class OgiltigtEvent:
    """Eventet går inte att prissätta, till exempel ett postnummer som inte finns (US2-5).

    Inget sparas och inget räknas mot begränsningarna.
    """

    fel: tuple[Faltfel, ...]


@dataclass(frozen=True)
class HoneypotIfylld:
    """Inskicket är spam. Svaret ser lyckat ut, men inget sparas eller skickas (R7).

    Det falska kvittot visar det uträknade priset (ägarens beslut 2026-12-13, T223).
    """

    prisforslag: Prisforslag


@dataclass(frozen=True)
class Begransad:
    """En begränsning stoppade inskicket. Inget sparas (FR-018)."""

    regel: Regel


@dataclass(frozen=True)
class PrisAndrat:
    """Det omräknade priset skiljer sig från det visade. Inget sparas (R10)."""

    prisforslag: Prisforslag


Utfall = Mottagen | OgiltigtEvent | HoneypotIfylld | MojligDubblett | Begransad | PrisAndrat


@dataclass(frozen=True)
class Beroenden:
    """Portarna som användningsfallet behöver. Kompositionsroten väljer adaptrarna."""

    prisberakning: Prisberakning
    begransning: Begransning
    repository: ForfraganRepository
    klocka: Klocka
    slump: Slump = secrets.randbelow


@dataclass(frozen=True)
class _Sparunderlag:
    """Det som sparandet behöver: inskicket och det som `ta_emot_forfragan` har räknat fram.

    Det framräknade är det omräknade priset, tidpunkten och dubblettnyckeln.
    """

    inskick: Inskick
    pris: OmraknatPris
    nu: datetime
    dubblettnyckel: str


def ta_emot_forfragan(inskick: Inskick, ip: str, beroenden: Beroenden) -> Utfall:
    """Tar emot ett inskick från IP-adressen `ip` och sparar det om inget stoppar."""
    try:
        pris = _omraknat_pris(inskick, beroenden.prisberakning)
    except OgiltigPrisforfragan as ogiltig:
        return OgiltigtEvent(fel=ogiltig.fel)
    if ar_honeypot_ifylld(inskick.webbplats):
        return HoneypotIfylld(prisforslag=pris.prisforslag)
    inskick, pris = _utan_ignorerade_tillval(inskick, pris)
    return _ta_emot_med_pris(inskick, ip, pris, beroenden)


def _ta_emot_med_pris(
    inskick: Inskick, ip: str, pris: OmraknatPris, beroenden: Beroenden
) -> Utfall:
    """Steg 3–6: dubblettnyckeln, begränsningarna, den visade summan och sparandet."""
    nu = beroenden.klocka.nu()
    nyckel = dubblettnyckel(inskick.uppgifter)
    dubblett = beroenden.repository.gallande_dubblett(nyckel, nu)
    if dubblett is not None and not dubblett.far_ersattas(nu, inskick.skicka_igen):
        return dubblett
    avsandare = Avsandare(ip=ip, epost=inskick.uppgifter.kontakt.epost)
    regel = overskriden_regel(beroenden.begransning, avsandare, nu)
    if regel is not None:
        return Begransad(regel=regel)
    if _priset_har_andrats(inskick, pris.prisforslag):
        return PrisAndrat(prisforslag=pris.prisforslag)
    return _spara(_Sparunderlag(inskick, pris, nu, nyckel), beroenden)


def _omraknat_pris(inskick: Inskick, prisberakning: Prisberakning) -> OmraknatPris:
    """Priset räknat på servern med de gällande prisreglerna (FR-014)."""
    return OmraknatPris(
        prisforfragan=inskick.prisforfragan,
        prisforslag=prisberakning.rakna_ut(inskick.prisforfragan),
        gallande_prisversion=prisberakning.prisregler().prisversion,
    )


def _utan_ignorerade_tillval(inskick: Inskick, pris: OmraknatPris) -> tuple[Inskick, OmraknatPris]:
    """Tar bort tillvalen som inte finns för eventtypen, så att de inte sparas (US2-16).

    Priset är redan räknat utan dem, och prisförslaget säger vilka som togs bort (FR-060).
    """
    tillval = inskick.prisforfragan.tillval - set(pris.prisforslag.ignorerade_tillval)
    prisforfragan = replace(inskick.prisforfragan, tillval=tillval)
    event = replace(inskick.uppgifter.event, tillval=tillval)
    uppgifter = replace(inskick.uppgifter, event=event)
    inskick = replace(inskick, uppgifter=uppgifter, prisforfragan=prisforfragan)
    return inskick, replace(pris, prisforfragan=prisforfragan)


def _priset_har_andrats(inskick: Inskick, prisforslag: Prisforslag) -> bool:
    """Sant om besökaren såg en annan totalsumma. Saknas den visade summan jämförs inget."""
    visad = inskick.visad_summa_inkl_moms
    return visad is not None and visad != prisforslag.summa_inkl_moms


def _spara(underlag: _Sparunderlag, beroenden: Beroenden) -> Mottagen | MojligDubblett:
    """Räknar förfrågan mot taket för bekräftelser och sparar den med en ny referens per
    försök. Krockar referensen provas en ny.

    Pekar dubblettnyckeln på en annan förfrågan sparas inget. Efter fem krockar ges
    `ReferensKrock`. Med drygt en miljard möjliga nummer händer det i praktiken aldrig.
    """
    inskick = underlag.inskick
    over_taket = over_bekraftelsetaket(beroenden.begransning, underlag.nu)
    for _ in range(ANTAL_FORSOK):
        referens = Referens.ny(beroenden.slump)
        forfragan = _ny_forfragan(referens, underlag, over_taket)
        resultat = beroenden.repository.spara(
            forfragan, dubblettnyckel=underlag.dubblettnyckel, skicka_igen=inskick.skicka_igen
        )
        if isinstance(resultat, MojligDubblett):
            return resultat
        if isinstance(resultat, Sparad):
            return Mottagen(referens, underlag.pris.prisforslag, bekraftelse_skickas=not over_taket)
    raise ReferensKrock(f"Ingen ledig referens efter {ANTAL_FORSOK} försök.")


def _ny_forfragan(
    referens: Referens, underlag: _Sparunderlag, over_taket: bool
) -> Bokningsforfragan:
    """Förfrågan som ska sparas. Över taket får besökaren ingen bekräftelse (FR-059)."""
    forfragan, _ = Bokningsforfragan.ta_emot(
        referens=referens,
        skapad=underlag.nu,
        uppgifter=underlag.inskick.uppgifter,
        pris=underlag.pris,
    )
    return forfragan.utan_bekraftelse() if over_taket else forfragan
