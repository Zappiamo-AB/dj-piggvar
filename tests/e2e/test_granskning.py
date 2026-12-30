"""Visuellt granskningsunderlag för PR:er (research R30). Körs bara med GRANSKNING_KATALOG.

- test_skarmbilder: helsidesbilder av alla sidor på dator och mobil (före och efter i en PR),
  tagna när alla bilder på sidan har laddats (`skarmbild.py`, T415).
- test_flode_*: video av huvudflödena.
"""

import re
from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect
from skarmbild import ta_skarmbild

pytestmark = pytest.mark.e2e

VYER = {"dator": {"width": 1440, "height": 900}, "mobil": {"width": 390, "height": 844}}


def _sidor(dist: Path) -> dict[str, str]:
    """Filnamn för bilden → adress på sajten."""
    sidor = {}
    for fil in sorted(dist.rglob("*.html")):
        relativ = fil.relative_to(dist).as_posix()
        if relativ == "404.html":
            sidor["404"] = "/finns-inte/"
        elif relativ == "index.html":
            sidor["start"] = "/"
        else:
            sidor[relativ.removesuffix("/index.html").replace("/", "-")] = (
                "/" + relativ.removesuffix("index.html")
            )
    return sidor


@pytest.fixture
def katalog(granskning: Path | None, browser_name: str) -> Path:
    """Underlaget tas bara i Chromium, så att Firefox inte skriver över bilderna och videon
    (research R39 punkt 4)."""
    if granskning is None:
        pytest.skip("GRANSKNING_KATALOG är inte satt")
    if browser_name != "chromium":
        pytest.skip("granskningsunderlaget tas bara i Chromium")
    return granskning


def test_skarmbilder(browser: Browser, bas_url: str, dist: Path, katalog: Path) -> None:
    ut = katalog / "sidor"
    ut.mkdir(parents=True, exist_ok=True)
    for vy, storlek in VYER.items():
        kontext = browser.new_context(viewport=storlek, device_scale_factor=1)
        sida = kontext.new_page()
        for namn, adress in _sidor(dist).items():
            # Utan att vänta på bilderna här, så att `ta_skarmbild` kan namnge en som hänger.
            sida.goto(f"{bas_url}{adress}", wait_until="domcontentloaded")
            ta_skarmbild(sida, ut / f"{namn}-{vy}.png")
        kontext.close()


def test_flode_prisforslag(browser: Browser, bas_url: str, katalog: Path) -> None:
    """Spårljuset: fyll i formuläret och få ett pris utan omladdning."""
    video = katalog / "video"
    kontext = browser.new_context(
        viewport=VYER["dator"], record_video_dir=video, record_video_size=VYER["dator"]
    )
    sida = kontext.new_page()
    sida.goto(f"{bas_url}/pris-och-boka/")
    sida.get_by_label("Typ av event").select_option("privatfest")
    sida.get_by_label("Datum").fill("2027-06-12")
    sida.get_by_label("Postnummer").press_sequentially("582 22", delay=80)
    expect(sida.locator("[data-resultat]")).to_contain_text(re.compile("4 000 kr"))
    sida.wait_for_timeout(1500)
    inspelning = sida.video
    kontext.close()
    if inspelning is not None:
        inspelning.save_as(video / "prisforslag.webm")
        inspelning.delete()
