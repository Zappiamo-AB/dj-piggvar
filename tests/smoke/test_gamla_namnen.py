"""Röktester av de gamla namnen, som bara gäller produktionen (US6-2, US6-3, T426, research R62).

De körs när --base-url är sajtens adress:
`uv run pytest tests/smoke --base-url https://djpiggvar.se`. Mot testmiljön hoppas de över.
Testerna skickar ingen bokningsförfrågan, bara prisförslag.
"""

import json

import pytest

from sajt import Sajt, grundpaketet_i_linkoping

pytestmark = pytest.mark.usefixtures("produktionen")

GAMLA_ADRESSERNA = ["https://www.djpiggvar.se", "https://djpiggvar.zappiamo.se"]
SIDAN_MED_FRAGESTRANG = (
    "/pris-och-boka/?eventtyp=brollop&datum=2027-06-12&starttid=21%3A30&timmar=5"
    "&postnummer=58222&tillval=baslada&tillval=toppar"
)
"""Formen på länken i bekräftelsemejlet (US2-11), med ett kodat kolon och två tillval."""


@pytest.mark.scenario("001", "us6_s2")
@pytest.mark.parametrize("adress", GAMLA_ADRESSERNA)
@pytest.mark.parametrize("sokvag", ["/om-oss/", SIDAN_MED_FRAGESTRANG], ids=["utan", "med"])
def test_us6_s2_det_gamla_namnet_leder_till_samma_sida(adress: str, sokvag: str) -> None:
    svar = Sajt(adress).hamta_utan_att_folja(sokvag)

    assert svar.status == 301
    assert svar.huvuden["Location"] == f"https://djpiggvar.se{sokvag}"


@pytest.mark.scenario("001", "us6_s3")
@pytest.mark.parametrize("adress", GAMLA_ADRESSERNA)
def test_us6_s3_stilmallen_svarar_pa_det_gamla_namnet(adress: str) -> None:
    """HTML-svaren från `/api/*` hämtar sina filer från samma namn."""
    svar = Sajt(adress).hamta_utan_att_folja("/css/bundle.css")

    assert svar.status == 200
    assert svar.huvuden.get_content_type() == "text/css"


@pytest.mark.scenario("001", "us6_s3")
@pytest.mark.parametrize("adress", GAMLA_ADRESSERNA)
def test_us6_s3_prisforslaget_fungerar_pa_det_gamla_namnet(adress: str) -> None:
    """US1-1: 3 timmar, inga tillval, Linköping ger 4 000 kr inklusive moms."""
    svar = Sajt(adress).skicka_json("/api/prisforslag", grundpaketet_i_linkoping())

    assert svar.status == 200
    assert json.loads(svar.text)["summa_inkl_moms"] == 4000
