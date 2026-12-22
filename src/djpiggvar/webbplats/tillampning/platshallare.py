"""Prisplatshållarna i svaren på vanliga frågor (FR-032, research R26, spec revision 13).

Innehållet skriver aldrig belopp eller timmar som fri text, utan platshållare som fylls i från
prisreglerna när sidan byggs:

- `{pris:grundpaket}`: grundpaketets pris inklusive moms
- `{pris:extra_timme}`: priset för en extra timme inklusive moms
- `{pris:timmar}`: timmarna som ingår i grundpaketet
- `{pris:tillval.<id>}`: tillvalets pris inklusive moms, eller texten `pris.pa_forfragan_i_text` när
  tillvalet saknar pris

En okänd platshållare, eller ett tillval som inte finns i prisreglerna, stoppar bygget.
"""

import re

from djpiggvar.gemensamt.adaptrar.mallar import kronor
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.innehall import FelIInnehall
from djpiggvar.prissattning import Prisregler

PLATSHALLARE = re.compile(r"\{pris:([^}]*)\}")
TILLVAL = "tillval."
PA_FORFRAGAN_TEXT_ID = "pris.pa_forfragan_i_text"


def fyll_i_priser(text: str, regler: Prisregler, sprak: Sprakfil) -> str:
    """Texten med varje prisplatshållare ersatt av värdet från prisreglerna."""
    return PLATSHALLARE.sub(lambda traff: _varde(traff.group(1), regler, sprak), text)


def _varde(namn: str, regler: Prisregler, sprak: Sprakfil) -> str:
    if namn.startswith(TILLVAL):
        return _tillvalets_pris(namn.removeprefix(TILLVAL), regler, sprak)
    fasta = {
        "grundpaket": kronor(regler.inkl_moms(regler.grundpaket.pris)),
        "extra_timme": kronor(regler.inkl_moms(regler.timmar.pris_per_extra_timme)),
        "timmar": str(regler.grundpaket.ingaende_timmar),
    }
    if namn not in fasta:
        raise FelIInnehall(f"Okänd prisplatshållare {{pris:{namn}}} i en vanlig fråga.")
    return fasta[namn]


def _tillvalets_pris(tillvals_id: str, regler: Prisregler, sprak: Sprakfil) -> str:
    tillval = regler.tillval_med_id(tillvals_id)
    if tillval is None:
        raise FelIInnehall(
            f"Prisplatshållaren {{pris:{TILLVAL}{tillvals_id}}} pekar på ett tillval "
            "som inte finns i prisreglerna."
        )
    if tillval.pris is None:
        return sprak.text(PA_FORFRAGAN_TEXT_ID)
    return kronor(regler.inkl_moms(tillval.pris))
