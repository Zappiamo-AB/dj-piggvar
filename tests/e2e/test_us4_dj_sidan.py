"""DJ-sidan i webbläsaren (T112, US4-4, contracts/sajt.md *Om oss och DJ-sidor*).

Ägarens beslut 2026-12-26: DJ Stigs sida visar fotot (`static/bilder/arkiv/img-1477.jpg`), och
punkterna i presentationen är inte vitare än styckena runt dem. Skärmbilden sparas som bevis i
PR:ens granskningsunderlag (research R30).
"""

from collections.abc import Callable

import pytest
from playwright.sync_api import Locator, Page, expect

pytestmark = pytest.mark.e2e

Bevis = Callable[[Page, str], None]
DJ_SIDAN = "/dj/stig/"
"""DJ:n i ögonblicksbilden (tests/data/innehall/dj.json)."""


def _presentationen(page: Page) -> Locator:
    """Den första `sajt-sektion` i `<main>`, där presentationens rika text står."""
    return page.locator("main section.sajt-sektion").first


def _farg(element: Locator) -> str:
    """Elementets färg som webbläsaren har räknat ut från stilmallen."""
    return str(element.evaluate("element => getComputedStyle(element).color"))


def _bildens_bredd(bild: Locator) -> int:
    """Bildens bredd i pixlar när den har laddats klart, 0 om den inte gick att ladda."""
    bild.evaluate("bild => bild.decode().catch(() => undefined)")
    return int(bild.evaluate("bild => bild.naturalWidth"))


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_presentationens_punkter_har_samma_farg_som_styckena(
    page: Page, bas_url: str, bevis: Bevis
) -> None:
    page.goto(f"{bas_url}{DJ_SIDAN}")
    presentationen = _presentationen(page)
    punkt = presentationen.locator("li").first
    stycke = presentationen.locator("p").first
    expect(punkt).to_be_visible()

    assert _farg(punkt) == _farg(stycke)
    bevis(page, "us4_s4")


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_dj_sidans_foto_laddas(page: Page, bas_url: str) -> None:
    page.goto(f"{bas_url}{DJ_SIDAN}")
    foto = page.locator(".dp-profile__media img")
    foto.scroll_into_view_if_needed()
    expect(foto).to_be_visible()

    assert _bildens_bredd(foto) > 0
