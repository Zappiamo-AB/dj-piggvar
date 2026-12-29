"""Mobillayout: inga element utanför skärmen och ingen sidledsrullning (FR-054, SC-012, T166).

Kontrollen på en riktig iPhone, som det här testet inte kan göra, finns i issue #26.
Att värdet i datum- och tidsfälten står mitt i fältet i höjdled prövas här i WebKit (T386).

Varje sida öppnas i WebKit (Safaris motor, med iPhone-emulering) och Chromium (Android), i
bredderna 320 och 390 px och i båda temana. Playwrights WebKit är nära, men inte identisk med,
Safari på en iPhone. Kontrollera därför rättningar av mobilfel även på en riktig telefon.
"""

import io
import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

import pytest
from PIL import Image
from playwright.sync_api import Browser, BrowserContext, Locator, Page, Playwright, expect
from typsnitt import vanta_pa_typsnitten

pytestmark = pytest.mark.e2e

BREDDER = [320, 390]
TEMAN = ["klubb", "dag"]
MOTORER = {"webkit": "iPhone 13", "chromium": "Pixel 7"}

# Värdet räknas som centrerat när luckan ovanför och luckan under det skiljer högst så här
# många px. Siffrornas form gör att de inte står exakt mitt i raden ens i ett vanligt textfält.
TILLATEN_SKILLNAD = 2

# Fältets inre ruta: innanför ramen, och utan utfyllnaden till vänster och höger, så att
# bilden bara visar värdet och bakgrunden runt det.
INRE_RUTAN = """
(el) => {
  const ruta = el.getBoundingClientRect();
  const stil = getComputedStyle(el);
  const vanster = parseFloat(stil.paddingLeft);
  const hoger = parseFloat(stil.paddingRight);
  return {
    x: ruta.left + el.clientLeft + vanster,
    y: ruta.top + el.clientTop,
    width: el.clientWidth - vanster - hoger,
    height: el.clientHeight,
  };
}
"""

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


@dataclass(frozen=True)
class Luckor:
    """Avståndet i px från fältets inre ruta till värdet, ovanför och under det."""

    ovanfor: int
    under: int


def _starta(playwright: Playwright, motor: str) -> Mobil:
    enhet: dict[str, Any] = dict(playwright.devices[MOTORER[motor]])
    enhet.pop("default_browser_type", None)
    return Mobil(motor, getattr(playwright, motor).launch(), enhet)


@pytest.fixture(scope="module", params=list(MOTORER))
def mobil(request: pytest.FixtureRequest, playwright: Playwright) -> Iterator[Mobil]:
    telefon = _starta(playwright, request.param)
    yield telefon
    telefon.webblasare.close()


@pytest.fixture(scope="module", params=["webkit"])
def iphone(request: pytest.FixtureRequest, playwright: Playwright) -> Iterator[Mobil]:
    """Bara WebKit, för fel som bara syns i Safari på iPhone.

    Parametern ger testet `webkit` i id:t, så att sandlådans urval `-k "not webkit"` väljer
    bort det (`docs/autonomt.md`).
    """
    telefon = _starta(playwright, request.param)
    yield telefon
    telefon.webblasare.close()


@pytest.mark.parametrize("bredd", BREDDER)
def test_sc012_inga_element_utanfor_skarmen(
    mobil: Mobil, bas_url: str, sidor: list[str], bredd: int
) -> None:
    """Varje sida i startläget, båda temana. Sidan laddas en gång och byter tema (T394)."""
    kontext = mobil.ny_kontext(bredd)
    sida = kontext.new_page()
    fel = []
    for adress in sidor:
        sida.goto(f"{bas_url}{adress}")
        vanta_pa_typsnitten(sida)
        fel += [f"{adress} ({tema}): {brist}" for tema in TEMAN for brist in _brister(sida, tema)]
    kontext.close()
    assert fel == [], f"{mobil.motor} i {bredd} px:\n" + "\n".join(fel)


@pytest.mark.parametrize("postnummer", ["582 22", "000 00"], ids=["prisforslag", "fel"])
def test_sc012_kalkylatorn_efter_berakning(mobil: Mobil, bas_url: str, postnummer: str) -> None:
    """Kalkylatorn i 320 px med ifyllda fält och ett svar: ett prisförslag eller ett fel."""
    kontext = mobil.ny_kontext(min(BREDDER))
    sida = kontext.new_page()
    sida.goto(f"{bas_url}/pris-och-boka/")
    sida.get_by_label("Typ av event").select_option("privatfest")
    sida.get_by_label("Datum").fill((date.today() + timedelta(days=60)).isoformat())
    sida.get_by_label("Postnummer").fill(postnummer)
    sida.get_by_role("checkbox", name=re.compile("^Toppar")).check()
    sida.get_by_role("checkbox", name=re.compile("^Baslåda")).check()
    expect(sida.locator(".dp-calc__amount, [data-fel]").first).to_be_visible()
    resultat = _mat(sida)
    kontext.close()
    assert not resultat["rullar_i_sidled"], f"{mobil.motor}: sidan rullar i sidled"
    assert resultat["utanfor"] == [], f"{mobil.motor}: " + ", ".join(resultat["utanfor"])


@pytest.mark.parametrize("falt", ["Datum", "Starttid"])
def test_sc012_datum_och_tid_star_mitt_i_faltet(iphone: Mobil, bas_url: str, falt: str) -> None:
    """Värdet står mitt i fältet i höjdled, som i de andra fälten (T386, issue #26).

    Testet tar en bild av fältets inre ruta och jämför luckan ovanför värdet med luckan under.
    """
    kontext = iphone.ny_kontext(min(BREDDER))
    sida = kontext.new_page()
    sida.goto(f"{bas_url}/pris-och-boka/")
    _fyll_i_datum(sida)
    luckor = _luckor_kring_vardet(sida.get_by_label(falt))
    kontext.close()
    assert abs(luckor.ovanfor - luckor.under) <= TILLATEN_SKILLNAD, (
        f"{falt}: {luckor.ovanfor} px ovanför värdet och {luckor.under} px under"
    )


def _fyll_i_datum(sida: Page) -> None:
    """Fyller i ett datum och flyttar fokus, så att ingen markering i fältet syns i bilden."""
    datum = sida.get_by_label("Datum")
    datum.fill((date.today() + timedelta(days=60)).isoformat())
    datum.blur()


def _luckor_kring_vardet(falt: Locator) -> Luckor:
    bild = _bild_av_inre_rutan(falt)
    rader = _rader_med_varde(bild)
    assert rader, "inget värde syns i fältet"
    return Luckor(ovanfor=rader[0], under=bild.height - 1 - rader[-1])


def _bild_av_inre_rutan(falt: Locator) -> Image.Image:
    falt.scroll_into_view_if_needed()
    ruta = falt.evaluate(INRE_RUTAN)
    png = falt.page.screenshot(clip=ruta, scale="css")
    return Image.open(io.BytesIO(png)).convert("RGB")


def _rader_med_varde(bild: Image.Image) -> list[int]:
    """Bildraderna där något annat än bakgrunden syns. Bakgrunden tas i övre högra hörnet."""
    bakgrund = bild.getpixel((bild.width - 1, 0))
    return [y for y in range(bild.height) if _har_annan_farg(bild, y, bakgrund)]


def _har_annan_farg(bild: Image.Image, y: int, bakgrund: object) -> bool:
    return any(bild.getpixel((x, y)) != bakgrund for x in range(bild.width))


def _brister(sida: Page, tema: str) -> list[str]:
    """Det som sticker ut på sidan som är öppen, i temat `tema`, eller en tom lista."""
    sida.evaluate("tema => document.documentElement.setAttribute('data-theme', tema)", tema)
    resultat = _mat(sida)
    if resultat["rullar_i_sidled"] and not resultat["utanfor"]:
        return ["rullar"]
    return list(resultat["utanfor"])


def _mat(sida: Page) -> dict[str, Any]:
    resultat: dict[str, Any] = sida.evaluate(UTANFOR_SKARMEN)
    return resultat
