"""Prisförslaget med färdiga texter, för sidan, HTML-svaret och JSON-svaret (DRY)."""

from dataclasses import dataclass

from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.prissattning import Prisforslag, Prisrad, Prisregler, Tillval

MARKNING_TEXT_ID = "pris.exklusive_tillval"


@dataclass(frozen=True)
class Visningsrad:
    text: str
    belopp_inkl_moms: int | None


@dataclass(frozen=True)
class Prisvisning:
    rader: tuple[Visningsrad, ...]
    moms: int
    summa_inkl_moms: int
    exklusive_resa: bool
    exklusive_tillval: tuple[str, ...]
    """Märkningarna för de valda tillvalen utan pris, till exempel "exklusive rökmaskin"."""
    ignorerade_tillval: str | None = None
    """Meddelandet när tillval som inte finns för eventtypen har tagits bort (US1-15)."""


def radtext(rad: Prisrad, regler: Prisregler, sprak: Sprakfil) -> str:
    """Radens text från språkfilen, med antal och ingående timmar insatta."""
    timmar = regler.grundpaket.ingaende_timmar
    return sprak.text(rad.visningstext_id, antal=rad.antal, timmar=timmar)


def prisvisning(
    forslag: Prisforslag, regler: Prisregler, sprak: Sprakfil, eventtyp: str = ""
) -> Prisvisning:
    """Prisförslaget med texter. `eventtyp` ger meddelandet om ignorerade tillval (FR-059)."""
    return Prisvisning(
        rader=tuple(
            Visningsrad(radtext(rad, regler, sprak), rad.belopp_inkl_moms) for rad in forslag.rader
        ),
        moms=forslag.moms,
        summa_inkl_moms=forslag.summa_inkl_moms,
        exklusive_resa=forslag.exklusive_resa,
        exklusive_tillval=exklusive_tillval(forslag, regler, sprak),
        ignorerade_tillval=_ignorerade_tillval(forslag, regler, sprak, eventtyp),
    )


def _ignorerade_tillval(
    forslag: Prisforslag, regler: Prisregler, sprak: Sprakfil, eventtyp: str
) -> str | None:
    """Eventtypens meddelande när servern har tagit bort tillval, annars `None`."""
    text_id = regler.regler_for(eventtyp).text_id_ignorerade_tillval
    if not forslag.ignorerade_tillval or text_id is None:
        return None
    return sprak.text(text_id)


def exklusive_tillval(forslag: Prisforslag, regler: Prisregler, sprak: Sprakfil) -> tuple[str, ...]:
    """Märkningen "exklusive <tillval>" för varje valt tillval utan pris (US1-7, US1-13)."""
    return tuple(
        markning(tillval, sprak)
        for tillval in regler.tillval
        if tillval.id in forslag.exklusive_tillval
    )


def markning(tillval: Tillval, sprak: Sprakfil) -> str:
    """Märkningen "exklusive <tillval>" för ett tillval utan pris."""
    return sprak.text(MARKNING_TEXT_ID, tillval=sprak.text(tillval.markningsnamn_text_id))
