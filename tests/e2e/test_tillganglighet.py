"""Tillgänglighet enligt WCAG 2.1 AA med axe (constitution, T133).

axe-core (npm) läses in i sidan och kontrollerar reglerna med taggarna för WCAG 2.0 och 2.1,
nivå A och AA. Varje byggd sida kontrolleras i båda temana, eftersom kontrasten beror på temat.
Kalkylatorn kontrolleras också efter en beräkning, både med ett prisförslag och med ett fel.

axe hittar ungefär hälften av alla brister. Resten, till exempel att ordningen för tangentbordet
är logisk och att texterna går att förstå, kräver en manuell kontroll.
"""

import re
from datetime import date, timedelta
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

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


def brister(sida: Page) -> list[str]:
    """Bristerna enligt axe på sidan som är öppen."""
    sida.add_script_tag(path=AXE)
    resultat: list[str] = sida.evaluate(KOR_AXE, WCAG_21_AA)
    return resultat


@pytest.mark.parametrize("tema", TEMAN)
def test_wcag21aa_varje_sida(page: Page, bas_url: str, sidor: list[str], tema: str) -> None:
    fel = []
    for adress in sidor:
        page.goto(f"{bas_url}{adress}")
        page.wait_for_load_state("networkidle")
        page.evaluate("tema => document.documentElement.setAttribute('data-theme', tema)", tema)
        fel += [f"{adress}: {brist}" for brist in brister(page)]
    assert fel == [], f"Tema {tema}:\n" + "\n".join(fel)


@pytest.mark.parametrize("postnummer", ["582 22", "000 00"], ids=["prisforslag", "fel"])
def test_wcag21aa_kalkylatorn_efter_berakning(page: Page, bas_url: str, postnummer: str) -> None:
    page.goto(f"{bas_url}/pris-och-boka/")
    page.get_by_label("Datum").fill((date.today() + timedelta(days=60)).isoformat())
    page.get_by_label("Postnummer").fill(postnummer)
    page.get_by_role("checkbox", name=re.compile("^Toppar")).check()
    page.get_by_role("button", name="Räkna ut pris").last.click()
    expect(page.locator(".dp-calc__amount, [data-fel]").first).to_be_visible()
    assert brister(page) == []
