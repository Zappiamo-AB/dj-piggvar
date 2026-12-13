"""Prisförslaget med färdiga texter, för sidan, HTML-svaret och JSON-svaret (DRY)."""

from dataclasses import dataclass

from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.prissattning import Prisforslag, Prisrad, Prisregler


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
    exklusive_silent_disco: bool


def radtext(rad: Prisrad, regler: Prisregler, sprak: Sprakfil) -> str:
    """Radens text från språkfilen, med antal och ingående timmar insatta."""
    if rad.text_id.endswith("resa"):
        return f"Resa, {rad.antal} mil"
    return sprak.text(rad.text_id, antal=rad.antal, timmar=regler.grundpaket.ingaende_timmar)


def prisvisning(forslag: Prisforslag, regler: Prisregler, sprak: Sprakfil) -> Prisvisning:
    return Prisvisning(
        rader=tuple(
            Visningsrad(radtext(rad, regler, sprak), rad.belopp_inkl_moms) for rad in forslag.rader
        ),
        moms=forslag.moms,
        summa_inkl_moms=forslag.summa_inkl_moms,
        exklusive_resa=forslag.exklusive_resa,
        exklusive_silent_disco=forslag.exklusive_silent_disco,
    )
