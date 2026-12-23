"""Sidan Om oss (contracts/sajt.md), med `AboutPage` (research R12) och fakta när det finns
(FR-051). DJ-listan kommer med US4 (T093)."""

from dataclasses import replace

from djpiggvar.innehall import Fakta, Sida
from djpiggvar.webbplats.tillampning.sidram import ByggdSida, Sidbyggare, sidans_ram

SID_ID = "om-oss"
SOKVAG = f"/{SID_ID}/"


def rendera(byggare: Sidbyggare, sida: Sida, fakta: Fakta | None) -> ByggdSida:
    """`fakta` är `None` när avsnittet inte ska visas (research R55)."""
    ram = replace(sidans_ram(sida, SOKVAG), sidtyp="AboutPage")
    return byggare.rendera("sidor/om-oss.html.j2", ram, sida=sida, fakta=fakta)
