"""Acceptanstestet för US4-8 i webbläsaren (T156, FR-031): sajten fungerar utan CMS:et.

Playwright blockerar alla anrop till `*.sanity.io`, som om redigeringsverktyget inte gick att
nå. Varje byggd sida visas ändå, också DJ-sidan, kalkylatorn räknar ut priset och
bokningsförfrågan skickas. Skärmbilden sparas som bevis i PR:ens granskningsunderlag
(research R30).
"""

import re
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import date, timedelta

import pytest
from playwright.sync_api import Browser, Page, Route, expect

pytestmark = pytest.mark.e2e

Bevis = Callable[[Page, str], None]
SANITY = re.compile(r"^https?://([a-z0-9-]+\.)*sanity\.io(/.*)?$")
"""Sanitys API, CDN och Studio (`*.sanity.io`)."""
SIDAN_FINNS_INTE = "/finns-inte/"
"""Adressen som fixturen `sidor` använder för 404-sidan."""
DJ_SIDAN = "/dj/stig-hangvar/"
DJ_NAMN = "Stig Hangvar"
"""DJ:n i ögonblicksbilden (tests/data/innehall/dj.json)."""
DATUM = (date.today() + timedelta(days=60)).isoformat()
GRUNDPAKETET = "4 000 kr"  # US1-1
KVITTO = "Det här är en förfrågan och inte en bekräftad bokning"  # tack.besked i ui.toml


@dataclass
class UtanCms:
    """En sida där alla anrop till Sanity blockeras, och adresserna som blockerades."""

    sida: Page
    blockerade: list[str] = field(default_factory=list)

    def blockera(self, anrop: Route) -> None:
        self.blockerade.append(anrop.request.url)
        anrop.abort()


@pytest.fixture
def utan_cms(browser: Browser) -> Iterator[UtanCms]:
    """Ett eget "besökar-IP", så att begränsningarna för förfrågningar inte delas med andra
    tester (som i test_us2_forfragan.py)."""
    kontext = browser.new_context()
    kontext.set_extra_http_headers({"cloudfront-viewer-address": "203.0.113.251:4711"})
    utan = UtanCms(kontext.new_page())
    kontext.route(SANITY, utan.blockera)
    yield utan
    kontext.close()


def _sidan_visas(sida: Page, adress: str) -> None:
    svar = sida.goto(adress)
    assert svar is not None, f"{adress} svarade inte"
    assert svar.ok, f"{adress} svarade {svar.status}"
    expect(sida.locator("h1")).to_be_visible()


def _alla_sidor_visas(sida: Page, bas_url: str, sidor: list[str]) -> None:
    for adress in sidor:
        if adress != SIDAN_FINNS_INTE:
            _sidan_visas(sida, f"{bas_url}{adress}")


def _dj_sidan_visas(sida: Page, bas_url: str) -> None:
    _sidan_visas(sida, f"{bas_url}{DJ_SIDAN}")
    expect(sida.locator("h1")).to_have_text(DJ_NAMN)


def _kalkylatorn_raknar_ut_priset(sida: Page, bas_url: str) -> None:
    sida.goto(f"{bas_url}/pris-och-boka/")
    sida.get_by_label("Typ av event").select_option("privatfest")
    sida.get_by_label("Datum").fill(DATUM)
    sida.get_by_label("Postnummer").fill("582 22")
    sida.get_by_label("Eventets adress").fill("Storgatan 1, Linköping")
    expect(sida.locator("[data-resultat] .dp-calc__amount")).to_have_text(GRUNDPAKETET)


def _forfragan_skickas(sida: Page) -> None:
    sida.get_by_role("button", name="Fortsätt").click()
    sida.get_by_label("Namn", exact=True).fill("Testa Testsson")
    sida.get_by_label("E-post", exact=True).fill(f"besokare-{uuid.uuid4().hex[:10]}@exempel.se")
    sida.get_by_label("Telefon").fill("070-123 45 67")
    sida.get_by_role("button", name="Fortsätt").click()
    sida.get_by_role("checkbox", name=re.compile("^Jag godkänner")).check()
    sida.get_by_role("button", name="Skicka bokningsförfrågan").click()
    expect(sida.locator("[data-kvitto]")).to_contain_text(KVITTO)


@pytest.mark.scenario("001", "us4_s8")
def test_us4_s8_sajten_fungerar_utan_cms(
    utan_cms: UtanCms, bas_url: str, sidor: list[str], bevis: Bevis
) -> None:
    sida = utan_cms.sida
    _alla_sidor_visas(sida, bas_url, sidor)
    _dj_sidan_visas(sida, bas_url)
    _kalkylatorn_raknar_ut_priset(sida, bas_url)
    _forfragan_skickas(sida)
    bevis(sida, "us4_s8")


@pytest.mark.scenario("001", "us4_s8")
def test_us4_s8_sidorna_anropar_inte_cms(utan_cms: UtanCms, bas_url: str, sidor: list[str]) -> None:
    """Sajten är statisk: ingen sida hämtar något från Sanity när den visas (FR-031)."""
    _alla_sidor_visas(utan_cms.sida, bas_url, sidor)
    _dj_sidan_visas(utan_cms.sida, bas_url)

    assert utan_cms.blockerade == []
