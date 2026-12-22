"""Acceptanstesterna för US3-7 i webbläsaren (T334): Vanliga frågor besvarar varje ämne i
FR-047. Dessutom 404-sidans sidomarginal på smal skärm (SC-012, T093).

Frågorna läses ur ögonblicksbilden, så testet prövar ämnena och inte formuleringarna. Skärmbilden
sparas som bevis i PR:ens granskningsunderlag (research R30).
"""

import json
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

pytestmark = pytest.mark.e2e

Bevis = Callable[[Page, str], None]
ROT = Path(__file__).resolve().parents[2]
FRAGOR = ROT / "tests" / "data" / "innehall" / "fraga.json"
AMNEN_I_FR047 = [
    "ingar",
    "uppsattning",
    "speltid",
    "musik",
    "formote",
    "framforhallning",
    "svarstid",
    "betalning",
    "avbokning",
    "reserv",
    "resor",
    "onskelatar",
    "ljus_och_ljud",
    "publiken",
    "forfragan",
]
SMAL_SKARM = {"width": 390, "height": 844}


@pytest.fixture
def smal_sida(browser: Browser) -> Iterator[Page]:
    kontext = browser.new_context(viewport=SMAL_SKARM)
    yield kontext.new_page()
    kontext.close()


def _forsta_fragan_per_amne() -> dict[str, str]:
    fragor = json.loads(FRAGOR.read_text(encoding="utf-8"))
    return {
        amne: next(f["fraga"]["sv"] for f in fragor if f["amne"] == amne) for amne in AMNEN_I_FR047
    }


def _rubrikens_vanstra_kant(sida: Page, url: str) -> float:
    sida.goto(url)
    ruta = sida.locator("h1").bounding_box()
    assert ruta is not None
    return ruta["x"]


@pytest.mark.scenario("001", "us3_s7")
def test_us3_s7_varje_amne_i_fr047_besvaras(page: Page, bas_url: str, bevis: Bevis) -> None:
    page.goto(f"{bas_url}/vanliga-fragor/")

    for fraga in _forsta_fragan_per_amne().values():
        expect(page.get_by_text(fraga, exact=True)).to_be_visible()
    expect(page.get_by_text("{pris:")).to_have_count(0)
    bevis(page, "us3_s7")


def test_sc012_404_sidan_har_samma_sidomarginal_som_hero_utan_bild(
    smal_sida: Page, bas_url: str
) -> None:
    """T093: 404-sidans rubrik linjerar med rubriken på en eventtypsida under 720 px."""
    eventtypsidan = _rubrikens_vanstra_kant(smal_sida, f"{bas_url}/brollop/")

    assert _rubrikens_vanstra_kant(smal_sida, f"{bas_url}/finns-inte/") == eventtypsidan
