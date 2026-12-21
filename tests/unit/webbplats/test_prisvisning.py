"""Raden för extra timmar i prisförslaget på webbplatsen (T330).

Prisvisningen ger texterna till sidan, HTML-svaret och JSON-svaret, som skriptet visar som de
är. En timme utöver grundpaketet heter "1 extra timme", två heter "2 extra timmar" (US1-2).
"""

from datetime import date, time
from pathlib import Path

import pytest

from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.prissattning import (
    Kommunkoppling,
    Prisforfragan,
    berakna_prisforslag,
    las_prisregler,
)
from djpiggvar.webbplats.tillampning.prisvisning import prisvisning

PROJEKTROT = Path(__file__).resolve().parents[3]
KOMMUNER = Kommunkoppling({"58222": "0580"})


def _radtexter(timmar: int) -> list[str]:
    """Radernas texter för en privatfest i Linköping utan tillval."""
    regler = las_prisregler(PROJEKTROT / "config" / "prisregler.toml")
    sprak = Sprakfil.las(PROJEKTROT / "content" / "sv" / "ui.toml")
    forfragan = Prisforfragan(
        eventtyp="privatfest",
        datum=date(2027, 6, 12),
        starttid=time(20, 0),
        timmar=timmar,
        postnummer="58222",
        tillval=frozenset(),
    )
    forslag = berakna_prisforslag(regler, KOMMUNER, forfragan)
    return [rad.text for rad in prisvisning(forslag, regler, sprak).rader]


@pytest.mark.parametrize(("timmar", "rad"), [(4, "1 extra timme"), (5, "2 extra timmar")])
def test_raden_for_extra_timmar_har_singular_och_plural(timmar: int, rad: str) -> None:
    assert _radtexter(timmar)[1] == rad
