"""CDK assertions för API:t: tabell, gränser, header-policy och behörigheter (T054, T177).

Kontrollerar T053: DynamoDB-tabellen enligt data-model §6, gränsen för hela API:t (research R7),
att CloudFront skickar besökarens IP-adress och den hemliga headern till API:t, och att
API-Lambdan bara får de rättigheter på tabellen som data-model §6 anger.
"""

from typing import Any

from aws_cdk.assertions import Match, Template

from djpiggvar.ingangar import lambda_api
from stackar.api_stack import URSPRUNGSHEMLIGHET
from stackar.site_stack import URSPRUNGSHEADER


def _api_beteendets_origin(site: Template) -> dict[str, Any]:
    """Originen som CloudFront-beteendet /api/* skickar anropen till."""
    (distribution,) = site.find_resources("AWS::CloudFront::Distribution").values()
    konfiguration = distribution["Properties"]["DistributionConfig"]
    (beteende,) = konfiguration["CacheBehaviors"]
    (origin,) = [o for o in konfiguration["Origins"] if o["Id"] == beteende["TargetOriginId"]]
    return dict(origin)


def test_tabellen_har_pk_on_demand_och_ttl(mallar: dict[str, Template]) -> None:
    mallar["api"].has_resource_properties(
        "AWS::DynamoDB::Table",
        {
            "TableName": "djpiggvar",
            "KeySchema": [{"AttributeName": "pk", "KeyType": "HASH"}],
            "BillingMode": "PAY_PER_REQUEST",
            "TimeToLiveSpecification": {"AttributeName": "radera_efter", "Enabled": True},
        },
    )


def test_tabellen_finns_kvar_om_stacken_tas_bort(mallar: dict[str, Template]) -> None:
    mallar["api"].has_resource(
        "AWS::DynamoDB::Table", {"DeletionPolicy": "Retain", "UpdateReplacePolicy": "Retain"}
    )


def test_api_t_har_gransen_20_anrop_per_sekund(mallar: dict[str, Template]) -> None:
    mallar["api"].has_resource_properties(
        "AWS::ApiGatewayV2::Stage",
        {
            "StageName": "$default",
            "AutoDeploy": True,
            "DefaultRouteSettings": {"ThrottlingRateLimit": 20, "ThrottlingBurstLimit": 40},
        },
    )


def test_loggarna_sparas_30_dagar(mallar: dict[str, Template]) -> None:
    mallar["api"].has_resource_properties("AWS::Logs::LogGroup", {"RetentionInDays": 30})


def test_api_lambdan_har_1769_mb_minne(mallar: dict[str, Template]) -> None:
    """Ägarens beslut 2026-12-15 för kall start inom SC-001 (T186)."""
    mallar["api"].has_resource_properties(
        "AWS::Lambda::Function",
        {"Handler": "djpiggvar.ingangar.lambda_api.hantera", "MemorySize": 1769},
    )


def test_lambdan_far_tabellens_namn(mallar: dict[str, Template]) -> None:
    mallar["api"].has_resource_properties(
        "AWS::Lambda::Function",
        {
            "Environment": {
                "Variables": Match.object_like({"DJPIGGVAR_TABELL": {"Ref": Match.any_value()}})
            }
        },
    )


def test_api_lambdan_far_bara_put_get_och_update_pa_tabellen(
    mallar: dict[str, Template],
) -> None:
    policyer = mallar["api"].find_resources("AWS::IAM::Policy")
    satser = [
        sats
        for policy in policyer.values()
        for sats in policy["Properties"]["PolicyDocument"]["Statement"]
    ]
    dynamodb = [sats for sats in satser if "dynamodb" in str(sats["Action"])]
    assert len(dynamodb) == 1
    (sats,) = dynamodb
    assert sorted(sats["Action"]) == [
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "dynamodb:UpdateItem",
    ]
    # Bara tabellens ARN, inga index och inget "*".
    (resurs,) = sats["Resource"]
    assert resurs["Fn::GetAtt"][1] == "Arn"
    assert resurs["Fn::GetAtt"][0].startswith("Tabell")


def test_cloudfront_skickar_besokarens_adress_till_api_t(mallar: dict[str, Template]) -> None:
    mallar["site"].has_resource_properties(
        "AWS::CloudFront::OriginRequestPolicy",
        {
            "OriginRequestPolicyConfig": Match.object_like(
                {
                    "HeadersConfig": {
                        "HeaderBehavior": "whitelist",
                        "Headers": Match.any_value(),
                    },
                    "CookiesConfig": {"CookieBehavior": "none"},
                }
            )
        },
    )


def test_cloudfront_skickar_precis_de_headers_api_t_behover(mallar: dict[str, Template]) -> None:
    """Content-Type avgör formulär eller JSON, Accept avgör HTML eller JSON i svaret, och
    CloudFront-Viewer-Address ger IP-adressen för begränsningen. Host skickas inte vidare,
    eftersom API Gateway då svarar 403."""
    (policy,) = mallar["site"].find_resources("AWS::CloudFront::OriginRequestPolicy").values()
    headers = policy["Properties"]["OriginRequestPolicyConfig"]["HeadersConfig"]["Headers"]
    assert sorted(headers) == ["Accept", "CloudFront-Viewer-Address", "Content-Type"]


def test_us1_t177_cloudfront_skickar_den_hemliga_headern(mallar: dict[str, Template]) -> None:
    origin = _api_beteendets_origin(mallar["site"])
    namn = [header["HeaderName"] for header in origin["OriginCustomHeaders"]]
    assert namn == [URSPRUNGSHEADER]


def test_us1_t177_cloudfront_och_lambdan_anvander_samma_headernamn() -> None:
    """Namnet står i både infrastrukturen och Lambdan, som inte kan importera varandra."""
    assert URSPRUNGSHEADER == lambda_api.URSPRUNGSHEADER


def test_us1_t177_lambdan_och_cloudfront_laser_samma_ssm_parameter(
    mallar: dict[str, Template],
) -> None:
    for stack in ("api", "site"):
        parametrar = mallar[stack].to_json()["Parameters"]
        assert any(p.get("Default") == URSPRUNGSHEMLIGHET for p in parametrar.values()), stack
    mallar["api"].has_resource_properties(
        "AWS::Lambda::Function",
        {
            "Environment": {
                "Variables": Match.object_like({"DJPIGGVAR_URSPRUNG": {"Ref": Match.any_value()}})
            }
        },
    )
