"""Acceptanstesterna för US3-12 i webbläsaren (T142, FR-054): menyknappen på smal skärm.

På en skärm smalare än 720 px ligger huvudmenyn bakom en menyknapp, och knappen till
prisräknaren syns hela tiden. Menyn ska gå att öppna också utan JavaScript, och sidan får inte
gå att rulla i sidled med menyn öppen. På bred skärm syns menyn som tidigare, utan menyknapp.
Skärmbilden sparas som bevis i PR:ens granskningsunderlag (research R30).
"""

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from playwright.sync_api import Browser, Locator, Page, ViewportSize, expect
from test_mobil import UTANFOR_SKARMEN

pytestmark = pytest.mark.e2e

Bevis = Callable[[Page, str], None]
MENYKNAPPEN = "Meny"  # navigation.meny i content/sv/ui.toml
HUVUDMENYN = "Huvudmeny"  # navigation.etikett
PRISRAKNAREN = "Räkna ut pris"  # navigation.knapp
LANKARNA_I_HUVUDMENYN = ["Pris och boka", "Utrustning", "Om oss", "Vanliga frågor", "Kontakt"]
BREDDER = [320, 390]
BRED_SKARM: ViewportSize = {"width": 1280, "height": 800}


@pytest.fixture(params=BREDDER, ids=lambda bredd: f"{bredd}px")
def bredd(request: pytest.FixtureRequest) -> int:
    return int(request.param)


@pytest.fixture(params=[True, False], ids=["med_javascript", "utan_javascript"])
def javascript(request: pytest.FixtureRequest) -> bool:
    return bool(request.param)


@pytest.fixture
def smal_sida(browser: Browser, bredd: int, javascript: bool) -> Iterator[Page]:
    kontext = browser.new_context(
        viewport={"width": bredd, "height": 844}, java_script_enabled=javascript
    )
    yield kontext.new_page()
    kontext.close()


@pytest.fixture
def bred_sida(browser: Browser) -> Iterator[Page]:
    kontext = browser.new_context(viewport=BRED_SKARM)
    yield kontext.new_page()
    kontext.close()


def _sidhuvudet(sida: Page) -> Locator:
    return sida.locator(".dp-header")


def _menyknappen(sida: Page) -> Locator:
    return _sidhuvudet(sida).get_by_text(MENYKNAPPEN, exact=True)


def _knappen_till_prisraknaren(sida: Page) -> Locator:
    return _sidhuvudet(sida).get_by_role("link", name=PRISRAKNAREN, exact=True)


def _lank_i_huvudmenyn(sida: Page, text: str) -> Locator:
    """Länken i `<nav>` med etiketten Huvudmeny, också när den är dold."""
    huvudmenyn = sida.locator(f'nav[aria-label="{HUVUDMENYN}"]')
    return huvudmenyn.get_by_text(text, exact=True)


def _forvanta_lankarna_dolda(sida: Page) -> None:
    for text in LANKARNA_I_HUVUDMENYN:
        expect(_lank_i_huvudmenyn(sida, text)).to_be_hidden()


def _forvanta_lankarna_synliga(sida: Page) -> None:
    for text in LANKARNA_I_HUVUDMENYN:
        expect(_lank_i_huvudmenyn(sida, text)).to_be_visible()


def _sidor_utan_menyknapp(sida: Page, bas_url: str, sidor: list[str]) -> list[str]:
    saknas = []
    for adress in sidor:
        sida.goto(f"{bas_url}{adress}")
        if not _menyknappen(sida).is_visible():
            saknas.append(adress)
    return saknas


def _utanfor_skarmen(sida: Page) -> dict[str, Any]:
    resultat: dict[str, Any] = sida.evaluate(UTANFOR_SKARMEN)
    return resultat


def _logotypen(sida: Page) -> Locator:
    return _sidhuvudet(sida).locator(".dp-logo")


def _overkant(element: Locator) -> float:
    """Elementets överkant i pixlar från sidans början."""
    ruta = element.bounding_box()
    assert ruta is not None, "elementet syns inte"
    return float(ruta["y"])


def _overkanterna_i_sidhuvudet(sida: Page) -> dict[str, float]:
    """Överkanten på det som ska stå still när menyn öppnas: logotypen och de två knapparna."""
    return {
        "logotypen": _overkant(_logotypen(sida)),
        "menyknappen": _overkant(_menyknappen(sida)),
        "prisraknaren": _overkant(_knappen_till_prisraknaren(sida)),
    }


def _logotypens_avstand_till_overkanten(sida: Page) -> float:
    return _overkant(_logotypen(sida)) - _overkant(_sidhuvudet(sida))


def _bevisets_namn(javascript: bool) -> str:
    """Ett bevis per läge, så att underlaget visar menyn både med och utan JavaScript."""
    return "us3_s12" if javascript else "us3_s12_utan_js"


@pytest.mark.scenario("001", "us3_s12")
def test_us3_s12_menyknappen_visar_lankarna_i_huvudmenyn(
    smal_sida: Page, bas_url: str, javascript: bool, bevis: Bevis
) -> None:
    smal_sida.goto(f"{bas_url}/")
    expect(_menyknappen(smal_sida)).to_be_visible()
    expect(_knappen_till_prisraknaren(smal_sida)).to_be_visible()
    _forvanta_lankarna_dolda(smal_sida)

    _menyknappen(smal_sida).click()

    _forvanta_lankarna_synliga(smal_sida)
    expect(_knappen_till_prisraknaren(smal_sida)).to_be_visible()
    bevis(smal_sida, _bevisets_namn(javascript))


@pytest.mark.scenario("001", "us3_s12")
def test_us3_s12_ingen_sidledsrullning_med_menyn_oppen(smal_sida: Page, bas_url: str) -> None:
    """FR-054: med menyn öppen hamnar inget element utanför skärmen."""
    smal_sida.goto(f"{bas_url}/")
    _menyknappen(smal_sida).click()
    _forvanta_lankarna_synliga(smal_sida)

    resultat = _utanfor_skarmen(smal_sida)

    assert not resultat["rullar_i_sidled"], "sidan rullar i sidled med menyn öppen"
    assert resultat["utanfor"] == []


@pytest.mark.scenario("001", "us3_s12")
def test_us3_s12_varje_sida_har_menyknappen(
    browser: Browser, bas_url: str, sidor: list[str]
) -> None:
    """Vilken sida som helst: menyknappen syns på varje byggd sida i 320 px."""
    kontext = browser.new_context(viewport={"width": min(BREDDER), "height": 844})
    saknas = _sidor_utan_menyknapp(kontext.new_page(), bas_url, sidor)
    kontext.close()

    assert saknas == [], "sidor utan menyknapp: " + ", ".join(saknas)


@pytest.mark.scenario("001", "us3_s12")
def test_us3_s12_bred_skarm_visar_menyn_utan_menyknapp(bred_sida: Page, bas_url: str) -> None:
    bred_sida.goto(f"{bas_url}/")

    _forvanta_lankarna_synliga(bred_sida)
    expect(_knappen_till_prisraknaren(bred_sida)).to_be_visible()
    expect(_menyknappen(bred_sida)).to_be_hidden()


@pytest.mark.scenario("001", "us3_s12")
def test_us3_s12_sidhuvudet_star_still_nar_menyn_oppnas(smal_sida: Page, bas_url: str) -> None:
    """Logotypen och knapparna flyttar sig inte när menyn öppnas (agentgranskningen av #177)."""
    smal_sida.goto(f"{bas_url}/")
    med_menyn_stangd = _overkanterna_i_sidhuvudet(smal_sida)

    _menyknappen(smal_sida).click()
    _forvanta_lankarna_synliga(smal_sida)

    assert _overkanterna_i_sidhuvudet(smal_sida) == pytest.approx(med_menyn_stangd, abs=0.5)
    assert _logotypens_avstand_till_overkanten(smal_sida) > 0, (
        "logotypen ligger an mot sidhuvudets överkant med menyn öppen"
    )
