"""Sektionens bild i webbläsaren (T384, US4-3).

Bilden finns bara i testets egna data (ägarens beslut 2026-12-29): testet bygger Om oss från en
kopia av ögonblicksbilden där den första sektionen har en bild, och webbläsaren får den sidan i
stället för serverns. Allt annat, som stilmallen och bildfilerna, kommer från den lokala servern.
Skärmbilden sparas som bevis i PR:ens granskningsunderlag (research R30).
"""

import json
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from playwright.sync_api import FloatRect, Locator, Page, expect

from djpiggvar.ingangar.bygg import Skripten, kor_bygget

pytestmark = pytest.mark.e2e

Bevis = Callable[[Page, str], None]
ROT = Path(__file__).resolve().parents[2]
INNEHALL = ROT / "tests" / "data" / "innehall"
SIDAN = "om-oss"
ALT = "Dansgolvet på en sommarfest, med ljusslingor i taket"
BILDEN = {"fil": "start-hero", "alt": {"sv": ALT}}


def _lagg_in_bilden(katalog: Path) -> None:
    """Ger den första sektionen på Om oss i `katalog` bilden."""
    fil = katalog / "sida.json"
    sidor = json.loads(fil.read_text(encoding="utf-8"))
    sidan = next(sida for sida in sidor if sida["id"] == SIDAN)
    sidan["sektioner"][0]["bild"] = BILDEN
    fil.write_text(json.dumps(sidor, ensure_ascii=False), encoding="utf-8")


@pytest.fixture(scope="module")
def sidan_med_bild(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """HTML-filen för Om oss med en bild i den första sektionen."""
    katalog = tmp_path_factory.mktemp("innehall")
    shutil.copytree(INNEHALL, katalog, dirs_exist_ok=True)
    _lagg_in_bilden(katalog)
    utkatalog = tmp_path_factory.mktemp("dist")
    kor_bygget(
        utkatalog=utkatalog,
        innehall_katalog=katalog,
        foretag_fil=ROT / "tests" / "data" / "foretag.toml",
        skripten=Skripten(kompilera_js=False),
    )
    return utkatalog / SIDAN / "index.html"


def _ruta(element: Locator) -> FloatRect:
    ruta = element.bounding_box()
    assert ruta is not None, "elementet syns inte"
    return ruta


def _bildens_bredd(bild: Locator) -> int:
    """Bildens bredd i pixlar när den har laddats klart, 0 om den inte gick att ladda."""
    bild.evaluate("bild => bild.decode().catch(() => undefined)")
    return int(bild.evaluate("bild => bild.naturalWidth"))


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_sektionens_bild_visas_under_texten(
    page: Page, bas_url: str, sidan_med_bild: Path, bevis: Bevis
) -> None:
    adress = f"{bas_url}/{SIDAN}/"
    page.route(adress, lambda route: route.fulfill(path=sidan_med_bild, content_type="text/html"))
    page.goto(adress)
    bilden = page.get_by_role("img", name=ALT)
    expect(bilden).to_be_visible()
    bilden.scroll_into_view_if_needed()
    sektionen = page.locator("section", has=bilden)
    ruta = _ruta(bilden)

    assert _bildens_bredd(bilden) > 0
    assert ruta["y"] > _ruta(sektionen.locator("p").last)["y"]
    assert ruta["width"] <= _ruta(sektionen)["width"]
    assert ruta["width"] / ruta["height"] == pytest.approx(16 / 9, rel=0.01)
    bevis(page, "us4_s3")
