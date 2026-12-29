"""Bucketen och rollen för säkerhetskopiorna av innehållet (T117, research R24).

Ägarens beslut 2026-12-29 (R24, *Ändring 2026-12-29*): rollen `djpiggvar-sakerhetskopia` litar
bara på jobb i GitHub-miljön `sakerhetskopia` och får bara lägga till filer i kopiornas bucket.
Den kan inte läsa, lista, ta bort eller skriva över. En kopia blir en gammal version efter 90
dagar och tas bort 1 dag senare. Rollens boundary och namn prövas för alla roller i
`test_grans.py`.
"""

import json
from typing import Any

import pytest
from aws_cdk.assertions import Template

ROLLENS_NAMN = "djpiggvar-sakerhetskopia"
DRIFTSATTNINGSROLLEN = "djpiggvar-github-driftsattning"
GITHUB_OIDC = "token.actions.githubusercontent.com"
MILJON_I_REPOT = "repo:Zappiamo-AB@368043067/dj-piggvar@1493283400:environment:sakerhetskopia"

Data = dict[str, Any]


@pytest.fixture
def drift(mallar: dict[str, Template]) -> Template:
    return mallar["drift"]


def _bucketen(mall: Template) -> tuple[str, Data]:
    """Det logiska id:t och resursen för kopiornas bucket, den med versionshantering.
    Innehållsreservens bucket har ingen (T409, test_innehallsreserv.py)."""
    alla = mall.find_resources("AWS::S3::Bucket").items()
    bucketar = [(id_, b) for id_, b in alla if "VersioningConfiguration" in b["Properties"]]
    assert len(bucketar) == 1, f"DriftStack ska ha en bucket för kopiorna: {bucketar}"
    return bucketar[0]


def _rollen(mall: Template, namn: str) -> tuple[str, Data]:
    roller = mall.find_resources("AWS::IAM::Role", {"Properties": {"RoleName": namn}})
    assert len(roller) == 1, f"DriftStack ska ha en roll med namnet {namn}"
    return next(iter(roller.items()))


def _tilliten(mall: Template, namn: str) -> Data:
    """Den enda satsen om vem som får använda rollen."""
    (satsen,) = _rollen(mall, namn)[1]["Properties"]["AssumeRolePolicyDocument"]["Statement"]
    return dict(satsen)


def _policyerna(mall: Template, namn: str) -> list[Data]:
    """Rollens inbäddade policyer och de som är egna resurser."""
    logiskt_id, roll = _rollen(mall, namn)
    egna = [
        policy["Properties"]
        for policy in mall.find_resources("AWS::IAM::Policy").values()
        if {"Ref": logiskt_id} in policy["Properties"].get("Roles", [])
    ]
    return [*roll["Properties"].get("Policies", []), *egna]


def _satserna(mall: Template, namn: str) -> list[Data]:
    return [
        sats for policy in _policyerna(mall, namn) for sats in policy["PolicyDocument"]["Statement"]
    ]


def _bucketpolicyns_satser(mall: Template) -> list[Data]:
    bucket = {"Ref": _bucketen(mall)[0]}
    return [
        sats
        for policy in mall.find_resources("AWS::S3::BucketPolicy").values()
        if policy["Properties"]["Bucket"] == bucket
        for sats in policy["Properties"]["PolicyDocument"]["Statement"]
    ]


def _bucketens_arn(mall: Template) -> Data:
    return {"Fn::GetAtt": [_bucketen(mall)[0], "Arn"]}


def _objektens_arn(mall: Template) -> Data:
    return {"Fn::Join": ["", [_bucketens_arn(mall), "/*"]]}


def _som_lista(varde: Any) -> list[Any]:
    """CDK skriver ett ensamt värde utan lista."""
    return varde if isinstance(varde, list) else [varde]


# --- Bucketen ---------------------------------------------------------------------------------


def test_kopiornas_bucket_ar_stangd_for_publik_atkomst(drift: Template) -> None:
    assert _bucketen(drift)[1]["Properties"]["PublicAccessBlockConfiguration"] == {
        "BlockPublicAcls": True,
        "BlockPublicPolicy": True,
        "IgnorePublicAcls": True,
        "RestrictPublicBuckets": True,
    }


def test_kopiornas_bucket_ar_krypterad(drift: Template) -> None:
    """S3:s egen nyckel, som sajtens bucket. Rollen har ingen rätt till en nyckel i KMS."""
    kryptering = _bucketen(drift)[1]["Properties"]["BucketEncryption"]
    (regeln,) = kryptering["ServerSideEncryptionConfiguration"]

    assert regeln["ServerSideEncryptionByDefault"]["SSEAlgorithm"] == "AES256"


def test_kopiornas_bucket_kraver_https(drift: Template) -> None:
    utan_https = {"Bool": {"aws:SecureTransport": "false"}}
    (satsen,) = [s for s in _bucketpolicyns_satser(drift) if s.get("Condition") == utan_https]

    assert (satsen["Effect"], satsen["Action"]) == ("Deny", "s3:*")
    assert satsen["Principal"] in ("*", {"AWS": "*"})
    assert satsen["Resource"] == [_bucketens_arn(drift), _objektens_arn(drift)]


def test_kopiornas_bucket_har_versionshantering(drift: Template) -> None:
    versionshantering = _bucketen(drift)[1]["Properties"]["VersioningConfiguration"]

    assert versionshantering == {"Status": "Enabled"}


@pytest.mark.parametrize("policyn", ["DeletionPolicy", "UpdateReplacePolicy"])
def test_kopiornas_bucket_behalls_nar_stacken_tas_bort(drift: Template, policyn: str) -> None:
    assert _bucketen(drift)[1][policyn] == "Retain"


def _galler_alla_kopior(regel: Data) -> bool:
    ratt_prefix = "production/".startswith(regel.get("Prefix", ""))
    return regel["Status"] == "Enabled" and "TagFilters" not in regel and ratt_prefix


def _livscykelns(mall: Template, falt: str) -> list[Any]:
    """Fältets värde i varje livscykelregel som är på och gäller alla kopior."""
    regler = _bucketen(mall)[1]["Properties"]["LifecycleConfiguration"]["Rules"]
    return [regel[falt] for regel in regler if falt in regel and _galler_alla_kopior(regel)]


def test_en_kopia_blir_en_gammal_version_efter_90_dagar(drift: Template) -> None:
    assert _livscykelns(drift, "ExpirationInDays") == [90]


def test_en_gammal_version_tas_bort_efter_1_dag(drift: Template) -> None:
    assert _livscykelns(drift, "NoncurrentVersionExpiration") == [{"NoncurrentDays": 1}]


# --- Rollen -----------------------------------------------------------------------------------


def test_rollen_litar_bara_pa_miljon_sakerhetskopia_i_repot_med_id(drift: Template) -> None:
    tilliten = _tilliten(drift, ROLLENS_NAMN)

    assert tilliten["Effect"] == "Allow"
    assert tilliten["Action"] == "sts:AssumeRoleWithWebIdentity"
    assert tilliten["Condition"] == {
        "StringEquals": {
            f"{GITHUB_OIDC}:aud": "sts.amazonaws.com",
            f"{GITHUB_OIDC}:sub": MILJON_I_REPOT,
        }
    }


def test_rollen_litar_pa_samma_oidc_leverantor_som_driftsattningsrollen(drift: Template) -> None:
    """IAM tillåter bara en leverantör per adress, så en till skulle fälla driftsättningen."""
    leverantoren = _tilliten(drift, ROLLENS_NAMN)["Principal"]

    assert leverantoren == _tilliten(drift, DRIFTSATTNINGSROLLEN)["Principal"]


def test_rollens_enda_ratt_ar_att_lagga_till_objekt_i_kopiornas_bucket(drift: Template) -> None:
    (satsen,) = _satserna(drift, ROLLENS_NAMN)

    assert satsen["Effect"] == "Allow"
    assert _som_lista(satsen["Action"]) == ["s3:PutObject"]
    assert _som_lista(satsen["Resource"]) == [_objektens_arn(drift)]
    assert "ManagedPolicyArns" not in _rollen(drift, ROLLENS_NAMN)[1]["Properties"]


def test_rollen_far_inte_skriva_over_en_kopia(drift: Template) -> None:
    """Villkoret kräver huvudet `If-None-Match`, så S3 nekar en nyckel som redan finns."""
    (satsen,) = _satserna(drift, ROLLENS_NAMN)

    assert satsen["Condition"] == {"Null": {"s3:if-none-match": "false"}}


# --- Driftsättningsrollen och bucketens policy ------------------------------------------------


def test_driftsattningsrollen_har_ingen_ratt_i_kopiornas_bucket(drift: Template) -> None:
    bucketen = _bucketen(drift)[0]
    satserna = _satserna(drift, DRIFTSATTNINGSROLLEN)
    resurserna = [resurs for sats in satserna for resurs in _som_lista(sats["Resource"])]

    assert resurserna
    assert [r for r in resurserna if r == "*" or bucketen in json.dumps(r)] == []


def test_kopiornas_bucketpolicy_ger_ingen_nagon_ratt(drift: Template) -> None:
    satserna = _bucketpolicyns_satser(drift)

    assert satserna
    assert [sats for sats in satserna if sats["Effect"] != "Deny"] == []


# --- Utdata -----------------------------------------------------------------------------------


def test_rollens_arn_visas_efter_driftsattningen(drift: Template) -> None:
    rollen = _rollen(drift, ROLLENS_NAMN)[0]

    drift.has_output("SakerhetskopiaRollArn", {"Value": {"Fn::GetAtt": [rollen, "Arn"]}})


def test_bucketens_namn_visas_efter_driftsattningen(drift: Template) -> None:
    drift.has_output("SakerhetskopiaBucketNamn", {"Value": {"Ref": _bucketen(drift)[0]}})
