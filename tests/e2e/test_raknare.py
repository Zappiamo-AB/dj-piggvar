"""Varje e2e-test får egna räknare för begränsningarna (fixturen `raknare` i conftest.py).

Den lokala servern lever under hela körningen. Testet körs två gånger med samma IP-adress och
gör ett anrop till servern varje gång. Räknaren ska ha det enda anropet båda gångerna: delade
räknarna testerna skulle den andra gången se två anrop, och använde servern andra räknare
skulle den inte se något.
"""

import urllib.error
import urllib.request
from datetime import UTC, datetime

import pytest

from djpiggvar.gemensamt.adaptrar.minne_begransning import MinnesBegransning
from djpiggvar.gemensamt.tillampning.begransning import Regel, inom_gransen

pytestmark = pytest.mark.e2e

IP = "198.51.100.7"
HOGST_TVA_ANROP = Regel("pris_ip_timme", 2, "timme")
"""Samma räknare som servern använder för prisförslag, men med gränsen två anrop."""


def _fraga_om_pris(bas_url: str) -> None:
    """Ett anrop till prisförslaget. Svaret spelar ingen roll, bara att servern räknar det."""
    forfragan = urllib.request.Request(
        f"{bas_url}/api/prisforslag",
        data=b"{}",
        headers={"content-type": "application/json", "cloudfront-viewer-address": f"{IP}:4711"},
        method="POST",
    )
    try:
        urllib.request.urlopen(forfragan, timeout=10).close()
    except urllib.error.HTTPError as fel:
        fel.close()


def _raknaren_har_ett_anrop(raknare: MinnesBegransning) -> bool:
    """Räknar två anrop till. Med ett anrop före blir det två (inom gränsen) och sedan tre."""
    nu = datetime.now(UTC)
    andra = inom_gransen(raknare, HOGST_TVA_ANROP, IP, nu)
    tredje = inom_gransen(raknare, HOGST_TVA_ANROP, IP, nu)
    return andra and not tredje


@pytest.mark.parametrize("varv", ["forsta", "andra"])
def test_varje_test_far_egna_raknare(varv: str, raknare: MinnesBegransning, bas_url: str) -> None:
    del varv
    _fraga_om_pris(bas_url)
    assert _raknaren_har_ett_anrop(raknare)
