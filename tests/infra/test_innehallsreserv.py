"""Innehållsreservens bucket i DriftStack (T409, FR-029, research R61 punkt 5).

Bucketen har det senast fungerande innehållet från Sanity, med nyckeln
`<miljö>/sanity-svaret.json`. Den är privat, och bara driftsättningsrollen får läsa, lista och
skriva där. Rollen får inte ta bort. Bucketen har ingen versionshantering, så att en borttagen DJ
försvinner ur reserven vid nästa publicering. Rättigheten att läsa stackens utdata prövas i
`test_grundstackar.py`, och rollens boundary i `test_grans.py`.
"""

import json
from fnmatch import fnmatch
from typing import Any

import pytest
from aws_cdk.assertions import Template

DRIFTSATTNINGSROLLEN = "djpiggvar-github-driftsattning"
UTDATAN = "InnehallsreservBucketNamn"
NYCKLARNA = ["test/sanity-svaret.json", "produktion/sanity-svaret.json"]

Data = dict[str, Any]


@pytest.fixture
def drift(mallar: dict[str, Template]) -> Template:
    return mallar["drift"]


def _bucketen(mall: Template) -> tuple[str, Data]:
    """Det logiska id:t och resursen för bucketen som stackens utdata pekar på."""
    utdata = mall.find_outputs(UTDATAN)
    assert list(utdata) == [UTDATAN], f"DriftStack saknar utdatat {UTDATAN}"
    logiskt_id = str(utdata[UTDATAN]["Value"]["Ref"])
    return logiskt_id, dict(mall.find_resources("AWS::S3::Bucket")[logiskt_id])


def _som_lista(varde: Any) -> list[Any]:
    """CDK skriver ett ensamt värde utan lista."""
    return varde if isinstance(varde, list) else [varde]


def _policyerna_for(mall: Template, roll: str) -> list[Data]:
    return [
        policy["Properties"]["PolicyDocument"]
        for policy in mall.find_resources("AWS::IAM::Policy").values()
        if {"Ref": roll} in policy["Properties"]["Roles"]
    ]


def _namnger_bucketen(mall: Template, sats: Data) -> bool:
    return _bucketen(mall)[0] in json.dumps(sats["Resource"])


def _rollens_satser(mall: Template, roll: str) -> list[Data]:
    """Rollens satser om reservens bucket."""
    alla = [sats for policy in _policyerna_for(mall, roll) for sats in policy["Statement"]]
    return [sats for sats in alla if _namnger_bucketen(mall, sats)]


def _driftsattningsrollen(mall: Template) -> str:
    (roll,) = mall.find_resources(
        "AWS::IAM::Role", {"Properties": {"RoleName": DRIFTSATTNINGSROLLEN}}
    )
    return str(roll)


def _driftsattningsrollens_satser(mall: Template) -> list[Data]:
    satserna = _rollens_satser(mall, _driftsattningsrollen(mall))
    assert satserna, "driftsättningsrollen har ingen rätt i reservens bucket"
    return satserna


def _monstret(mall: Template, resurs: Any) -> str:
    """Resursen som ett mönster för nyckeln: `*` för alla objekt, och tomt för bucketen själv."""
    arn = {"Fn::GetAtt": [_bucketen(mall)[0], "Arn"]}
    if resurs == arn:
        return ""
    borjan, *resten = resurs["Fn::Join"][1]
    assert borjan == arn, resurs
    return "".join(resten).removeprefix("/")


def _far(mall: Template, atgard: str, nyckel: str) -> bool:
    """Om driftsättningsrollen får göra åtgärden med nyckeln, eller bucketen vid tom nyckel."""
    return any(
        fnmatch(atgard, monster) and fnmatch(nyckel, _monstret(mall, resurs))
        for sats in _driftsattningsrollens_satser(mall)
        for monster in _som_lista(sats["Action"])
        for resurs in _som_lista(sats["Resource"])
    )


def _bucketpolicyns_satser(mall: Template) -> list[Data]:
    bucket = {"Ref": _bucketen(mall)[0]}
    return [
        sats
        for policy in mall.find_resources("AWS::S3::BucketPolicy").values()
        if policy["Properties"]["Bucket"] == bucket
        for sats in policy["Properties"]["PolicyDocument"]["Statement"]
    ]


# --- Bucketen ---


def test_reservens_bucket_ar_stangd_for_publik_atkomst(drift: Template) -> None:
    assert _bucketen(drift)[1]["Properties"]["PublicAccessBlockConfiguration"] == {
        "BlockPublicAcls": True,
        "BlockPublicPolicy": True,
        "IgnorePublicAcls": True,
        "RestrictPublicBuckets": True,
    }


def test_reservens_bucket_har_ingen_versionshantering(drift: Template) -> None:
    assert "VersioningConfiguration" not in _bucketen(drift)[1]["Properties"]


def test_reservens_bucketpolicy_ger_ingen_nagon_ratt(drift: Template) -> None:
    _bucketen(drift)

    assert [sats for sats in _bucketpolicyns_satser(drift) if sats["Effect"] != "Deny"] == []


# --- Driftsättningsrollen ---


@pytest.mark.parametrize("nyckel", NYCKLARNA)
@pytest.mark.parametrize("atgard", ["s3:GetObject", "s3:PutObject"])
def test_driftsattningsrollen_far_lasa_och_skriva_reserven(
    atgard: str, nyckel: str, drift: Template
) -> None:
    assert _far(drift, atgard, nyckel)


def test_driftsattningsrollen_far_lista_reservens_bucket(drift: Template) -> None:
    """Annars svarar S3 med 403 i stället för 404 när filen saknas."""
    assert _far(drift, "s3:ListBucket", "")


@pytest.mark.parametrize("nyckel", NYCKLARNA)
def test_driftsattningsrollen_far_inte_ta_bort_reserven(nyckel: str, drift: Template) -> None:
    assert _driftsattningsrollens_satser(drift)
    assert not _far(drift, "s3:DeleteObject", nyckel)


def test_ingen_annan_roll_har_ratt_i_reservens_bucket(drift: Template) -> None:
    rollerna = set(drift.find_resources("AWS::IAM::Role")) - {_driftsattningsrollen(drift)}

    assert [roll for roll in rollerna if _rollens_satser(drift, roll)] == []
