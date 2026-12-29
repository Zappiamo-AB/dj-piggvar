"""Väntan på webbtypsnitten, för tester som mäter en sida i startläget (T394).

`page.goto` väntar tills sidan och dess bilder har laddats. Typsnitten kan komma senare, eftersom
de har `font-display: swap`, och de ändrar textens bredd. Att i stället vänta på ett tyst nätverk
(`networkidle`) tar minst en halv sekund per sida (spec 002, research R60 punkt 1).
"""

from playwright.sync_api import Page

# Webbläsaren börjar hämta ett typsnitt först när sidan har fått sin layout. Därför läses en
# storlek först, som tvingar fram layouten. Annars kan `ready` vara klar innan hämtningen börjar.
TYPSNITTEN_AR_LADDADE = """
async () => {
  document.body.getBoundingClientRect();
  await document.fonts.ready;
}
"""


def vanta_pa_typsnitten(sida: Page) -> None:
    sida.evaluate(TYPSNITTEN_AR_LADDADE)
