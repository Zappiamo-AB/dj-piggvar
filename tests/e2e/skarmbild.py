"""Helsidesbilden i granskningsunderlaget (research R30, *Ändrat 2026-12-30*, T415).

Skärmbilden tas först när alla bilder på sidan har laddats. En bild med `loading="lazy"` laddas
annars först när den syns, och saknas då i helsidesbilden.
"""

from pathlib import Path

from playwright.sync_api import Page

TIDSGRANS_MS = 10_000

# Laddar alla bilder direkt och ger adresserna till dem som inte har laddats inom tidsgränsen.
# `decode()` är klar när bilden går att rita, och misslyckas när den inte går att ladda.
BILDER_SOM_INTE_LADDAS = """
async (tidsgransMs) => {
  const bilder = [...document.images];
  const laddas = (bild) => {
    bild.loading = "eager";
    const tidsgrans = new Promise((klar) => setTimeout(() => klar(false), tidsgransMs));
    return Promise.race([bild.decode().then(() => true, () => false), tidsgrans]);
  };
  const laddade = await Promise.all(bilder.map(laddas));
  return bilder.filter((_, nummer) => !laddade[nummer]).map((bild) => bild.currentSrc || bild.src);
}
"""


def _ladda_alla_bilder(sida: Page, tidsgrans_ms: int) -> None:
    """Väntar in alla bilder. En bild som inte går att ladda ger ett fel som namnger den."""
    saknas = sida.evaluate(BILDER_SOM_INTE_LADDAS, tidsgrans_ms)
    assert not saknas, f"Bilder som inte gick att ladda på {sida.url}: {', '.join(saknas)}"


def ta_skarmbild(sida: Page, fil: Path, tidsgrans_ms: int = TIDSGRANS_MS) -> None:
    """Sparar en skärmbild av hela sidan när alla bilder på den har laddats."""
    _ladda_alla_bilder(sida, tidsgrans_ms)
    sida.wait_for_load_state("networkidle")
    sida.screenshot(path=fil, full_page=True)
