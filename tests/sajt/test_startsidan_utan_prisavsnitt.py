"""Startsidan har inget prisavsnitt, och knappen till kalkylatorn är kvar (T460, FR-022,
research R64).

Prisavsnittet känns igen på rubrikens id, `prismodell`, som på Pris och boka
(test_pris_och_boka.py). Belopp och ord söks inte på startsidan, eftersom en redigerare får
skriva en egen sektion som nämner ett pris med en platshållare.
"""

import re

from sajtkatalog import som_text

STARTSIDAN = "index.html"
PRIS_OCH_BOKA = "pris-och-boka/index.html"
PRISAVSNITTET = re.compile(r'(?:id|aria-labelledby)="prismodell"')
LANK_TILL_PRIS_OCH_BOKA = re.compile(r'<a\b[^>]*href="/pris-och-boka/"[^>]*>.*?</a>', re.DOTALL)
MAIN = re.compile(r"<main\b.*?</main>", re.DOTALL)


def _huvudinnehall(html: str) -> str:
    traff = MAIN.search(html)
    assert traff, "sidan saknar <main>"
    return traff.group(0)


def test_fr_022_prisavsnittet_star_pa_pris_och_boka_och_inte_pa_startsidan(
    html_sidor: dict[str, str],
) -> None:
    sidor = [STARTSIDAN, PRIS_OCH_BOKA]

    assert [sida for sida in sidor if PRISAVSNITTET.search(html_sidor[sida])] == [PRIS_OCH_BOKA]


def test_fr_022_startsidans_innehall_har_knappen_till_pris_och_boka(
    html_sidor: dict[str, str],
) -> None:
    """Knappen överst på sidan (navigation.knapp i ui.toml), inte bara den i sidhuvudet."""
    lankarna = LANK_TILL_PRIS_OCH_BOKA.findall(_huvudinnehall(html_sidor[STARTSIDAN]))

    assert "Räkna ut pris" in [som_text(lank) for lank in lankarna]
