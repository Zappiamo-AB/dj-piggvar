"""Sidan Vanliga frågor (US3-7, FR-047, contracts/sajt.md). Frågorna kommer med
platshållarna redan ifyllda (FR-032, `platshallare.py`), och sidan har `FAQPage` (research R12).
Svaren har priser från prisreglerna, så sidan dateras också med prisreglernas datum (R26)."""

from collections.abc import Sequence
from dataclasses import replace
from datetime import date

from djpiggvar.innehall import Fraga, Sida
from djpiggvar.webbplats.tillampning.sidram import (
    ByggdSida,
    Sidbyggare,
    senast_andrad,
    sidans_ram,
)
from djpiggvar.webbplats.tillampning.strukturerad_data import FragaOchSvar, fragor_och_svar

SID_ID = "vanliga-fragor"
SOKVAG = f"/{SID_ID}/"


def rendera(
    byggare: Sidbyggare, sida: Sida, fragor: Sequence[Fraga], prisreglernas_datum: date
) -> ByggdSida:
    besvarade = [FragaOchSvar(fraga.fraga.sv, fraga.svar.sv) for fraga in fragor]
    ram = replace(
        sidans_ram(sida, SOKVAG),
        uppdaterad=senast_andrad(sida.uppdaterad, prisreglernas_datum),
        sidtyp="FAQPage",
        sidans_falt=fragor_och_svar(besvarade),
    )
    return byggare.rendera("sidor/vanliga-fragor.html.j2", ram, sida=sida, fragor=besvarade)
