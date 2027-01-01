"""Omdirigeringarna för DJ-sidor som har försvunnit (T113, US4-7, research R21).

Bygget jämför den nya sitemapen med den driftsatta, som `deploy.yml` hämtar till
`build/driftsatt-sitemap.xml` (research R21, ändringen 2026-12-26). En DJ-sida som fanns i den
driftsatta men inte i den nya får en omdirigering till Om oss. Omdirigeringarna läggs bara
till: en befintlig tas bort bara när samma slug publiceras igen. Nycklarna i listan
`omdirigeringar.json` är adressens sökväg, till exempel `/dj/stig/` (research R63).
"""

import pytest

from djpiggvar.ingangar.sokvagar import BAS_URL
from djpiggvar.webbplats.tillampning import omdirigeringar

STIG = "/dj/stig/"
TURE = "/dj/ture-exempel/"
GAMMAL = "/dj/gammal-dj/"


def _sitemap(*sokvagar: str) -> str:
    """En sitemap med adresserna, som den bygget skriver (contracts/sajt.md)."""
    rader = [
        f"  <url><loc>{BAS_URL}{sokvag}</loc><lastmod>2026-12-26</lastmod></url>"
        for sokvag in sokvagar
    ]
    return "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
            *rader,
            "</urlset>",
        ]
    )


@pytest.mark.scenario("001", "us4_s7")
def test_us4_s7_en_forsvunnen_dj_sida_far_en_omdirigering() -> None:
    andring = omdirigeringar.omdirigeringar(
        befintliga=frozenset(), foregaende=_sitemap("/", STIG, TURE), ny=_sitemap("/", STIG)
    )

    assert andring.lagg_till == frozenset({TURE})
    assert andring.ta_bort == frozenset()


def test_en_kvarvarande_dj_sida_far_ingen_omdirigering() -> None:
    andring = omdirigeringar.omdirigeringar(
        befintliga=frozenset(), foregaende=_sitemap(STIG), ny=_sitemap(STIG)
    )

    assert andring.lagg_till == frozenset()


def test_bara_dj_sidor_far_omdirigeringar() -> None:
    """En annan sida som försvinner leds inte till Om oss."""
    andring = omdirigeringar.omdirigeringar(
        befintliga=frozenset(), foregaende=_sitemap("/", "/klubb/", STIG), ny=_sitemap("/", STIG)
    )

    assert andring.lagg_till == frozenset()


def test_en_befintlig_omdirigering_ligger_kvar() -> None:
    """Omdirigeringarna läggs bara till (research R21 punkt 2)."""
    andring = omdirigeringar.omdirigeringar(
        befintliga=frozenset({GAMMAL}), foregaende=_sitemap(STIG), ny=_sitemap(STIG)
    )

    assert andring.ta_bort == frozenset()


def test_en_omdirigering_tas_bort_nar_samma_slug_publiceras_igen() -> None:
    andring = omdirigeringar.omdirigeringar(
        befintliga=frozenset({GAMMAL, TURE}), foregaende=_sitemap(STIG), ny=_sitemap(STIG, TURE)
    )

    assert andring.ta_bort == frozenset({TURE})
    assert andring.lagg_till == frozenset()


def test_utan_driftsatt_sitemap_laggs_inget_till() -> None:
    """Vid den första driftsättningen, eller när hämtningen misslyckades, finns ingen fil."""
    andring = omdirigeringar.omdirigeringar(
        befintliga=frozenset(), foregaende=None, ny=_sitemap(STIG)
    )

    assert andring.lagg_till == frozenset()


def test_utan_driftsatt_sitemap_tas_en_aterpublicerad_slug_bort() -> None:
    andring = omdirigeringar.omdirigeringar(
        befintliga=frozenset({TURE}), foregaende=None, ny=_sitemap(TURE)
    )

    assert andring.ta_bort == frozenset({TURE})


def test_bytet_av_adress_ger_bara_den_forsvunna_dj_sidan_en_omdirigering() -> None:
    """Vid bytet har den driftsatta sitemapen den gamla adressen och den nya har den nya (T426)."""
    foregaende = _sitemap(STIG, TURE).replace(BAS_URL, "https://djpiggvar.zappiamo.se")
    ny = _sitemap(STIG).replace(BAS_URL, "https://djpiggvar.se")

    andring = omdirigeringar.omdirigeringar(befintliga=frozenset(), foregaende=foregaende, ny=ny)

    assert andring.lagg_till == frozenset({TURE})
    assert andring.ta_bort == frozenset()


def test_nyckeln_ar_sokvagen_utan_vard() -> None:
    """Nyckeln är adressens sökväg, så värden i sitemapen ändrar den inte."""
    foregaende = _sitemap(STIG).replace(BAS_URL, "https://test.djpiggvar.zappiamo.se")

    andring = omdirigeringar.omdirigeringar(
        befintliga=frozenset(), foregaende=foregaende, ny=_sitemap()
    )

    assert andring.lagg_till == frozenset({STIG})
