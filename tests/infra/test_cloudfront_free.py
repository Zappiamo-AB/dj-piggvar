"""Det som CloudFronts plan Free tillåter i sajtstackarna (T446, US7, research R63).

Free saknar KeyValueStore och egna policyer för svarshuvuden och för anrop till origin. Därför har
alla beteenden AWS färdiga policyer. Planen tillåter högst 5 beteenden.
"""

import json
from pathlib import Path

import pytest
from aws_cdk.assertions import Template
from cloudfrontfunktioner import API_T, beteenden

GRANSEN = Path(__file__).resolve().parents[2] / "infra" / "policyer" / "grans.json"
SAJTER = ["site", "test_site"]
SECURITY_HEADERS_POLICY = "67f7725c-6f97-4210-82d7-5512b31e9d03"
"""Id:t för AWS policy `SecurityHeadersPolicy`."""
ALL_VIEWER_EXCEPT_HOST_HEADER = "b689b0a8-53d0-40ab-baf2-68738e2966ac"
"""Id:t för AWS policy `AllViewerExceptHostHeader`. API Gateway svarar 403 om Host skickas med."""
AWS_CACHEPOLICYER = {
    "658327ea-f89d-4fab-a63d-7e88639e58f6",  # CachingOptimized
    "4135ea2d-6df8-44a3-9df3-4b5a84be39ad",  # CachingDisabled
}


@pytest.mark.parametrize("sajt", SAJTER)
@pytest.mark.parametrize(
    "typ",
    [
        "AWS::CloudFront::KeyValueStore",
        "AWS::CloudFront::ResponseHeadersPolicy",
        "AWS::CloudFront::OriginRequestPolicy",
    ],
)
def test_sajtstacken_har_inget_som_planen_free_saknar(
    mallar: dict[str, Template], sajt: str, typ: str
) -> None:
    mallar[sajt].resource_count_is(typ, 0)


@pytest.mark.parametrize("stack", [*SAJTER, "drift"])
def test_ci_rollen_har_ingen_ratt_i_keyvaluestore(mallar: dict[str, Template], stack: str) -> None:
    """Driftsättningen skriver omdirigeringarna i bucketen i stället."""
    policyer = mallar[stack].find_resources("AWS::IAM::Policy")

    assert "cloudfront-keyvaluestore:" not in json.dumps(policyer)


def test_boundaryn_tillater_inget_i_keyvaluestore() -> None:
    """Ingen roll i appen använder en store längre (T451)."""
    assert "cloudfront-keyvaluestore:" not in GRANSEN.read_text(encoding="utf-8")


@pytest.mark.parametrize("sajt", SAJTER)
def test_distributionen_har_hogst_5_beteenden(mallar: dict[str, Template], sajt: str) -> None:
    """Standardbeteendet räknas med."""
    assert len(beteenden(mallar[sajt])) <= 5


@pytest.mark.scenario("001", "us7_s2")
@pytest.mark.parametrize("sajt", SAJTER)
def test_us7_s2_alla_beteenden_har_aws_policy_for_sakerhetshuvuden(
    mallar: dict[str, Template], sajt: str
) -> None:
    """Den ger 404-sidan dess huvuden, eftersom funktionen på svaret inte körs vid ett fel."""
    alla = beteenden(mallar[sajt])
    policyer = {sokvag: b.get("ResponseHeadersPolicyId") for sokvag, b in alla.items()}

    assert policyer == dict.fromkeys(alla, SECURITY_HEADERS_POLICY)


@pytest.mark.parametrize("sajt", SAJTER)
def test_alla_beteenden_har_en_av_aws_cachepolicyer(mallar: dict[str, Template], sajt: str) -> None:
    policyer = {b["CachePolicyId"] for b in beteenden(mallar[sajt]).values()}

    assert policyer <= AWS_CACHEPOLICYER


@pytest.mark.parametrize("sajt", SAJTER)
def test_api_t_far_besokarens_headers_utom_host(mallar: dict[str, Template], sajt: str) -> None:
    """AWS policy skickar vidare headern med besökarens IP-adress (US7-3)."""
    api_t = beteenden(mallar[sajt])[API_T]

    assert api_t["OriginRequestPolicyId"] == ALL_VIEWER_EXCEPT_HOST_HEADER
