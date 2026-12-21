"""Beräkningen av prisförslag enligt beräkningsreglerna 0–5 i data-model §4.

En ren funktion: samma regler, kommunkoppling och prisförfrågan ger alltid samma prisförslag.
En eventtyp med egna regler får sitt grundpaket och sina zoner, och en eventtyp utan tillval
räknas utan tillval även när förfrågan har tillval (FR-059). Förfrågan ska vara anpassad med
`anpassad_forfragan` och sedan kontrollerad med `kontroll.kontrollera_forfragan`. Tillval som
inte finns i prisreglerna räknas inte med, och ett okänt postnummer ger `OkantPostnummer`.
"""

from dataclasses import replace

from djpiggvar.prissattning.doman.kommuner import Kommunkoppling
from djpiggvar.prissattning.doman.modeller import Prisforfragan, Prisforslag, Prisrad, Radtyp
from djpiggvar.prissattning.doman.regler import (
    EXTRA_TIMMAR_TEXT_ID,
    Grundpaket,
    Prisregler,
    Tillval,
    Zon,
)


def anpassad_forfragan(regler: Prisregler, forfragan: Prisforfragan) -> Prisforfragan:
    """Förfrågan utan tillval när eventtypen bokas utan tillval, som klubb (FR-059)."""
    if regler.for_eventtyp(forfragan.eventtyp).med_tillval:
        return forfragan
    return replace(forfragan, tillval=frozenset())


def berakna_prisforslag(
    regler: Prisregler, kommuner: Kommunkoppling, forfragan: Prisforfragan
) -> Prisforslag:
    forfragan = anpassad_forfragan(regler, forfragan)
    egna = regler.for_eventtyp(forfragan.eventtyp)
    kommunkod = kommuner.kommunkod_for(forfragan.postnummer)
    zon = egna.zon_for(kommunkod)
    valda = [t for t in regler.tillval if t.id in forfragan.tillval]
    resa = _resa(regler, zon, valda)
    rader = (
        _grundpaket(regler, egna.grundpaket),
        *_extra_timmar(regler, egna.grundpaket, forfragan.timmar),
        *(_tillvalsrad(regler, t) for t in valda),
        *([resa] if zon.visa_rad else []),
    )
    exklusive_tillval = tuple(t.id for t in valda if t.pris is None)
    summa_exkl_moms, summa_inkl_moms = _summor(rader)
    return Prisforslag(
        rader=rader,
        summa_exkl_moms=summa_exkl_moms,
        moms=summa_inkl_moms - summa_exkl_moms,
        summa_inkl_moms=summa_inkl_moms,
        exklusive_resa=resa.belopp_exkl_moms is None,
        exklusive_tillval=exklusive_tillval,
        kraver_kompletterande_offert=resa.belopp_exkl_moms is None or len(exklusive_tillval) > 0,
        zon=zon.id,
        kommunkod=kommunkod,
        prisversion=regler.prisversion,
    )


def _summor(rader: tuple[Prisrad, ...]) -> tuple[int, int]:
    """Regel 5: summan exklusive och inklusive moms. Rader utan belopp räknas inte med."""
    summa_exkl_moms = sum(rad.belopp_exkl_moms or 0 for rad in rader)
    summa_inkl_moms = sum(rad.belopp_inkl_moms or 0 for rad in rader)
    return summa_exkl_moms, summa_inkl_moms


def _rad(regler: Prisregler, typ: Radtyp, id_: str, text_id: str, belopp: int | None) -> Prisrad:
    inkl_moms = None if belopp is None else regler.inkl_moms(belopp)
    return Prisrad(
        typ=typ,
        id=id_,
        text_id=text_id,
        antal=1,
        belopp_exkl_moms=belopp,
        belopp_inkl_moms=inkl_moms,
    )


def _grundpaket(regler: Prisregler, grundpaket: Grundpaket) -> Prisrad:
    """Regel 1: grundpaketet finns alltid. Eventtypens eget grundpaket har ett eget id."""
    return _rad(regler, "grundpaket", grundpaket.id, grundpaket.text_id, grundpaket.pris)


def _extra_timmar(regler: Prisregler, grundpaket: Grundpaket, timmar: int) -> list[Prisrad]:
    """Regel 2: en rad för timmarna utöver de som ingår i grundpaketet."""
    antal = timmar - grundpaket.ingaende_timmar
    if antal <= 0:
        return []
    belopp = antal * regler.timmar.pris_per_extra_timme
    rad = _rad(regler, "extra_timmar", "extra_timmar", EXTRA_TIMMAR_TEXT_ID, belopp)
    return [replace(rad, antal=antal)]


def _tillvalsrad(regler: Prisregler, tillval: Tillval) -> Prisrad:
    """Regel 3: en rad per valt tillval. Utan pris blir beloppet tomt."""
    return _rad(regler, "tillval", tillval.id, tillval.text_id, tillval.pris)


def _resa(regler: Prisregler, zon: Zon, valda: list[Tillval]) -> Prisrad:
    """Regel 4: zonens pris, eller priset med utrustning om ett valt tillval utlöser frakt."""
    med_utrustning = zon.pris_med_utrustning is not None and any(t.utloser_frakt for t in valda)
    if med_utrustning:
        text_id = zon.rad_text_id_med_utrustning or zon.rad_text_id
        return _rad(regler, "resa", zon.id, text_id, zon.pris_med_utrustning)
    return _rad(regler, "resa", zon.id, zon.rad_text_id, zon.pris)
