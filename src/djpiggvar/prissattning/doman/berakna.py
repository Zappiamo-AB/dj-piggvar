"""Beräkningen av prisförslag enligt beräkningsreglerna 1–5 i data-model §4.

En ren funktion: samma regler, kommunkoppling och prisförfrågan ger alltid samma prisförslag.
Förfrågan ska vara kontrollerad med `kontroll.kontrollera_forfragan` först. Tillval som inte
finns i prisreglerna räknas inte med, och ett okänt postnummer ger `OkantPostnummer`. Tillval
som finns men inte för eventtypen tas bort och står i `ignorerade_tillval` (FR-060).
"""

from dataclasses import replace

from djpiggvar.prissattning.doman.kommuner import Kommunkoppling
from djpiggvar.prissattning.doman.modeller import Prisforfragan, Prisforslag, Prisrad, Radtyp
from djpiggvar.prissattning.doman.regler import (
    EXTRA_TIMMAR_TEXT_ID,
    Prisregler,
    Tillval,
    Zon,
)


def berakna_prisforslag(
    regler: Prisregler, kommuner: Kommunkoppling, forfragan: Prisforfragan
) -> Prisforslag:
    kommunkod = kommuner.kommunkod_for(forfragan.postnummer)
    zon = regler.zon_for(kommunkod)
    valda = [t for t in regler.tillval_for(forfragan.eventtyp) if t.id in forfragan.tillval]
    resa = _resa(regler, zon, valda)
    rader = (
        _grundpaket(regler, forfragan.eventtyp),
        *_extra_timmar(regler, forfragan.timmar),
        *(_tillvalsrad(regler, t) for t in valda),
        *([resa] if zon.visa_rad else []),
    )
    summa_exkl_moms = sum(rad.belopp_exkl_moms or 0 for rad in rader)
    summa_inkl_moms = sum(rad.belopp_inkl_moms or 0 for rad in rader)
    exklusive_resa = resa.belopp_exkl_moms is None
    exklusive_tillval = tuple(t.id for t in valda if t.pris is None)
    return Prisforslag(
        rader=rader,
        summa_exkl_moms=summa_exkl_moms,
        moms=summa_inkl_moms - summa_exkl_moms,
        summa_inkl_moms=summa_inkl_moms,
        exklusive_resa=exklusive_resa,
        exklusive_tillval=exklusive_tillval,
        ignorerade_tillval=_ignorerade_tillval(regler, forfragan, valda),
        kraver_kompletterande_offert=exklusive_resa or len(exklusive_tillval) > 0,
        zon=zon.id,
        kommunkod=kommunkod,
        prisversion=regler.prisversion,
    )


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


def _ignorerade_tillval(
    regler: Prisregler, forfragan: Prisforfragan, valda: list[Tillval]
) -> tuple[str, ...]:
    """Tillvalen i förfrågan som finns i prisreglerna men inte för eventtypen (FR-060)."""
    return tuple(t.id for t in regler.tillval if t.id in forfragan.tillval and t not in valda)


def _grundpaket(regler: Prisregler, eventtyp: str) -> Prisrad:
    """Regel 1: grundpaketet finns alltid, med eventtypens radtext om den har en."""
    text_id = regler.grundpaket_text_id(eventtyp)
    return _rad(regler, "grundpaket", "grundpaket", text_id, regler.grundpaket.pris)


def _extra_timmar(regler: Prisregler, timmar: int) -> list[Prisrad]:
    """Regel 2: en rad för timmarna utöver de som ingår i grundpaketet."""
    antal = timmar - regler.grundpaket.ingaende_timmar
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
