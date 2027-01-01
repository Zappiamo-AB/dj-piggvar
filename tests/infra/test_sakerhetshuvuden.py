"""Säkerhetshuvudena på sidorna och filerna (US7-2, research R63, contracts/sajt.md).

Funktionen på svaret sätter dem. API-Lambdan sätter dem själv på svaren från `/api/*`, och det
prövas i tests/integration/. Sidan för en adress som inte finns har bara huvudena i AWS policy
`SecurityHeadersPolicy`, som alla beteenden har (test_cloudfront_free.py).
"""

import pytest
from aws_cdk.assertions import Template
from cloudfrontfunktioner import sidans_svar

SAJTER = ["site", "test_site"]
KONTRAKTETS_HUVUDEN = {
    "strict-transport-security": "max-age=31536000; includeSubDomains",
    "content-security-policy": (
        "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; "
        "form-action 'self'; base-uri 'self'; object-src 'none'"
    ),
    "x-content-type-options": "nosniff",
    "referrer-policy": "strict-origin-when-cross-origin",
    "x-frame-options": "DENY",
}
"""Värdena i contracts/sajt.md, avsnittet Säkerhetshuvuden. T129 lägger till `frame-src`."""


@pytest.mark.scenario("001", "us7_s2")
@pytest.mark.parametrize("sajt", SAJTER)
@pytest.mark.parametrize(
    ("namn", "varde"), KONTRAKTETS_HUVUDEN.items(), ids=KONTRAKTETS_HUVUDEN.keys()
)
def test_us7_s2_en_sida_har_kontraktets_sakerhetshuvuden(
    mallar: dict[str, Template], sajt: str, namn: str, varde: str
) -> None:
    svar = sidans_svar(mallar[sajt], {"content-type": "text/html"})

    assert svar["headers"].get(namn) == {"value": varde}
