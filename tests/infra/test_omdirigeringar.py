"""Omdirigeringarna i CloudFront för DJ-sidor som har försvunnit (T113, US4-7, research R21).

Varje steg har en CloudFront KeyValueStore som funktionen "Omskrivning" läser. En adress som
finns som nyckel i storen besvaras med 301 till `/om-oss/`. OIDC-rollen får skriva i stegens
store och inget annat i KeyValueStore (research R21, ändringen 2026-12-26 punkt 3).
"""

import json
from typing import Any

import pytest
from aws_cdk.assertions import Template

SAJTER = ["site", "test_site"]
STACKARNA = ["DjPiggvarSite", "DjPiggvarTestSite"]
KVS_ATGARD = "cloudfront-keyvaluestore:"


def _resurser(mall: Template, typ: str) -> dict[str, dict[str, Any]]:
    return dict(mall.find_resources(typ))


def _storens_id(mall: Template) -> str:
    (logiskt_id,) = _resurser(mall, "AWS::CloudFront::KeyValueStore")
    return logiskt_id


def _omskrivningen(mall: Template) -> dict[str, Any]:
    funktioner = _resurser(mall, "AWS::CloudFront::Function")
    (funktion,) = [f for namn, f in funktioner.items() if namn.startswith("Omskrivning")]
    return dict(funktion["Properties"])


def _kopplade_stores(funktion: dict[str, Any]) -> list[Any]:
    kopplingar = funktion["FunctionConfig"].get("KeyValueStoreAssociations", [])
    return [koppling["KeyValueStoreARN"] for koppling in kopplingar]


def _som_lista(varde: Any) -> list[Any]:
    return varde if isinstance(varde, list) else [varde]


def _rollens_kvs_satser(mall: Template) -> list[dict[str, Any]]:
    """Satserna i driftstackens policyer med åtgärder i KeyValueStore."""
    satser = [
        sats
        for policy in _resurser(mall, "AWS::IAM::Policy").values()
        for sats in policy["Properties"]["PolicyDocument"]["Statement"]
    ]
    return [s for s in satser if any(a.startswith(KVS_ATGARD) for a in _som_lista(s["Action"]))]


def _importerar_fran(resurs: Any, stack: str) -> bool:
    """Resursen bygger på ett värde som exporteras från stacken, till exempel storens ARN."""
    return f'"Fn::ImportValue": "{stack}:' in json.dumps(resurs)


def _fran_ett_steg(resurs: Any) -> bool:
    return any(_importerar_fran(resurs, stack) for stack in STACKARNA)


@pytest.mark.parametrize("sajt", SAJTER)
def test_steget_har_en_keyvaluestore_for_omdirigeringarna(
    mallar: dict[str, Template], sajt: str
) -> None:
    mallar[sajt].resource_count_is("AWS::CloudFront::KeyValueStore", 1)


@pytest.mark.parametrize("sajt", SAJTER)
def test_omskrivningen_laser_stegets_keyvaluestore(mallar: dict[str, Template], sajt: str) -> None:
    mall = mallar[sajt]

    assert _kopplade_stores(_omskrivningen(mall)) == [{"Fn::GetAtt": [_storens_id(mall), "Arn"]}]


@pytest.mark.scenario("001", "us4_s7")
@pytest.mark.parametrize("sajt", SAJTER)
def test_us4_s7_omskrivningen_svarar_301_till_om_oss(
    mallar: dict[str, Template], sajt: str
) -> None:
    kod = json.dumps(_omskrivningen(mallar[sajt])["FunctionCode"])

    assert "301" in kod
    assert "/om-oss/" in kod


@pytest.mark.parametrize("stack", STACKARNA)
def test_oidc_rollen_far_skriva_i_stegets_keyvaluestore(
    mallar: dict[str, Template], stack: str
) -> None:
    satser = _rollens_kvs_satser(mallar["drift"])
    resurser = [resurs for sats in satser for resurs in _som_lista(sats["Resource"])]

    assert [resurs for resurs in resurser if _importerar_fran(resurs, stack)] != []


def test_oidc_rollen_far_bara_skriva_i_stegens_keyvaluestore(
    mallar: dict[str, Template],
) -> None:
    """Ingen sats med åtgärder i KeyValueStore gäller alla resurser (`*`)."""
    satser = _rollens_kvs_satser(mallar["drift"])
    resurser = [resurs for sats in satser for resurs in _som_lista(sats["Resource"])]

    assert satser != [], "OIDC-rollen har ingen rätt i KeyValueStore"
    assert [resurs for resurs in resurser if not _fran_ett_steg(resurs)] == []
