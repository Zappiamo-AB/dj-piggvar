"""CDK assertions för teststeget (research R29, T148).

Teststeget har egna stackar, en egen tabell och adressen test.djpiggvar.zappiamo.se, och
stänger ute sökmotorer med X-Robots-Tag och robots.txt. Produktionen påverkas inte.
"""

from collections.abc import Callable
from pathlib import Path

import aws_cdk as cdk
import pytest
from aws_cdk.assertions import Match, Template

from stackar.steg import skapa_steg
from stackar.steg_installningar import Steg, steg_for_produktion, steg_for_test


def _robots_beteende() -> dict[str, object]:
    return Match.object_like({"PathPattern": "/robots.txt"})  # type: ignore[no-any-return]


@pytest.mark.parametrize(
    ("skapa", "api", "site"),
    [
        (steg_for_test, "DjPiggvarTestApi", "DjPiggvarTestSite"),
        (steg_for_produktion, "DjPiggvarApi", "DjPiggvarSite"),
    ],
)
def test_stegen_har_egna_stackar_och_produktionen_behaller_sina_namn(
    lambdapaket: Path, skapa: Callable[[str, str | None, str], Steg], api: str, site: str
) -> None:
    stackar = skapa_steg(cdk.App(), skapa("exempel.se", None, str(lambdapaket)), env=None)
    assert (stackar.api.stack_name, stackar.site.stack_name) == (api, site)


def test_teststeget_har_en_egen_tabell(mallar: dict[str, Template]) -> None:
    mallar["test_api"].has_resource_properties(
        "AWS::DynamoDB::Table", {"TableName": "djpiggvar-test"}
    )
    mallar["api"].has_resource_properties("AWS::DynamoDB::Table", {"TableName": "djpiggvar"})


def test_teststeget_har_testadressen_och_sitt_eget_certifikat(
    mallar: dict[str, Template],
) -> None:
    mallar["test_site"].has_resource_properties(
        "AWS::CloudFront::Distribution",
        {
            "DistributionConfig": Match.object_like(
                {
                    "Aliases": ["test.djpiggvar.zappiamo.se"],
                    "ViewerCertificate": Match.object_like(
                        {"AcmCertificateArn": Match.string_like_regexp("11111111-1111")}
                    ),
                }
            )
        },
    )


def test_teststeget_skickar_noindex_i_svarshuvudena(mallar: dict[str, Template]) -> None:
    mallar["test_site"].has_resource_properties(
        "AWS::CloudFront::ResponseHeadersPolicy",
        {
            "ResponseHeadersPolicyConfig": Match.object_like(
                {
                    "CustomHeadersConfig": {
                        "Items": [{"Header": "X-Robots-Tag", "Value": "noindex", "Override": True}]
                    }
                }
            )
        },
    )


def test_produktionen_skickar_inte_noindex(mallar: dict[str, Template]) -> None:
    (policy,) = mallar["site"].find_resources("AWS::CloudFront::ResponseHeadersPolicy").values()
    assert "CustomHeadersConfig" not in policy["Properties"]["ResponseHeadersPolicyConfig"]


def test_teststegets_robots_txt_stanger_ute_sokmotorer(mallar: dict[str, Template]) -> None:
    mallar["test_site"].has_resource_properties(
        "AWS::CloudFront::Distribution",
        {
            "DistributionConfig": Match.object_like(
                {"CacheBehaviors": Match.array_with([_robots_beteende()])}
            )
        },
    )
    mallar["test_site"].has_resource_properties(
        "AWS::CloudFront::Function",
        {"FunctionCode": Match.string_like_regexp(r"User-agent: \*\\nDisallow: /")},
    )


def test_produktionen_har_ingen_egen_robots_txt_i_cloudfront(mallar: dict[str, Template]) -> None:
    (distribution,) = mallar["site"].find_resources("AWS::CloudFront::Distribution").values()
    beteenden = distribution["Properties"]["DistributionConfig"]["CacheBehaviors"]
    assert [b["PathPattern"] for b in beteenden] == ["/api/*"]
    mallar["site"].resource_count_is("AWS::CloudFront::Function", 1)


def test_teststeget_har_en_origin_access_control(mallar: dict[str, Template]) -> None:
    mallar["test_site"].resource_count_is("AWS::CloudFront::OriginAccessControl", 1)
