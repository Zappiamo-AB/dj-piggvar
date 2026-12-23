"""Bygger sajten med skript och startar den lokala servern för Playwright.

Visuellt granskningsunderlag (research R30):
- GRANSKNING_KATALOG: när den är satt sparar `bevis` en skärmbild per acceptansscenario, och
  test_granskning.py tar helsidesbilder och video dit.
- GRANSKNING_DIST: en redan byggd katalog att visa i stället för att bygga (för "före" i en PR).

DJPIGGVAR_E2E_PORT: en fast port för den lokala servern, som i en autonom session (T207).
Utan den tar servern en ledig port.

TypeScript-täckningen i Chromium mäts av `typescript_tackning.py`, som registreras här
(research R43 punkt 3). Sajten byggs därför med source maps, som bara testbygget har.
"""

import os
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Page

from djpiggvar.gemensamt.adaptrar.minne_begransning import MinnesBegransning
from djpiggvar.ingangar import lambda_api
from djpiggvar.ingangar.bygg import Skripten, kor_bygget
from djpiggvar.ingangar.dev_server import starta_i_bakgrunden

sys.path.insert(0, str(Path(__file__).parent))

import typescript_tackning
from serverport import serverns_port

ROT = Path(__file__).resolve().parents[2]


def pytest_configure(config: pytest.Config) -> None:
    """Mäter TypeScript-täckningen när e2e-testerna körs, utan `-p` (research R43 punkt 3)."""
    config.pluginmanager.register(typescript_tackning, "typescript_tackning")


@pytest.fixture(scope="session")
def dist(tmp_path_factory: pytest.TempPathFactory) -> Path:
    fardig = os.environ.get("GRANSKNING_DIST")
    if fardig:
        return Path(fardig).resolve()
    katalog = tmp_path_factory.mktemp("dist")
    kor_bygget(
        utkatalog=katalog,
        innehall_katalog=ROT / "tests" / "data" / "innehall",
        foretag_fil=ROT / "tests" / "data" / "foretag.toml",
        skripten=Skripten(source_maps=True),
    )
    return katalog


@pytest.fixture(scope="session")
def sidor(dist: Path) -> list[str]:
    """Adressen till varje byggd sida. 404-sidan nås via en adress som inte finns."""
    adresser = []
    for fil in sorted(dist.rglob("*.html")):
        relativ = fil.relative_to(dist).as_posix()
        if relativ == "404.html":
            adresser.append("/finns-inte/")
        else:
            adresser.append("/" + relativ.removesuffix("index.html"))
    return adresser


@pytest.fixture(scope="session")
def bas_url(dist: Path) -> Iterator[str]:
    server = starta_i_bakgrunden(dist, port=serverns_port(os.environ))
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


@pytest.fixture(autouse=True)
def raknare(monkeypatch: pytest.MonkeyPatch) -> MinnesBegransning:
    """Egna räknare för begränsningarna i varje test (FR-018, FR-059).

    Den lokala servern kör API-hanteraren i en tråd i samma process som testerna, så bytet når
    servern. Utan det delar alla tester räknarna under hela körningen, och ett test som sparar
    en förfrågan kan få ett senare test att hamna över taket för bekräftelser.
    """
    egna = MinnesBegransning()
    monkeypatch.setattr(lambda_api, "_begransning", lambda: egna)
    return egna


@pytest.fixture(scope="session")
def granskning() -> Path | None:
    katalog = os.environ.get("GRANSKNING_KATALOG")
    return Path(katalog).resolve() if katalog else None


@pytest.fixture
def bevis(granskning: Path | None, browser_name: str) -> Callable[[Page, str], None]:
    """Sparar en skärmbild av slutläget som bevis för ett acceptansscenario, till exempel
    `bevis(page, "us1_s3")`. Gör inget när GRANSKNING_KATALOG inte är satt, och inget i
    andra webbläsare än Chromium, så att underlaget har en bild per scenario (research R39
    punkt 4)."""

    def spara(page: Page, scenario: str) -> None:
        if granskning is None or browser_name != "chromium":
            return
        fil = granskning / "bevis" / f"{scenario}.png"
        fil.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=fil, full_page=True)

    return spara
