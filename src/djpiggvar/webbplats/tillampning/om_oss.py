"""Sidan Om oss (contracts/sajt.md): ett DJCard per DJ i den ordning redigerarna har valt, och
fakta när det finns (FR-051). Sidan är en `AboutPage` med DJ:arna som `Person` (research R12)."""

from collections.abc import Sequence
from dataclasses import replace

from djpiggvar.innehall import DjProfil, Fakta, Sida
from djpiggvar.webbplats.tillampning.dj_sidor import djns_person
from djpiggvar.webbplats.tillampning.sidram import ByggdSida, Sidbyggare, sidans_ram

SID_ID = "om-oss"
SOKVAG = f"/{SID_ID}/"


def rendera(
    byggare: Sidbyggare, sida: Sida, fakta: Fakta | None, djar: Sequence[DjProfil]
) -> ByggdSida:
    """`fakta` är `None` när avsnittet inte ska visas (research R55)."""
    personer = [djns_person(byggare, dj) for dj in djar]
    ram = replace(
        sidans_ram(sida, SOKVAG), sidtyp="AboutPage", sidans_falt={"mainEntity": personer}
    )
    return byggare.rendera("sidor/om-oss.html.j2", ram, sida=sida, fakta=fakta, djar=djar)
