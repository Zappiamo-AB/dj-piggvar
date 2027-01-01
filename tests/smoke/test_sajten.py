"""Röktester som gäller både test och produktion (quickstart.md §9, T150).

Testerna skickar ingen bokningsförfrågan. /llms.txt och /sitemap.xml läggs till med US3.
"""

import json

import pytest

from sajt import Sajt, Svar, grundpaketet_i_linkoping

INNEHALLSPOLICYN = (
    "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; form-action 'self'; "
    "base-uri 'self'; object-src 'none'"
)
"""Ordagrant ur contracts/sajt.md, Säkerhetshuvuden."""


@pytest.mark.parametrize("sokvag", ["/", "/pris-och-boka/"])
def test_sidorna_svarar_200_over_https(sajt: Sajt, sokvag: str) -> None:
    assert sajt.adress.startswith("https://")
    svar = sajt.hamta(sokvag)
    assert svar.status == 200
    assert svar.huvuden.get_content_type() == "text/html"


@pytest.mark.scenario("001", "us1_s1")
def test_us1_s1_prisforslaget_via_api_t(sajt: Sajt) -> None:
    """US1-1: 3 timmar, inga tillval, Linköping ger 4 000 kr inklusive moms."""
    svar = sajt.skicka_json("/api/prisforslag", grundpaketet_i_linkoping())
    assert svar.status == 200
    assert json.loads(svar.text)["summa_inkl_moms"] == 4000


@pytest.mark.scenario("001", "us6_s1")
def test_us6_s1_sidan_visas_fran_adressen(sajt: Sajt) -> None:
    """Körs efter driftsättningen också mot https://djpiggvar.se (T425)."""
    svar = sajt.hamta_utan_att_folja("/pris-och-boka/")
    assert svar.status == 200
    assert svar.huvuden.get_content_type() == "text/html"


@pytest.mark.scenario("001", "us6_s1")
def test_us6_s1_http_leder_till_https(sajt: Sajt) -> None:
    svar = sajt.hamta_over_http("/pris-och-boka/")
    assert svar.status == 301
    assert svar.huvuden["Location"] == f"{sajt.adress}/pris-och-boka/"


def _har_sakerhetshuvudena(svar: Svar) -> None:
    """De två huvuden som skiljer sajtens egna från AWS policy `SecurityHeadersPolicy`."""
    assert svar.huvuden["Content-Security-Policy"] == INNEHALLSPOLICYN
    assert svar.huvuden["X-Frame-Options"] == "DENY"


@pytest.mark.scenario("001", "us7_s2")
def test_us7_s2_sidan_har_sakerhetshuvudena(sajt: Sajt) -> None:
    svar = sajt.hamta("/")
    assert svar.status == 200
    _har_sakerhetshuvudena(svar)


@pytest.mark.scenario("001", "us7_s2")
def test_us7_s2_svaret_fran_api_t_har_sakerhetshuvudena(sajt: Sajt) -> None:
    svar = sajt.skicka_json("/api/prisforslag", grundpaketet_i_linkoping())
    assert svar.status == 200
    _har_sakerhetshuvudena(svar)


def test_listan_over_omdirigeringarna_ar_inte_publik(sajt: Sajt) -> None:
    """Listan ligger i sajtens bucket, men CloudFront får inte läsa den (research R63)."""
    assert sajt.hamta("/omdirigeringar.json").status == 404
