"""Bygget skriver `/bokningsvillkor.json` med datumet villkoren gäller från (T244, FR-048).

Datumet läses ur innehållet som sajten byggdes med (`sajtkatalog.py`, T411). I ögonblicksbilden
gäller villkoren från 2026-12-23, när stycket om musiklicenser kom till (research R54 punkt 11).
"""

import json
import os
from pathlib import Path

from sajtkatalog import TESTDATANS_INNEHALL, las_innehallet


def test_fr_048_bygget_skriver_bokningsvillkor_json_fran_cms_dokumentet(dist: Path) -> None:
    fil = dist / "bokningsvillkor.json"
    galler_fran = las_innehallet(os.environ, "bokningsvillkor")["galler_fran"]

    assert json.loads(fil.read_text(encoding="utf-8")) == {"galler_fran": galler_fran}


def test_fr_048_ogonblicksbildens_villkor_galler_fran_2026_12_23() -> None:
    """Dagen då ägaren godkände stycket om musiklicenser (research R54 punkt 11)."""
    text = (TESTDATANS_INNEHALL / "bokningsvillkor.json").read_text(encoding="utf-8")

    assert json.loads(text)["galler_fran"] == "2026-12-23"
