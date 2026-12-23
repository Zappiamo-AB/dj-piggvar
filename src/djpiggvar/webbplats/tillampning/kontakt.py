"""Sidan Kontakt (FR-042, contracts/sajt.md), med `ContactPage` (research R12). Avsnittet
Företagsuppgifter kommer från företagsuppgifterna, som mallen har i `foretag`."""

from dataclasses import replace

from djpiggvar.innehall import Sida
from djpiggvar.webbplats.tillampning.sidram import ByggdSida, Sidbyggare, sidans_ram

SID_ID = "kontakt"
SOKVAG = f"/{SID_ID}/"


def rendera(byggare: Sidbyggare, sida: Sida) -> ByggdSida:
    ram = replace(sidans_ram(sida, SOKVAG), sidtyp="ContactPage")
    return byggare.rendera("sidor/kontakt.html.j2", ram, sida=sida)
