"""Tillgänglighet enligt WCAG 2.1 AA med axe (constitution, T133).

axe-core (npm) läses in i sidan och kontrollerar reglerna med taggarna för WCAG 2.0 och 2.1,
nivå A och AA. Varje byggd sida kontrolleras i båda temana, eftersom kontrasten beror på temat.
Kalkylatorn kontrolleras också efter en beräkning, både med ett prisförslag och med ett fel, i
båda temana.

axe hittar ungefär hälften av alla brister. Resten, till exempel att ordningen för tangentbordet
är logisk och att texterna går att förstå, kräver en manuell kontroll.
"""

import re
import uuid
from collections.abc import Callable, Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, Page, expect
from typsnitt import vanta_pa_typsnitten

pytestmark = pytest.mark.e2e

AXE = Path(__file__).resolve().parents[2] / "node_modules" / "axe-core" / "axe.min.js"
WCAG_21_AA = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]
TEMAN = ["klubb", "dag"]

# Kör axe och returnerar en rad per regel som bryts, med de första elementen som bryter den.
KOR_AXE = """
async (taggar) => {
  const svar = await axe.run(document, { runOnly: { type: "tag", values: taggar } });
  return svar.violations.map((brott) => {
    const element = brott.nodes.slice(0, 3).map((n) => n.target.join(" ")).join(", ");
    return `${brott.id} (${brott.impact}): ${brott.help}. ${element}`;
  });
}
"""


# Byter tema och väntar tills övergångarna är klara (till exempel textfärgen i `.dp-btn`, som
# går över på 0,15 s). Annars kan axe mäta en färg mitt i övergången och rapportera för låg
# kontrast, fast sidan är rätt.
BYT_TEMA = """
async (tema) => {
  document.documentElement.setAttribute("data-theme", tema);
  await Promise.all(document.getAnimations().map((animation) => animation.finished));
}
"""


def brister(sida: Page, tema: str) -> list[str]:
    """Bristerna enligt axe på sidan som är öppen, i temat `tema`."""
    sida.evaluate(BYT_TEMA, tema)
    sida.add_script_tag(path=AXE)
    resultat: list[str] = sida.evaluate(KOR_AXE, WCAG_21_AA)
    return resultat


@pytest.mark.parametrize("tema", TEMAN)
def test_wcag21aa_varje_sida(page: Page, bas_url: str, sidor: list[str], tema: str) -> None:
    fel = []
    for adress in sidor:
        page.goto(f"{bas_url}{adress}")
        vanta_pa_typsnitten(page)
        fel += [f"{adress}: {brist}" for brist in brister(page, tema)]
    assert fel == [], f"Tema {tema}:\n" + "\n".join(fel)


@pytest.mark.parametrize("tema", TEMAN)
@pytest.mark.parametrize("postnummer", ["582 22", "000 00"], ids=["prisforslag", "fel"])
def test_wcag21aa_kalkylatorn_efter_berakning(
    page: Page, bas_url: str, postnummer: str, tema: str
) -> None:
    """Prisförslaget och felet har egna färger per tema (`--green-text`, `--danger-text`)."""
    page.goto(f"{bas_url}/pris-och-boka/")
    page.get_by_label("Typ av event").select_option("privatfest")
    page.get_by_label("Datum").fill((date.today() + timedelta(days=60)).isoformat())
    page.get_by_label("Postnummer").fill(postnummer)
    page.get_by_role("checkbox", name=re.compile("^Toppar")).check()
    expect(page.locator(".dp-calc__amount, [data-fel]").first).to_be_visible()
    assert brister(page, tema) == []


# --- US3-9: länkarnas kontrast och understrykning (FR-058, T253) -----------------------------
#
# axe mäter bara det som syns när sidan laddas, och har därför missat länkarna i formulärets
# steg 3. Här mäts varje länk med text för sig: textens färg mot bakgrunden den står på, där
# genomskinliga bakgrunder läggs ovanpå varandra upp till den första som täcker.

MINSTA_KONTRAST = 4.5  # WCAG 2.1 AA, kriterium 1.4.3 (FR-058)
WEBBLASARENS_LANKFARGER = [(0, 0, 238), (85, 26, 139)]  # blå och besökt i Chromium och Firefox
BEVIS_PER_TEMA = {"klubb": "us3_s9", "dag": "us3_s9_dag"}

MAT_LANKAR = """
(omrade) => {
  const rgba = (varde) => {
    const [r, g, b, a = 1] = varde.match(/[\\d.]+/g).map(Number);
    return [r, g, b, a];
  };
  const lager = (element) => {
    const farger = [];
    for (let e = element; e; e = e.parentElement) {
      const farg = rgba(getComputedStyle(e).backgroundColor);
      if (farg[3] > 0) farger.push(farg);
      if (farg[3] === 1) break;
    }
    return farger;
  };
  const blanda = (farger) => farger.reduceRight(
    (under, [r, g, b, a]) => [r * a + under[0] * (1 - a), g * a + under[1] * (1 - a),
                              b * a + under[2] * (1 - a)],
    [255, 255, 255]);
  // Relativ luminans och kontrast enligt WCAG 2.1.
  const linjar = (kanal) => {
    const andel = kanal / 255;
    return andel <= 0.04045 ? andel / 12.92 : ((andel + 0.055) / 1.055) ** 2.4;
  };
  const luminans = ([r, g, b]) => 0.2126 * linjar(r) + 0.7152 * linjar(g) + 0.0722 * linjar(b);
  const kontrast = (x, y) => {
    const [ljus, mork] = [luminans(x), luminans(y)].sort((p, q) => q - p);
    return (ljus + 0.05) / (mork + 0.05);
  };
  return [...document.querySelectorAll(`${omrade} a`)]
    .filter((a) => a.textContent.trim() !== "")
    .map((a) => {
      const farg = rgba(getComputedStyle(a).color).slice(0, 3);
      const bakgrund = blanda(lager(a)).map(Math.round);
      return {
        text: a.textContent.trim().slice(0, 40),
        farg,
        bakgrund,
        kontrast: kontrast(farg, bakgrund),
        // Medveten avgränsning: en länk med class räknas inte som löptext, så en länk i
        // CMS-text som får en klass (till exempel sajt-…) prövas inte för understrykningen
        // i FR-058. Kontrasten prövas ändå för alla länkar.
        lopande: !a.hasAttribute("class") && !a.closest("header, nav, footer"),
        understruken: getComputedStyle(a).textDecorationLine.includes("underline"),
      };
    });
}
"""


def _fel_i_lanken(lank: dict[str, Any]) -> list[str]:
    """Det som bryter mot FR-058 för en länk, eller en tom lista."""
    farg, bakgrund, varde = tuple(lank["farg"]), tuple(lank["bakgrund"]), lank["kontrast"]
    fel = [f"{varde:.2f}:1 ({farg} mot {bakgrund})"] if varde < MINSTA_KONTRAST else []
    fel += ["webbläsarens färg"] if farg in WEBBLASARENS_LANKFARGER else []
    fel += ["inte understruken"] if lank["lopande"] and not lank["understruken"] else []
    return fel


def lankbrister(sida: Page, tema: str, omrade: str = "body") -> list[str]:
    """En rad per länk i `omrade` som bryter mot FR-058 i temat `tema`."""
    sida.evaluate(BYT_TEMA, tema)
    lankar = sida.evaluate(MAT_LANKAR, omrade)
    assert lankar, f"inga länkar i {omrade}"
    rader = [(lank["text"], _fel_i_lanken(lank)) for lank in lankar]
    return [f'"{text}": {", ".join(fel)}' for text, fel in rader if fel]


@pytest.mark.parametrize("tema", TEMAN)
@pytest.mark.scenario("001", "us3_s9")
def test_us3_s9_lankarna_pa_varje_sida(
    page: Page, bas_url: str, sidor: list[str], tema: str
) -> None:
    fel = []
    for adress in sidor:
        page.goto(f"{bas_url}{adress}")
        fel += [f"{adress}: {brist}" for brist in lankbrister(page, tema)]
    assert fel == [], f"Tema {tema}:\n" + "\n".join(fel)


def _till_steg_3(sida: Page) -> None:
    sida.get_by_label("Typ av event").select_option("privatfest")
    sida.get_by_label("Datum").fill((date.today() + timedelta(days=60)).isoformat())
    sida.get_by_label("Postnummer").fill("582 22")
    sida.get_by_label("Eventets adress").fill("Storgatan 1, Linköping")
    sida.get_by_role("button", name="Fortsätt").click()
    sida.get_by_label("Namn", exact=True).fill("Testa Testsson")
    sida.get_by_label("E-post", exact=True).fill("testa@exempel.se")
    sida.get_by_label("Telefon").fill("070-123 45 67")
    sida.get_by_role("button", name="Fortsätt").click()


@pytest.mark.parametrize("tema", TEMAN)
@pytest.mark.scenario("001", "us3_s9")
def test_us3_s9_lankarna_i_formularets_steg_3_med_javascript(
    page: Page, bas_url: str, tema: str, bevis: Callable[[Page, str], None]
) -> None:
    page.goto(f"{bas_url}/pris-och-boka/")
    _till_steg_3(page)
    steg_3 = page.locator('[data-steg="3"]')
    expect(steg_3.get_by_role("link", name="Bokningsvillkor")).to_be_visible()
    assert lankbrister(page, tema, '[data-steg="3"]') == []
    bevis(page, BEVIS_PER_TEMA[tema])


# --- US3-10: hopplänken syns när den har fokus (FR-058, kriterium 2.4.7, T258) ---------------
#
# Den dolda hjälpklassen klipper länken till 1 × 1 px. Med fokus ska den synas: större än så,
# inom vyn, överst på sin plats (inte klippt eller täckt) och med designsystemets fokusring.

HOPPLANKEN = "Hoppa till innehållet"  # webbplats.till_innehallet i content/sv/ui.toml

# Länkens ruta och vad som syns i dess mitt. Ett klippt eller täckt element träffas inte där.
MAT_HOPPLANKEN = """
() => {
  const lank = document.activeElement;
  const ruta = lank.getBoundingClientRect();
  const mitt = document.elementFromPoint(ruta.x + ruta.width / 2, ruta.y + ruta.height / 2);
  return {
    x: ruta.x, y: ruta.y, bredd: ruta.width, hojd: ruta.height,
    vyBredd: window.innerWidth, vyHojd: window.innerHeight,
    syns_i_mitten: mitt === lank || lank.contains(mitt),
  };
}
"""

# Fokusringen på elementet som har fokus, och tokenen --focus-ring omräknad till samma form.
MAT_FOKUSRINGEN = """
() => {
  const stil = getComputedStyle(document.activeElement);
  const prov = document.createElement("span");
  prov.style.color = "var(--focus-ring)";
  document.body.append(prov);
  const token = getComputedStyle(prov).color;
  prov.remove();
  return { stil: stil.outlineStyle, bredd: stil.outlineWidth, farg: stil.outlineColor, token };
}
"""

# Om fokus står på sidans innehåll (`<main id="innehall">`) eller på något inuti det.
FOKUS_I_INNEHALLET = """
() => document.getElementById("innehall").contains(document.activeElement)
"""


def _ar_inom_vyn(matt: dict[str, Any]) -> bool:
    inom_bredden = matt["x"] >= 0 and matt["x"] + matt["bredd"] <= matt["vyBredd"]
    inom_hojden = matt["y"] >= 0 and matt["y"] + matt["hojd"] <= matt["vyHojd"]
    return inom_bredden and inom_hojden


def _kontrollera_att_lanken_syns(sida: Page) -> None:
    matt = sida.evaluate(MAT_HOPPLANKEN)
    storlek = f"{matt['bredd']} × {matt['hojd']} px"
    assert min(matt["bredd"], matt["hojd"]) > 1, f"klippt till {storlek}"
    assert _ar_inom_vyn(matt), f"utanför vyn: {matt}"
    assert matt["syns_i_mitten"], "länken är klippt eller täckt av något annat"


def _kontrollera_fokusringen(sida: Page) -> None:
    ring = sida.evaluate(MAT_FOKUSRINGEN)
    assert (ring["stil"], ring["bredd"], ring["farg"]) == ("solid", "2px", ring["token"])


@pytest.mark.scenario("001", "us3_s10")
def test_us3_s10_hopplanken_syns_vid_fokus(
    page: Page, bas_url: str, bevis: Callable[[Page, str], None]
) -> None:
    page.goto(f"{bas_url}/")
    page.keyboard.press("Tab")
    expect(page.get_by_role("link", name=HOPPLANKEN)).to_be_focused()
    _kontrollera_att_lanken_syns(page)
    _kontrollera_fokusringen(page)
    page.keyboard.press("Enter")
    assert page.evaluate(FOKUS_I_INNEHALLET), "fokus står inte på sidans innehåll"
    bevis(page, "us3_s10")


def test_hopplankens_mal_far_ingen_fokusring(page: Page, bas_url: str) -> None:
    """FR-058 (revision 7): sidans innehåll, hopplänkens mål, får ingen ring."""
    page.goto(f"{bas_url}/")
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    expect(page.locator("#innehall")).to_be_focused()
    assert page.evaluate(MAT_FOKUSRINGEN)["stil"] == "none"


# --- US3-11: fokusringen där skriptet flyttar fokus på Pris och boka (FR-058, T262) ----------
#
# Formuläret flyttar fokus till rubriken i nästa steg och till kvittot (`frontend/src/
# forfragan.ts`). Besökaren använder tangentbordet: knapparna trycks med Enter, inte med musen.
# Testet skickar en förfrågan, så det får en egen IP-adress och e-postadress, som testerna för
# US2, för att begränsningarna per IP och e-post inte ska stoppa ett annat test.


@pytest.fixture
def pris_och_boka(browser: Browser, bas_url: str) -> Iterator[Page]:
    kontext = browser.new_context()
    ip = f"198.51.100.{uuid.uuid4().int % 250 + 1}"
    kontext.set_extra_http_headers({"cloudfront-viewer-address": f"{ip}:4711"})
    sida = kontext.new_page()
    sida.goto(f"{bas_url}/pris-och-boka/")
    yield sida
    kontext.close()


def _tryck_enter_pa(sida: Page, knapp: str) -> None:
    sida.get_by_role("button", name=knapp).press("Enter")


def _kontrollera_fokus_med_ring(sida: Page, selektor: str) -> None:
    expect(sida.locator(selektor)).to_be_focused()
    _kontrollera_fokusringen(sida)


def _fyll_steg_1(sida: Page) -> None:
    sida.get_by_label("Typ av event").select_option("privatfest")
    sida.get_by_label("Datum").fill((date.today() + timedelta(days=60)).isoformat())
    sida.get_by_label("Postnummer").fill("582 22")
    sida.get_by_label("Eventets adress").fill("Storgatan 1, Linköping")


def _fyll_steg_2(sida: Page) -> None:
    sida.get_by_label("Namn", exact=True).fill("Testa Testsson")
    sida.get_by_label("E-post", exact=True).fill(f"besokare-{uuid.uuid4().hex[:10]}@exempel.se")
    sida.get_by_label("Telefon").fill("070-123 45 67")


@pytest.mark.scenario("001", "us3_s11")
def test_us3_s11_fokusringen_pa_stegrubrikerna_och_kvittot(
    pris_och_boka: Page, bevis: Callable[[Page, str], None]
) -> None:
    sida = pris_och_boka
    _fyll_steg_1(sida)
    _tryck_enter_pa(sida, "Fortsätt")
    _kontrollera_fokus_med_ring(sida, "#steg-2")
    _fyll_steg_2(sida)
    _tryck_enter_pa(sida, "Fortsätt")
    _kontrollera_fokus_med_ring(sida, "#steg-3")
    sida.get_by_role("checkbox", name=re.compile("^Jag godkänner")).press("Space")
    _tryck_enter_pa(sida, "Skicka bokningsförfrågan")
    _kontrollera_fokus_med_ring(sida, "[data-kvitto]")
    bevis(sida, "us3_s11")
