"""Varje e2e-test får egna räknare för begränsningarna (fixturen `raknare` i conftest.py).

Den lokala servern lever under hela körningen. Testet körs en gång i Chromium och en gång i
Firefox, med samma IP-adress, och gör ett anrop till servern varje gång. Räknaren ska ha det
enda anropet båda gångerna: delade testerna räknarna skulle den andra gången se två anrop, och
använde servern andra räknare skulle den inte se något.
"""

from datetime import UTC, datetime

import pytest
from playwright.sync_api import Page

from djpiggvar.gemensamt.adaptrar.minne_begransning import MinnesBegransning
from djpiggvar.gemensamt.tillampning.begransning import Regel, inom_gransen

pytestmark = pytest.mark.e2e

IP = "198.51.100.7"
HOGST_TVA_ANROP = Regel("pris_ip_timme", 2, "timme")
"""Samma räknare som servern använder för prisförslag, men med gränsen två anrop."""


def _fraga_om_pris(page: Page, bas_url: str) -> None:
    """Ett anrop till prisförslaget. Svaret spelar ingen roll, bara att servern räknar det."""
    page.request.post(
        f"{bas_url}/api/prisforslag",
        data="{}",
        headers={"content-type": "application/json", "cloudfront-viewer-address": f"{IP}:4711"},
    )


def _raknaren_har_ett_anrop(raknare: MinnesBegransning) -> bool:
    """Räknar två anrop till. Med ett anrop före blir det två (inom gränsen) och sedan tre."""
    nu = datetime.now(UTC)
    andra = inom_gransen(raknare, HOGST_TVA_ANROP, IP, nu)
    tredje = inom_gransen(raknare, HOGST_TVA_ANROP, IP, nu)
    return andra and not tredje


def test_varje_test_far_egna_raknare(page: Page, raknare: MinnesBegransning, bas_url: str) -> None:
    _fraga_om_pris(page, bas_url)
    assert _raknaren_har_ett_anrop(raknare)
