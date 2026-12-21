"""CDK assertions för API:t: tabell, gränser, header-policy och behörigheter (T054, T177, T077).

Kontrollerar T053: DynamoDB-tabellen enligt data-model §6, gränsen för hela API:t (research R7),
att CloudFront skickar besökarens IP-adress och den hemliga headern till API:t, och att
API-Lambdan bara får de rättigheter på tabellen som data-model §6 anger.

Kontrollerar T077: strömmen, mejl-Lambdan, omförsöken, kön för misslyckade utskick, larmet
och mejl-Lambdans rättigheter enligt data-model §6 och research R6.

Kontrollerar T256 och T261: mejl-Lambdan får `ses:SendEmail` och `ses:SendRawEmail` på
identiteten för SES-domänen i infra/cdk.json, men bara från företagets adress i
config/foretag.toml.
"""

import json
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from aws_cdk.assertions import Match, Template

from djpiggvar.ingangar import lambda_api
from stackar.api_stack import URSPRUNGSHEMLIGHET
from stackar.site_stack import URSPRUNGSHEADER

Satser = Callable[[Template, str], list[dict[str, Any]]]
API_HANTERARE = "djpiggvar.ingangar.lambda_api.hantera"
MEJLHANTERARE = "djpiggvar.ingangar.lambda_utskick.hantera"
STROMMENS_LASRATTIGHETER = ("dynamodb:GetRecords", "dynamodb:GetShardIterator")
# Namnet på DriftStacks larmämne, som larmet når med ett ARN (test_grundstackar.py).
LARMAMNE = "djpiggvar-larm"
PROJEKTROT = Path(__file__).resolve().parents[2]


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
    mallar: dict[str, Template], satser_for_funktion: Satser
) -> None:
    satser = satser_for_funktion(mallar["api"], API_HANTERARE)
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


# T077: strömmen, mejl-Lambdan, kön för misslyckade utskick och larmet (data-model §6, R6).

STEGEN = pytest.mark.parametrize("stack", ["api", "test_api"])


def _som_lista(varde: Any) -> list[Any]:
    """En policy har en eller flera åtgärder och resurser, som en sträng eller en lista."""
    return varde if isinstance(varde, list) else [varde]


def _ensam_resurs(mall: Template, typ: str) -> tuple[str, dict[str, Any]]:
    """Det logiska id:t och egenskaperna för den enda resursen av en typ i mallen."""
    ((logiskt_id, resurs),) = mall.find_resources(typ).items()
    return logiskt_id, dict(resurs.get("Properties", {}))


def _tabellen(mall: Template) -> str:
    return _ensam_resurs(mall, "AWS::DynamoDB::Table")[0]


def _kon(mall: Template) -> str:
    return _ensam_resurs(mall, "AWS::SQS::Queue")[0]


def _kopplingen(mall: Template) -> dict[str, Any]:
    """Event source mapping från strömmen till mejl-Lambdan."""
    return _ensam_resurs(mall, "AWS::Lambda::EventSourceMapping")[1]


def _larmet(mall: Template) -> dict[str, Any]:
    """Larmet på kön för misslyckade utskick. Stacken har också larmet för taket (T311)."""
    (resurs,) = mall.find_resources(
        "AWS::CloudWatch::Alarm", {"Properties": {"Namespace": "AWS/SQS"}}
    ).values()
    return dict(resurs["Properties"])


def _atgarder_pa(satser: list[dict[str, Any]], resurs: dict[str, Any]) -> list[str]:
    """Alla åtgärder som satserna ger på en viss resurs, sorterade."""
    return sorted(
        atgard
        for sats in satser
        if resurs in _som_lista(sats["Resource"])
        for atgard in _som_lista(sats["Action"])
    )


def _satser_med_tjanst(satser: list[dict[str, Any]], tjanst: str) -> list[dict[str, Any]]:
    return [sats for sats in satser if f"{tjanst}:" in json.dumps(sats["Action"])]


def _strommens_filter(mall: Template) -> list[dict[str, Any]]:
    filter_ = _kopplingen(mall)["FilterCriteria"]["Filters"]
    return [json.loads(f["Pattern"]) for f in filter_]


def _arn_text(arn: Any) -> str:
    """Ett ARN som text. CDK skriver det som en Fn::Join, där partitionen är en referens."""
    if isinstance(arn, str):
        return arn
    delar = arn["Fn::Join"][1]
    return "".join(del_ if isinstance(del_, str) else "<ref>" for del_ in delar)


def _pk_villkoret(monster: dict[str, Any]) -> Any:
    """Villkoret på pk, som strömmen kan filtrera på i nyckeln eller i den nya posten."""
    post = monster["dynamodb"].get("Keys") or monster["dynamodb"].get("NewImage")
    return post["pk"]


@STEGEN
def test_t077_tabellen_har_en_strom_med_nya_poster(mallar: dict[str, Template], stack: str) -> None:
    mallar[stack].has_resource_properties(
        "AWS::DynamoDB::Table", {"StreamSpecification": {"StreamViewType": "NEW_IMAGE"}}
    )


@STEGEN
def test_t077_mejl_lambdan_far_tabellens_namn(mallar: dict[str, Template], stack: str) -> None:
    mallar[stack].has_resource_properties(
        "AWS::Lambda::Function",
        {
            "Handler": MEJLHANTERARE,
            "Environment": {
                "Variables": Match.object_like(
                    {"DJPIGGVAR_TABELL": {"Ref": _tabellen(mallar[stack])}}
                )
            },
        },
    )


@STEGEN
def test_t077_strommen_startar_mejl_lambdan(mallar: dict[str, Template], stack: str) -> None:
    mall = mallar[stack]
    ((mejl_lambda, _),) = mall.find_resources(
        "AWS::Lambda::Function", {"Properties": {"Handler": MEJLHANTERARE}}
    ).items()
    koppling = _kopplingen(mall)
    assert koppling["FunctionName"] == {"Ref": mejl_lambda}
    assert koppling["EventSourceArn"] == {"Fn::GetAtt": [_tabellen(mall), "StreamArn"]}


@STEGEN
def test_t077_strommen_tar_bara_nya_forfragningar(mallar: dict[str, Template], stack: str) -> None:
    (monster,) = _strommens_filter(mallar[stack])
    assert monster["eventName"] == ["INSERT"]
    assert _pk_villkoret(monster) == {"S": [{"prefix": "FORFRAGAN#"}]}


@STEGEN
def test_t077_strommen_gor_om_10_ganger_i_hogst_6_timmar_och_delar_batchen(
    mallar: dict[str, Template], stack: str
) -> None:
    koppling = _kopplingen(mallar[stack])
    assert koppling["MaximumRetryAttempts"] == 10
    assert koppling["MaximumRecordAgeInSeconds"] == 6 * 60 * 60
    assert koppling["BisectBatchOnFunctionError"] is True


@STEGEN
def test_t077_misslyckade_utskick_hamnar_i_kon(mallar: dict[str, Template], stack: str) -> None:
    mall = mallar[stack]
    mal = _kopplingen(mall)["DestinationConfig"]["OnFailure"]["Destination"]
    assert mal == {"Fn::GetAtt": [_kon(mall), "Arn"]}


@STEGEN
def test_t077_larmet_galler_nar_kon_inte_ar_tom(mallar: dict[str, Template], stack: str) -> None:
    mall = mallar[stack]
    larm = _larmet(mall)
    assert (larm["Namespace"], larm["MetricName"]) == (
        "AWS/SQS",
        "ApproximateNumberOfMessagesVisible",
    )
    assert larm["Dimensions"] == [
        {"Name": "QueueName", "Value": {"Fn::GetAtt": [_kon(mall), "QueueName"]}}
    ]
    assert (larm["ComparisonOperator"], larm["Threshold"]) in [
        ("GreaterThanThreshold", 0),
        ("GreaterThanOrEqualToThreshold", 1),
    ]


@STEGEN
def test_t077_larmet_skickar_till_larmamnet(mallar: dict[str, Template], stack: str) -> None:
    (atgard,) = _larmet(mallar[stack])["AlarmActions"]
    assert _arn_text(atgard).endswith(f":sns:eu-north-1:111111111111:{LARMAMNE}")


@STEGEN
def test_t077_mejl_lambdan_far_bara_get_och_update_pa_tabellen(
    mallar: dict[str, Template], stack: str, satser_for_funktion: Satser
) -> None:
    mall = mallar[stack]
    satser = satser_for_funktion(mall, MEJLHANTERARE)
    tabellen = {"Fn::GetAtt": [_tabellen(mall), "Arn"]}
    assert _atgarder_pa(satser, tabellen) == ["dynamodb:GetItem", "dynamodb:UpdateItem"]


@STEGEN
def test_t077_mejl_lambdan_far_lasa_strommen(
    mallar: dict[str, Template], stack: str, satser_for_funktion: Satser
) -> None:
    mall = mallar[stack]
    satser = satser_for_funktion(mall, MEJLHANTERARE)
    strommen = {"Fn::GetAtt": [_tabellen(mall), "StreamArn"]}
    assert set(STROMMENS_LASRATTIGHETER) <= set(_atgarder_pa(satser, strommen))


def _mejl_lambdans_ses_sats(mall: Template, satser_for_funktion: Satser) -> dict[str, Any]:
    (sats,) = _satser_med_tjanst(satser_for_funktion(mall, MEJLHANTERARE), "ses")
    return sats


def _foretagets_epost() -> str:
    """Företagets adress i config/foretag.toml, som mejlen skickas från."""
    foretag = PROJEKTROT / "config" / "foretag.toml"
    return str(tomllib.loads(foretag.read_text(encoding="utf-8"))["epost"])


@STEGEN
def test_t261_mejl_lambdan_far_skicka_raa_mejl(
    mallar: dict[str, Template], stack: str, satser_for_funktion: Satser
) -> None:
    """SES v2 SendEmail med rått innehåll prövas också mot ses:SendRawEmail."""
    sats = _mejl_lambdans_ses_sats(mallar[stack], satser_for_funktion)
    assert sorted(_som_lista(sats["Action"])) == ["ses:SendEmail", "ses:SendRawEmail"]


@STEGEN
def test_t261_mejl_lambdan_far_bara_skicka_fran_ses_domanens_identitet(
    mallar: dict[str, Template], stack: str, satser_for_funktion: Satser, ses_doman: str
) -> None:
    """Identiteten för ses_doman i infra/cdk.json, inte identity/* som i T256."""
    sats = _mejl_lambdans_ses_sats(mallar[stack], satser_for_funktion)
    (resurs,) = _som_lista(sats["Resource"])
    assert _arn_text(resurs).endswith(f":ses:eu-north-1:111111111111:identity/{ses_doman}")


@STEGEN
def test_t256_mejl_lambdan_far_bara_skicka_fran_foretagets_adress(
    mallar: dict[str, Template], stack: str, satser_for_funktion: Satser
) -> None:
    sats = _mejl_lambdans_ses_sats(mallar[stack], satser_for_funktion)
    avsandare = sats["Condition"]["StringEquals"]["ses:FromAddress"]
    assert _som_lista(avsandare) == [_foretagets_epost()]


@STEGEN
def test_t077_mejl_lambdan_far_lagga_i_kon(
    mallar: dict[str, Template], stack: str, satser_for_funktion: Satser
) -> None:
    mall = mallar[stack]
    satser = satser_for_funktion(mall, MEJLHANTERARE)
    kon = {"Fn::GetAtt": [_kon(mall), "Arn"]}
    assert "sqs:SendMessage" in _atgarder_pa(satser, kon)


def test_t077_api_lambdan_far_inte_skicka_mejl(
    mallar: dict[str, Template], satser_for_funktion: Satser
) -> None:
    satser = satser_for_funktion(mallar["api"], API_HANTERARE)
    assert _satser_med_tjanst(satser, "ses") == []
