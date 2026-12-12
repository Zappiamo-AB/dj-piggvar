"""Mobillayout: inga element utanför skärmen och ingen sidledsrullning (FR-054, SC-012, T166).

Kontrollen på en riktig iPhone, som det här testet inte kan göra, finns i issue #26.

Varje sida öppnas i WebKit (Safaris motor, med iPhone-emulering) och Chromium (Android), i
bredderna 320 och 390 px och i båda temana. Playwrights WebKit är nära, men inte identisk med,
Safari på en iPhone. Kontrollera därför rättningar av mobilfel även på en riktig telefon.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, BrowserContext, Page, Playwright, expect

pytestmark = pytest.mark.e2e

BREDDER = [320, 390]
TEMAN = ["klubb", "dag"]
MOTORER = {"webkit": "iPhone 13", "chromium": "Pixel 7"}

# Två slags fel: synligt innehåll utanför skärmen, och innehåll som en förälder med
# `overflow: hidden` klipper av (till exempel ett för långt ord i ett kort). Undantag: element
# som är avsiktligt dolda (`.dp-visually-hidden` för skärmläsare, honungsfältet `.dp-hp` mot
# skräppost) och bilder, video och grafik, som ofta beskärs med avsikt.
UTANFOR_SKARMEN = """
() => {
  const bredd = document.documentElement.clientWidth;
  const MEDIA = ["img", "picture", "video", "canvas", "svg", "iframe"];
  // Dolt för ögat: osynligt, bortklippt, eller ett fält på 1×1 px utanför flödet
  // (`.dp-visually-hidden` för skärmläsare, `.dp-hp` mot skräppost).
  const dolt = (el) => {
    const s = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    const pyttelitet = ["absolute", "fixed"].includes(s.position) && r.width <= 1 && r.height <= 1;
    return s.visibility === "hidden" || s.display === "none" || s.clipPath !== "none"
      || (s.clip && s.clip !== "auto") || Number(s.opacity) === 0 || pyttelitet;
  };
  const doltKedja = (el) => {
    for (let e = el; e && e !== document.body; e = e.parentElement) if (dolt(e)) return true;
    return false;
  };
  const media = (el) => MEDIA.includes(el.tagName.toLowerCase()) || el.closest("svg") !== null;
  const klipper = (el) => {
    const s = getComputedStyle(el);
    return ["hidden", "clip"].includes(s.overflowX) && el.scrollWidth > el.clientWidth + 1;
  };
  const namn = (el) => el.tagName.toLowerCase() + (el.id ? "#" + el.id : "")
    + (typeof el.className === "string" && el.className.trim()
      ? "." + el.className.trim().split(/\\s+/).join(".") : "");
  const sticker_ut = (el, kant) => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && (r.right > kant.right + 1 || r.left < kant.left - 1);
  };
  const skarm = { left: 0, right: bredd };
  const fel = [];
  for (const el of document.body.querySelectorAll("*")) {
    if (doltKedja(el) || media(el)) continue;
    if (sticker_ut(el, skarm)) {
      const r = el.getBoundingClientRect();
      fel.push(`${namn(el)} (${Math.round(r.left)}–${Math.round(r.right)} px)`);
    }
    if (klipper(el)) {
      const kant = el.getBoundingClientRect();
      // Bara bilder och grafik får beskäras. Allt annat, även ren text, är ett fel.
      const beskarning = [...el.querySelectorAll("*")]
        .some((barn) => media(barn) && sticker_ut(barn, kant));
      if (!beskarning) fel.push(`innehåll klipps av i ${namn(el)}`);
    }
  }
  return {
    rullar_i_sidled: document.documentElement.scrollWidth > bredd + 1,
    utanfor: fel.slice(0, 10),
  };
}
"""


def _sidor(dist: Path) -> list[str]:
    adresser = []
    for fil in sorted(dist.rglob("*.html")):
        relativ = fil.relative_to(dist).as_posix()
        if relativ == "404.html":
            adresser.append("/finns-inte/")
        else:
            adresser.append("/" + relativ.removesuffix("index.html"))
    return adresser


@dataclass(frozen=True)
class Mobil:
    """En webbläsare med telefonemulering. `ny_kontext(bredd)` öppnar en skärm med den bredden."""

    motor: str
    webblasare: Browser
    enhet: dict[str, Any]

    def ny_kontext(self, bredd: int) -> BrowserContext:
        return self.webblasare.new_context(
            **{**self.enhet, "viewport": {"width": bredd, "height": 844}}
        )


@pytest.fixture(scope="module", params=list(MOTORER))
def mobil(request: pytest.FixtureRequest, playwright: Playwright) -> Iterator[Mobil]:
    motor: str = request.param
    enhet: dict[str, Any] = dict(playwright.devices[MOTORER[motor]])
    enhet.pop("default_browser_type", None)
    webblasare = getattr(playwright, motor).launch()
    yield Mobil(motor, webblasare, enhet)
    webblasare.close()


@pytest.mark.parametrize("bredd", BREDDER)
def test_sc012_inga_element_utanfor_skarmen(
    mobil: Mobil, bas_url: str, dist: Path, bredd: int
) -> None:
    """Varje sida i startläget, båda temana."""
    kontext = mobil.ny_kontext(bredd)
    sida = kontext.new_page()
    fel = []
    for adress in _sidor(dist):
        for tema in TEMAN:
            resultat = _kontrollera(sida, f"{bas_url}{adress}", tema)
            if resultat["rullar_i_sidled"] or resultat["utanfor"]:
                fel.append(f"{adress} ({tema}): {', '.join(resultat['utanfor']) or 'rullar'}")
    kontext.close()
    assert fel == [], f"{mobil.motor} i {bredd} px:\n" + "\n".join(fel)


@pytest.mark.parametrize("postnummer", ["582 22", "000 00"], ids=["prisforslag", "fel"])
def test_sc012_kalkylatorn_efter_berakning(mobil: Mobil, bas_url: str, postnummer: str) -> None:
    """Kalkylatorn i 320 px med ifyllda fält och ett svar: ett prisförslag eller ett fel."""
    kontext = mobil.ny_kontext(min(BREDDER))
    sida = kontext.new_page()
    sida.goto(f"{bas_url}/pris-och-boka/")
    sida.get_by_label("Datum").fill((date.today() + timedelta(days=60)).isoformat())
    sida.get_by_label("Postnummer").fill(postnummer)
    sida.get_by_role("checkbox", name=re.compile("^Toppar")).check()
    sida.get_by_role("checkbox", name=re.compile("^Baslåda")).check()
    sida.get_by_role("button", name="Räkna ut pris").last.click()
    # Spårljusets skript visar ett allmänt fel. Fel per fält kommer med T052.
    expect(sida.locator("[data-resultat]")).to_contain_text(re.compile(r"kr|Postnumret|gick fel"))
    resultat = _mat(sida)
    kontext.close()
    assert not resultat["rullar_i_sidled"], f"{mobil.motor}: sidan rullar i sidled"
    assert resultat["utanfor"] == [], f"{mobil.motor}: " + ", ".join(resultat["utanfor"])


def _kontrollera(sida: Page, url: str, tema: str) -> dict[str, Any]:
    sida.goto(url)
    sida.wait_for_load_state("networkidle")
    sida.evaluate("tema => document.documentElement.setAttribute('data-theme', tema)", tema)
    return _mat(sida)


def _mat(sida: Page) -> dict[str, Any]:
    resultat: dict[str, Any] = sida.evaluate(UTANFOR_SKARMEN)
    return resultat
