"""Beräkning av prisförslag.

SPÅRLJUS (research R28): den här versionen räknar bara grundpaketet med fasta värden.
Den ersätts av den fullständiga beräkningen mot config/prisregler.toml i US1 (T046).
"""

from djpiggvar.prissattning.doman.modeller import Prisforfragan, Prisforslag, Prisrad

_GRUNDPRIS_EXKL_MOMS = 4000
_MOMSSATS_PROCENT = 25


def berakna_prisforslag(forfragan: Prisforfragan) -> Prisforslag:
    """Ren funktion: samma prisförfrågan ger alltid samma prisförslag."""
    del forfragan  # används först i den fullständiga beräkningen
    inkl_moms = _GRUNDPRIS_EXKL_MOMS * (100 + _MOMSSATS_PROCENT) // 100
    rad = Prisrad(
        typ="grundpaket",
        id="grundpaket",
        text_id="pris.grundpaket",
        antal=1,
        belopp_exkl_moms=_GRUNDPRIS_EXKL_MOMS,
        belopp_inkl_moms=inkl_moms,
    )
    return Prisforslag(
        rader=(rad,),
        summa_exkl_moms=_GRUNDPRIS_EXKL_MOMS,
        moms=inkl_moms - _GRUNDPRIS_EXKL_MOMS,
        summa_inkl_moms=inkl_moms,
        exklusive_resa=False,
        exklusive_silent_disco=False,
        kraver_kompletterande_offert=False,
        zon="okand",
        kommunkod="okänd",
        prisversion="sparljus",
    )
