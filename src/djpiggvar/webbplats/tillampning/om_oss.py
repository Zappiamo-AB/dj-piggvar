"""Sidan Om oss (contracts/sajt.md): ett DJCard per DJ i den ordning redigerarna har valt, och
fakta när det finns (FR-051). Sidan är en `AboutPage` med DJ:arna som `Person` (research R12).
När sidan visar faktan dateras den också med faktans datum (FR-052, T355)."""

from collections.abc import Sequence
from dataclasses import replace

from djpiggvar.innehall import DjProfil, Fakta, Sida
from djpiggvar.webbplats.tillampning.dj_sidor import djns_person
from djpiggvar.webbplats.tillampning.sidram import (
    ByggdSida,
    Sidbyggare,
    faktans_datum,
    senast_andrad,
    sidans_ram,
)
from djpiggvar.webbplats.tillampning.strukturerad_data import Objekt

SID_ID = "om-oss"
SOKVAG = f"/{SID_ID}/"


def rendera(
    byggare: Sidbyggare, sida: Sida, fakta: Fakta | None, djar: Sequence[DjProfil]
) -> ByggdSida:
    """`fakta` är `None` när avsnittet inte ska visas (research R55). Utan DJ:ar får sidan
    ingen `mainEntity`, på samma sätt som mallen utelämnar avsnittet (T372)."""
    ram = replace(
        sidans_ram(sida, SOKVAG),
        uppdaterad=senast_andrad(sida.uppdaterad, *faktans_datum(fakta)),
        sidtyp="AboutPage",
        sidans_falt=_djarna(byggare, djar),
    )
    return byggare.rendera("sidor/om-oss.html.j2", ram, sida=sida, fakta=fakta, djar=djar)


def _djarna(byggare: Sidbyggare, djar: Sequence[DjProfil]) -> dict[str, list[Objekt]]:
    if not djar:
        return {}
    return {"mainEntity": [djns_person(byggare, dj) for dj in djar]}
