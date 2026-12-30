"""En borttagen DJ-sida leds till Om oss (T103, US4-7, research R21).

Den byggda sitemapen jämförs med en driftsatt sitemap som också hade `/dj/gammal-dj/`. Den
sidan finns inte i bygget och får en omdirigering. Stigs DJ-sida finns kvar och får ingen.
Fallen i jämförelsen prövas i tests/unit/webbplats/test_omdirigeringar.py.
"""

from pathlib import Path

import pytest

from djpiggvar.ingangar.sokvagar import BAS_URL
from djpiggvar.webbplats.tillampning import omdirigeringar

BORTTAGEN = "/dj/gammal-dj/"


def _sitemap_med(sitemap: str, sokvag: str) -> str:
    """Sitemapen med ytterligare en adress, som om sidan fanns vid föregående driftsättning."""
    rad = f"  <url><loc>{BAS_URL}{sokvag}</loc><lastmod>2026-12-01</lastmod></url>\n</urlset>"
    return sitemap.replace("</urlset>", rad)


@pytest.mark.scenario("001", "us4_s7")
def test_us4_s7_en_borttagen_dj_sida_far_en_omdirigering(dist: Path) -> None:
    ny = (dist / "sitemap.xml").read_text(encoding="utf-8")
    foregaende = _sitemap_med(ny, BORTTAGEN)

    andring = omdirigeringar.omdirigeringar(befintliga=frozenset(), foregaende=foregaende, ny=ny)

    assert andring.lagg_till == frozenset({BORTTAGEN})
