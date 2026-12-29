"""Platshållarna i det redaktionella innehållet, ifyllda med specens värden (T411,
contracts/innehallsmodell.md).

Sajttesterna jämför sidan med innehållet som den byggdes med, och där står platshållarna kvar.
En redigerare får skriva dem i alla textfält på sidorna. Värdena är specens och skrivs inte av ur
koden: grundpaketet 4 000 kr (US1-1), en extra timme 1 000 kr (US1-15), toppar 1 250 kr och
baslåda 625 kr (US1-2), tillvalen utan pris (US1-7, US1-13) och svarstiden (FR-049).
"""

import os
import re
from typing import Any

from sajtkatalog import las_foretaget

PLATSHALLARE = re.compile(r"\{(?:pris|kontakt|foretag):[^}]*\}")
FORETAGET = las_foretaget(os.environ)
"""Företagsuppgifterna i filen som sajten byggdes med (`sajtkatalog.py`, ägarens beslut
2026-12-27)."""
DRIVS_AV = f"{FORETAGET['varumarke']} drivs av {FORETAGET['bolagsnamn']}"
F_SKATT = f"{DRIVS_AV}, som är godkänt för F-skatt."
"""`{foretag:f_skatt}` ifylld med varumärket och bolagsnamnet i företagsuppgifterna
(contracts/innehallsmodell.md, ägarens beslut 2026-12-22)."""
F_SKATTENS_PLATSHALLARE = "{foretag:f_skatt}"
SVARSTIDENS_PLATSHALLARE = "{kontakt:svarstid}"
SVARSTIDEN = "1–3 dagar"
VARDEN = {
    F_SKATTENS_PLATSHALLARE: F_SKATT,
    SVARSTIDENS_PLATSHALLARE: SVARSTIDEN,
    "{pris:grundpaket}": "4 000 kr",
    "{pris:extra_timme}": "1 000 kr",
    "{pris:timmar}": "3",
    "{pris:tillval.toppar}": "1 250 kr",
    "{pris:tillval.baslada}": "625 kr",
    "{pris:tillval.discoljus}": "625 kr",
    "{pris:tillval.stroboskop}": "625 kr",
    "{pris:tillval.mikrofon}": "625 kr",
    "{pris:tillval.mixer}": "625 kr",
    "{pris:tillval.silent_disco}": "pris på förfrågan",
    "{pris:tillval.rokmaskin}": "pris på förfrågan",
}


def ifylld(text: str) -> str:
    """Texten med varje platshållare ersatt av specens värde."""
    return PLATSHALLARE.sub(lambda traff: VARDEN[traff.group(0)], text)


def _svenska_texter(varde: Any) -> list[str]:
    """Varje svensk text i värdet, på alla nivåer. Engelska visas inte än (FR-024)."""
    if isinstance(varde, list):
        return [text for del_ in varde for text in _svenska_texter(del_)]
    if not isinstance(varde, dict):
        return []
    egen = [varde["sv"]] if isinstance(varde.get("sv"), str) else []
    return egen + _svenska_texter(list(varde.values()))


def antal_i_texten(platshallare: str, dokument: Any) -> int:
    """Hur många gånger platshållaren står i dokumentets svenska texter."""
    return sum(text.count(platshallare) for text in _svenska_texter(dokument))
