"""Prisförslaget med färdiga texter, för sidan, HTML-svaret och JSON-svaret (DRY)."""

from dataclasses import dataclass

from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.prissattning import Prisforslag, Prisrad, Prisregler, Tillval, radtext_for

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


def radtext(rad: Prisrad, regler: Prisregler, sprak: Sprakfil) -> str:
    """Radens text från språkfilen, med antal och ingående timmar insatta."""
    text = radtext_for(regler, rad)
    return sprak.text(text.text_id, antal=text.antal, timmar=text.timmar)


def prisvisning(forslag: Prisforslag, regler: Prisregler, sprak: Sprakfil) -> Prisvisning:
    return Prisvisning(
        rader=tuple(
            Visningsrad(radtext(rad, regler, sprak), rad.belopp_inkl_moms) for rad in forslag.rader
        ),
        moms=forslag.moms,
        summa_inkl_moms=forslag.summa_inkl_moms,
        exklusive_resa=forslag.exklusive_resa,
        exklusive_tillval=exklusive_tillval(forslag, regler, sprak),
    )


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
