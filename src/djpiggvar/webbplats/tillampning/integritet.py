"""Sidan Integritet (FR-043, contracts/sajt.md). Den redaktionella texten kommer från CMS:et,
och mallen lägger till den personuppgiftsansvarige och personuppgiftsbiträdena från
företagsuppgifterna, lagringstiderna och rättigheterna med länk till IMY."""

from djpiggvar.innehall import Sida
from djpiggvar.webbplats.tillampning.sidram import ByggdSida, Sidbyggare, sidans_ram

SID_ID = "integritet"
SOKVAG = f"/{SID_ID}/"


def rendera(byggare: Sidbyggare, sida: Sida) -> ByggdSida:
    return byggare.rendera("sidor/integritet.html.j2", sidans_ram(sida, SOKVAG), sida=sida)
