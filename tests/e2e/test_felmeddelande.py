"""Felmeddelandets punkt står i höjd med första raden (T182, issue #42).

Ett felmeddelande som bryts på två rader hade punkten mitt emellan raderna. Testet läser var
punkten ritas ur en skärmbild av meddelandet och jämför med mitten av första textraden.
"""

import io
from datetime import date, timedelta

import pytest
from PIL import Image
from playwright.sync_api import Locator, Page, expect

pytestmark = pytest.mark.e2e

PUNKTENS_BREDD = 8
TILLATEN_AVVIKELSE = 2
FORSTA_RADEN = """element => {
    const omrade = document.createRange();
    omrade.selectNodeContents(element);
    const rader = omrade.getClientRects();
    const ruta = element.getBoundingClientRect();
    return {
        antal: rader.length,
        mitt: (rader[0].top + rader[0].bottom) / 2 - ruta.top,
    };
}"""


def _visa_datumfel(sida: Page) -> Locator:
    igar = (date.today() - timedelta(days=1)).isoformat()
    sida.get_by_label("Typ av event").select_option("privatfest")
    sida.get_by_label("Datum").fill(igar)
    sida.get_by_label("Postnummer").fill("582 22")
    fel = sida.locator("#fel-datum")
    expect(fel).to_be_visible()
    return fel


def _punktens_mitt(fel: Locator) -> float:
    """Mitten av de bildrader där punkten syns, i pixlar från meddelandets överkant."""
    bild = Image.open(io.BytesIO(fel.screenshot())).convert("RGB")
    bakgrund = bild.getpixel((0, bild.height - 1))
    rader = [y for y in range(bild.height) if _har_farg(bild, y, bakgrund)]
    return (rader[0] + rader[-1] + 1) / 2


def _har_farg(bild: Image.Image, y: int, bakgrund: object) -> bool:
    return any(bild.getpixel((x, y)) != bakgrund for x in range(PUNKTENS_BREDD))


def test_t182_punkten_i_hojd_med_forsta_raden(page: Page, bas_url: str) -> None:
    page.goto(f"{bas_url}/pris-och-boka/")
    fel = _visa_datumfel(page)
    forsta_raden = fel.evaluate(FORSTA_RADEN)
    assert forsta_raden["antal"] > 1, "meddelandet ska brytas på flera rader i testet"
    assert abs(_punktens_mitt(fel) - forsta_raden["mitt"]) <= TILLATEN_AVVIKELSE
