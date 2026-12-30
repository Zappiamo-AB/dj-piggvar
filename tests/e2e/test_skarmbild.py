"""Skärmbilden i granskningsunderlaget tas när alla bilder har laddats (T415, research R30).

Ett foto med `loading="lazy"` laddas annars först när det syns, så *Om oss* såg ändrad ut i
underlaget för en PR som inte ändrade sajten (issue #234). Testerna körs i vanliga `make e2e`,
utan GRANSKNING_KATALOG, med samma funktion som `test_skarmbilder` använder. Sidan i testet har
en enfärgad bild långt nedanför fönstret, så att webbläsaren inte laddar den av sig själv.
"""

from collections.abc import Callable
from pathlib import Path

import pytest
from PIL import Image
from playwright.sync_api import Page, Route
from skarmbild import ta_skarmbild

pytestmark = pytest.mark.e2e

BILDENS_ADRESS = "**/langt-ner.svg"
AVSTAND = 10_000
SIDA = f"""
<style>body {{ margin: 0 }} div {{ height: {AVSTAND}px }} img {{ display: block }}</style>
<div></div>
<img src="/langt-ner.svg" width="100" height="100" alt="" loading="lazy" decoding="async">
"""
ROD = (255, 0, 0)
ROD_BILD = """
<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100">
  <rect width="100" height="100" fill="#ff0000"/>
</svg>
"""


def _svara_med_bilden(anrop: Route) -> None:
    anrop.fulfill(body=ROD_BILD.strip(), content_type="image/svg+xml")


def _avbryt(anrop: Route) -> None:
    anrop.abort()


def _svara_aldrig(anrop: Route) -> None:
    """Lämnar anropet obesvarat, som en server som har hängt sig."""


def _oppna_sidan(page: Page, bas_url: str) -> None:
    """Sidan med den lata bilden, med serverns adress som bas för bildens adress."""
    page.goto(bas_url)
    page.set_content(SIDA)


def _fargen_i_bilden(fil: Path) -> tuple[int, ...]:
    """Färgen mitt i den lata bilden på skärmbilden."""
    with Image.open(fil) as skarmbild:
        farg = skarmbild.convert("RGB").getpixel((50, AVSTAND + 50))
    assert isinstance(farg, tuple)
    return farg


def test_skarmbilden_visar_en_lat_bild_langt_nedanfor_fonstret(
    page: Page, bas_url: str, tmp_path: Path
) -> None:
    page.route(BILDENS_ADRESS, _svara_med_bilden)
    _oppna_sidan(page, bas_url)

    ta_skarmbild(page, tmp_path / "sida.png")

    assert _fargen_i_bilden(tmp_path / "sida.png") == ROD


@pytest.mark.parametrize("svaret", [_avbryt, _svara_aldrig], ids=["avbryts", "svarar-aldrig"])
def test_en_bild_som_inte_gar_att_ladda_ger_ett_fel_som_namnger_den(
    page: Page, bas_url: str, tmp_path: Path, svaret: Callable[[Route], None]
) -> None:
    page.route(BILDENS_ADRESS, svaret)
    _oppna_sidan(page, bas_url)

    with pytest.raises(AssertionError, match=r"langt-ner\.svg"):
        ta_skarmbild(page, tmp_path / "sida.png", tidsgrans_ms=1_000)
