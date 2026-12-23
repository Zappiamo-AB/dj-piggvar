"""Sidan Om oss (contracts/sajt.md), med `AboutPage` (research R12). DJ-listan kommer med US4
(T093)."""

from dataclasses import replace

from djpiggvar.innehall import Sida
from djpiggvar.webbplats.tillampning.sidram import ByggdSida, Sidbyggare, sidans_ram

SID_ID = "om-oss"
SOKVAG = f"/{SID_ID}/"


def rendera(byggare: Sidbyggare, sida: Sida) -> ByggdSida:
    ram = replace(sidans_ram(sida, SOKVAG), sidtyp="AboutPage")
    return byggare.rendera("sidor/om-oss.html.j2", ram, sida=sida)
