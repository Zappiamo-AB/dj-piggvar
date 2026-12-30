"""Röktester som gäller både test och produktion (quickstart.md §9, T150).

Testerna skickar ingen bokningsförfrågan. /llms.txt och /sitemap.xml läggs till med US3.
"""

import json
from datetime import date, timedelta

import pytest

from sajt import Sajt


@pytest.mark.parametrize("sokvag", ["/", "/pris-och-boka/"])
def test_sidorna_svarar_200_over_https(sajt: Sajt, sokvag: str) -> None:
    assert sajt.adress.startswith("https://")
    svar = sajt.hamta(sokvag)
    assert svar.status == 200
    assert svar.huvuden.get_content_type() == "text/html"


@pytest.mark.scenario("001", "us1_s1")
def test_us1_s1_prisforslaget_via_api_t(sajt: Sajt) -> None:
    """US1-1: 3 timmar, inga tillval, Linköping ger 4 000 kr inklusive moms."""
    svar = sajt.skicka_json(
        "/api/prisforslag",
        {
            "eventtyp": "privatfest",
            "datum": (date.today() + timedelta(days=60)).isoformat(),
            "starttid": "20:00",
            "timmar": 3,
            "postnummer": "582 22",
            "tillval": [],
        },
    )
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
