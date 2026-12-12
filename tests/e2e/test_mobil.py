"""Mobillayout: inga element utanför skärmen och ingen sidledsrullning (FR-054, SC-012, T166).

Varje sida öppnas i WebKit (Safaris motor, med iPhone-emulering) och Chromium (Android), i
bredderna 320 och 390 px och i båda temana. Playwrights WebKit är nära, men inte identisk med,
Safari på en iPhone. Kontrollera därför rättningar av mobilfel även på en riktig telefon.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, Page, Playwright

pytestmark = pytest.mark.e2e

BREDDER = [320, 390]
TEMAN = ["klubb", "dag"]
MOTORER = {"webkit": "iPhone 13", "chromium": "Pixel 7"}

# Element som ligger utanför skärmen fast de inte syns räknas inte: sådant som en förälder
# klipper bort, och avsiktligt dolda element (till exempel länken "Hoppa till innehållet").
UTANFOR_SKARMEN = """
() => {
  const bredd = document.documentElement.clientWidth;
  const klipps = (el) => {
    for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
      const s = getComputedStyle(p);
      if (["hidden", "clip"].includes(s.overflowX) || ["hidden", "clip"].includes(s.overflow)) {
        return true;
      }
    }
    return false;
  };
  const dolt = (el) => {
    const s = getComputedStyle(el);
    return s.visibility === "hidden" || s.display === "none" || s.clipPath !== "none"
      || (s.clip && s.clip !== "auto") || Number(s.opacity) === 0;
  };
  const utanfor = [];
  for (const el of document.body.querySelectorAll("*")) {
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    if (r.right <= bredd + 1 && r.left >= -1) continue;
    if (dolt(el) || klipps(el)) continue;
    const namn = el.tagName.toLowerCase() + (el.id ? "#" + el.id : "")
      + (el.className && typeof el.className === "string"
        ? "." + el.className.trim().split(/\\s+/).join(".") : "");
    utanfor.push(`${namn} (${Math.round(r.left)}–${Math.round(r.right)} px)`);
  }
  return {
    rullar_i_sidled: document.documentElement.scrollWidth > bredd + 1,
    utanfor: utanfor.slice(0, 10),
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


@pytest.fixture(scope="module", params=list(MOTORER))
def motor(request: pytest.FixtureRequest, playwright: Playwright) -> Iterator[tuple[str, Browser]]:
    namn: str = request.param
    webblasare = getattr(playwright, namn).launch()
    yield namn, webblasare
    webblasare.close()


@pytest.mark.parametrize("bredd", BREDDER)
def test_inga_element_utanfor_skarmen(
    motor: tuple[str, Browser], playwright: Playwright, bas_url: str, dist: Path, bredd: int
) -> None:
    namn, webblasare = motor
    enhet: dict[str, Any] = dict(playwright.devices[MOTORER[namn]])
    enhet.pop("default_browser_type", None)
    enhet["viewport"] = {"width": bredd, "height": 844}
    kontext = webblasare.new_context(**enhet)
    sida = kontext.new_page()
    fel = []
    for adress in _sidor(dist):
        for tema in TEMAN:
            resultat = _kontrollera(sida, f"{bas_url}{adress}", tema)
            if resultat["rullar_i_sidled"] or resultat["utanfor"]:
                fel.append(f"{adress} ({tema}): {', '.join(resultat['utanfor']) or 'rullar'}")
    kontext.close()
    assert fel == [], f"{namn} i {bredd} px:\n" + "\n".join(fel)


def _kontrollera(sida: Page, url: str, tema: str) -> dict[str, Any]:
    sida.goto(url)
    sida.wait_for_load_state("networkidle")
    sida.evaluate("tema => document.documentElement.setAttribute('data-theme', tema)", tema)
    resultat: dict[str, Any] = sida.evaluate(UTANFOR_SKARMEN)
    return resultat
