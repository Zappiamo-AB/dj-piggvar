"""Sakuppgifter som ägaren har rättat i texterna i ögonblicksbilden (research R54 punkt 10)."""

import re
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[1] / "data" / "innehall"
FODELSEDAGAR_SOM_BEGRANSAS = re.compile(r"40- och 50-årsfest", re.IGNORECASE)
"""DJ Piggvar spelar på alla födelsedagsfester, inte bara 40- och 50-årsfester. Det gäller
också Om oss (research R54 punkt 10)."""


def _ogonblicksbildens_filer() -> list[Path]:
    """Filerna i ögonblicksbilden (tests/data/innehall/*.json). Testet läser bara dem, inte
    content/sv/ui.toml eller mallarna."""
    return sorted(DATA.glob("*.json"))


@pytest.mark.parametrize("fil", _ogonblicksbildens_filer(), ids=lambda fil: fil.name)
def test_ingen_text_begransar_fodelsedagsfester_till_40_och_50_ar(fil: Path) -> None:
    text = fil.read_text(encoding="utf-8")

    assert FODELSEDAGAR_SOM_BEGRANSAS.findall(text) == []
