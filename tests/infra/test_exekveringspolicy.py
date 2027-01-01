"""Exekveringspolicyn och boundaryn för driftsättningen (T310, research R53 punkt 1, 2 och 4).

CloudFormation driftsätter med CDK:s exekveringsroll, som bara får de tjänster som stackarna
använder (`infra/policyer/exekvering.json`). Rollen får skapa och ändra roller bara med
boundaryn `djpiggvar-cdk-grans` (`infra/policyer/grans.json`), och får inte ta bort en
boundary eller ändra de två policyerna. Annars skulle rätten att skapa roller ge alla andra
rättigheter.

Tabellen TJANSTERNA säger vilken tjänst i IAM varje namnrymd i CloudFormation hör till. En ny
tjänst i en stack fäller testet här, i stället för driftsättningen (punkt 4). Saknas
namnrymden i tabellen fäller testet också, och då läggs den till här.

Tabellen räknar hela namnrymden `AWS::IAM` som tillåten när någon åtgärd i `iam` är tillåten,
till exempel `iam:Get*`, så ett eget test kräver att varje resurstyp i IAM i syntesen är
`AWS::IAM::Role` eller `AWS::IAM::Policy` (agentgranskningen av PR #172).
"""

import fnmatch
import json
from pathlib import Path
from typing import Any

import pytest
from aws_cdk.assertions import Template

REPO = Path(__file__).resolve().parents[2]
POLICYERNA = REPO / "infra" / "policyer"
GRANSENS_NAMN = "djpiggvar-cdk-grans"

# Namnrymden i CloudFormation och tjänstens prefix i IAM.
TJANSTERNA = {
    "AWS::ApiGatewayV2": "apigateway",
    "AWS::CloudFront": "cloudfront",
    "AWS::CloudWatch": "cloudwatch",
    "AWS::DynamoDB": "dynamodb",
    "AWS::Events": "events",
    "AWS::IAM": "iam",
    "AWS::Lambda": "lambda",
    "AWS::Logs": "logs",
    "AWS::Route53": "route53",
    "AWS::S3": "s3",
    "AWS::SES": "ses",
    "AWS::SNS": "sns",
    "AWS::SQS": "sqs",
}
# CDK:s metadata är ingen resurs i AWS och kräver ingen tjänst.
UNDANTAGNA_TYPER = {"AWS::CDK::Metadata"}
# En egen resurs (`Custom::`) körs av en Lambda-funktion.
EGNA_RESURSERS_TJANST = "lambda"

# Åtgärderna som skapar eller ändrar roller, och som kräver boundaryn.
ROLLATGARDERNA = [
    "iam:CreateRole",
    "iam:PutRolePolicy",
    "iam:AttachRolePolicy",
    "iam:DetachRolePolicy",
    "iam:DeleteRolePolicy",
    "iam:PutRolePermissionsBoundary",
]
# Åtgärderna som skapar versioner av, tar bort eller ändrar en policy.
POLICYATGARDERNA = [
    "iam:CreatePolicyVersion",
    "iam:DeletePolicy",
    "iam:DeletePolicyVersion",
    "iam:SetDefaultPolicyVersion",
]
# Åtgärderna som skapar roller eller policyer, och som boundaryn inte får tillåta.
SKAPANDE_ATGARDER = [
    "iam:CreateRole",
    "iam:PutRolePolicy",
    "iam:AttachRolePolicy",
    "iam:PutRolePermissionsBoundary",
    "iam:CreatePolicy",
    "iam:CreatePolicyVersion",
]
# Åtgärderna som skapar zonen och dess poster (T420, research R62 punkt 2).
ZONATGARDERNA = [
    "route53:CreateHostedZone",
    "route53:GetHostedZone",
    "route53:ChangeResourceRecordSets",
    "route53:GetChange",
]
# Åtgärderna som skapar, ändrar och tar bort trafikvaktens schema (T456, research R63
# *Behörigheter*). Appen har en tagg på alla resurser, så schemat taggas också.
SCHEMATS_ATGARDER = [
    "events:PutRule",
    "events:DescribeRule",
    "events:DeleteRule",
    "events:PutTargets",
    "events:RemoveTargets",
    "events:TagResource",
]
STACKARNA = ["api", "site", "test_api", "test_site", "drift", "doman"]
TILLATNA_IAM_TYPER = {"AWS::IAM::Role", "AWS::IAM::Policy"}


def _policyn(namn: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((POLICYERNA / namn).read_text(encoding="utf-8"))
    return data


def _som_lista(varde: Any) -> list[str]:
    return [varde] if isinstance(varde, str) else list(varde)


def _satserna(policy: dict[str, Any], effekt: str) -> list[dict[str, Any]]:
    return [sats for sats in policy["Statement"] if sats["Effect"] == effekt]


def _galler(sats: dict[str, Any], atgard: str) -> bool:
    """Om satsens `Action` omfattar åtgärden, med jokertecken som i IAM."""
    monstren = _som_lista(sats.get("Action", []))
    return any(fnmatch.fnmatchcase(atgard.lower(), monster.lower()) for monster in monstren)


def _ar_gransens_arn(arn: str) -> bool:
    return arn.startswith("arn:aws:iam::") and arn.endswith(f":policy/{GRANSENS_NAMN}")


def _villkorets_boundaryer(sats: dict[str, Any]) -> list[str]:
    """Värdena för `iam:PermissionsBoundary` i satsens villkor om likhet."""
    villkor = sats.get("Condition", {})
    return [
        arn
        for operator in ("StringEquals", "ArnEquals")
        for arn in _som_lista(villkor.get(operator, {}).get("iam:PermissionsBoundary", []))
    ]


def _kraver_boundaryn(sats: dict[str, Any]) -> bool:
    boundaryerna = _villkorets_boundaryer(sats)
    return bool(boundaryerna) and all(_ar_gransens_arn(arn) for arn in boundaryerna)


def _skyddar_bada_policyerna(sats: dict[str, Any]) -> bool:
    """Satsen gäller alla resurser, eller boundaryn och en policy till."""
    resurserna = _som_lista(sats.get("Resource", []))
    policyerna = [arn for arn in resurserna if ":policy/" in arn]
    har_gransen = any(_ar_gransens_arn(arn) for arn in policyerna)
    return "*" in resurserna or (har_gransen and len(policyerna) >= 2)


def _tjansten(typ: str) -> str | None:
    """Tjänstens prefix i IAM för resurstypen, eller None för en undantagen typ."""
    if typ in UNDANTAGNA_TYPER:
        return None
    if typ.startswith("Custom::"):
        return EGNA_RESURSERS_TJANST
    namnrymd = "::".join(typ.split("::")[:2])
    return TJANSTERNA.get(namnrymd, f"okänd namnrymd {namnrymd}, lägg till den i TJANSTERNA")


def _tjansterna_i_mallen(mall: dict[str, Any]) -> set[str]:
    typerna = {resurs["Type"] for resurs in mall["Resources"].values()}
    return {tjanst for tjanst in map(_tjansten, typerna) if tjanst is not None}


def _tillatna_tjanster() -> set[str]:
    satserna = _satserna(_policyn("exekvering.json"), "Allow")
    return {
        atgard.split(":")[0].lower()
        for sats in satserna
        for atgard in _som_lista(sats.get("Action", []))
    }


# --- Formen -----------------------------------------------------------------------------


@pytest.mark.parametrize("fil", ["exekvering.json", "grans.json"])
def test_policyn_ar_ett_policydokument_for_iam(fil: str) -> None:
    policy = _policyn(fil)

    assert policy["Version"] == "2012-10-17"
    assert policy["Statement"]
    assert {sats["Effect"] for sats in policy["Statement"]} <= {"Allow", "Deny"}


@pytest.mark.parametrize("fil", ["exekvering.json", "grans.json"])
def test_policyn_tillater_med_uppraknade_atgarder(fil: str) -> None:
    """En `Allow` med `NotAction` skulle tillåta allt som inte räknas upp."""
    for sats in _satserna(_policyn(fil), "Allow"):
        assert "Action" in sats, sats
        assert "NotAction" not in sats, sats


# --- Tjänsterna -------------------------------------------------------------------------


def test_exekveringspolicyn_tillater_inte_alla_atgarder() -> None:
    for sats in _satserna(_policyn("exekvering.json"), "Allow"):
        assert "*" not in _som_lista(sats["Action"]), sats


@pytest.mark.parametrize("stack", STACKARNA)
def test_exekveringspolicyn_tillater_varje_tjanst_i_stacken(
    mallar: dict[str, Template], stack: str
) -> None:
    saknas = _tjansterna_i_mallen(mallar[stack].to_json()) - _tillatna_tjanster()

    assert saknas == set()


def test_exekveringspolicyn_tillater_varje_tjanst_i_appen(
    mallar_fran_appen: dict[str, dict[str, Any]],
) -> None:
    """Mallarna från infra/app.py har också det som appen lägger till, som trafikvakten (T456)."""
    tjansterna = {
        tjanst for mall in mallar_fran_appen.values() for tjanst in _tjansterna_i_mallen(mall)
    }

    assert tjansterna - _tillatna_tjanster() == set()


def _tillatna_atgarder_i_route53() -> list[str]:
    """Varje tillåten åtgärd i Route 53, också i syskontjänster som `route53domains`."""
    return [
        atgard
        for sats in _satserna(_policyn("exekvering.json"), "Allow")
        for atgard in _som_lista(sats["Action"])
        if atgard.lower().startswith("route53")
    ]


@pytest.mark.parametrize("atgard", ZONATGARDERNA)
def test_exekveringspolicyn_tillater_att_zonen_och_posterna_skapas(atgard: str) -> None:
    satserna = _satserna(_policyn("exekvering.json"), "Allow")

    assert [sats for sats in satserna if _galler(sats, atgard)], f"{atgard} tillåts inte"


def test_exekveringspolicyn_raknar_upp_atgarderna_i_route53() -> None:
    """Domänen är registrerad hos Loopia, så `route53domains` behövs inte."""
    atgarderna = _tillatna_atgarder_i_route53()

    assert {atgard.split(":")[0].lower() for atgard in atgarderna} == {"route53"}
    assert [atgard for atgard in atgarderna if "*" in atgard] == []


@pytest.mark.parametrize("atgard", SCHEMATS_ATGARDER)
def test_exekveringspolicyn_tillater_att_trafikvaktens_schema_skapas(atgard: str) -> None:
    satserna = _satserna(_policyn("exekvering.json"), "Allow")

    assert [sats for sats in satserna if _galler(sats, atgard)], f"{atgard} tillåts inte"


def test_exekveringspolicyn_raknar_upp_atgarderna_i_eventbridge() -> None:
    """Policyn får bara det som CloudFormation behöver för schemat (research R63)."""
    atgarderna = [
        atgard
        for sats in _satserna(_policyn("exekvering.json"), "Allow")
        for atgard in _som_lista(sats["Action"])
        if atgard.lower().startswith("events:")
    ]

    assert atgarderna
    assert [atgard for atgard in atgarderna if "*" in atgard] == []


def _iam_typerna(mall: Template) -> set[str]:
    typerna = {resurs["Type"] for resurs in mall.to_json()["Resources"].values()}
    return {typ for typ in typerna if typ.startswith("AWS::IAM::")}


@pytest.mark.parametrize("stack", STACKARNA)
def test_stacken_har_bara_roller_och_policyer_i_iam(
    mallar: dict[str, Template], stack: str
) -> None:
    assert _iam_typerna(mallar[stack]) - TILLATNA_IAM_TYPER == set()


# --- Rollerna och boundaryn -------------------------------------------------------------


@pytest.mark.parametrize("atgard", ROLLATGARDERNA)
def test_exekveringsrollen_far_andra_roller_bara_med_boundaryn(atgard: str) -> None:
    satserna = [
        sats for sats in _satserna(_policyn("exekvering.json"), "Allow") if _galler(sats, atgard)
    ]

    assert satserna, f"exekveringspolicyn tillåter inte {atgard}"
    assert [sats for sats in satserna if not _kraver_boundaryn(sats)] == []


def test_exekveringsrollen_far_inte_ta_bort_en_boundary() -> None:
    nekande = [
        sats
        for sats in _satserna(_policyn("exekvering.json"), "Deny")
        if _galler(sats, "iam:DeleteRolePermissionsBoundary") and "Condition" not in sats
    ]

    assert nekande


@pytest.mark.parametrize("atgard", POLICYATGARDERNA)
def test_exekveringsrollen_far_inte_andra_de_tva_policyerna(atgard: str) -> None:
    nekande = [
        sats
        for sats in _satserna(_policyn("exekvering.json"), "Deny")
        if _galler(sats, atgard) and _skyddar_bada_policyerna(sats)
    ]

    assert nekande


@pytest.mark.parametrize("atgard", SKAPANDE_ATGARDER)
def test_boundaryn_tillater_inte_att_skapa_roller_eller_policyer(atgard: str) -> None:
    tillatande = [
        sats for sats in _satserna(_policyn("grans.json"), "Allow") if _galler(sats, atgard)
    ]

    assert tillatande == []
