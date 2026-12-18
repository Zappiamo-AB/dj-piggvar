"""Skärmbilderna i granskningsunderlaget tas bara i Chromium (T254, research R39 punkt 4).

E2e-testerna körs i Chromium och Firefox, men underlaget (research R30) ska ha en bild per
scenario som förut. Testet ersätter `granskning` med en egen katalog, så att `bevis` sparar.
"""

from collections.abc import Callable
from pathlib import Path

import pytest
from playwright.sync_api import Page

pytestmark = pytest.mark.e2e


@pytest.fixture
def granskning(tmp_path: Path) -> Path:
    return tmp_path


def test_bevis_sparar_bara_skarmbilden_i_chromium(
    page: Page, bevis: Callable[[Page, str], None], granskning: Path, browser_name: str
) -> None:
    page.set_content("<p>Bevis</p>")
    bevis(page, "prov")
    sparad = (granskning / "bevis" / "prov.png").exists()
    assert sparad == (browser_name == "chromium"), f"bevis i {browser_name}"
