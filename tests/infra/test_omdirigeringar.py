"""Omdirigeringarna i CloudFront för DJ-sidor som har försvunnit (T113, US4-7, research R21).

Varje steg har en CloudFront KeyValueStore som funktionen "Omskrivning" läser. En adress som
finns som nyckel i storen besvaras med 301 till `/om-oss/`. Varje sajtstack ger själv CI-rollen
rätten att läsa och skriva i sin egen store och inget annat i KeyValueStore (research R21,
ändringen 2026-12-26 punkt 3). Driftstacken nämner inte storen, eftersom den driftsätts före
sajtstackarna och en export från dem då inte finns vid den första driftsättningen.
"""

import json
import re
from typing import Any

import pytest
from aws_cdk.assertions import Template

SAJTER = ["site", "test_site"]
KVS_ATGARD = "cloudfront-keyvaluestore:"
KVS_ATGARDER = {
    "cloudfront-keyvaluestore:DescribeKeyValueStore",
    "cloudfront-keyvaluestore:ListKeys",
    "cloudfront-keyvaluestore:UpdateKeys",
}
CI_ROLLEN = "djpiggvar-github-driftsattning"
STACKARNAS_NAMN = {"site": "DjPiggvarSite", "test_site": "DjPiggvarTestSite"}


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


def _ar_kvs_sats(sats: dict[str, Any]) -> bool:
    return any(atgard.startswith(KVS_ATGARD) for atgard in _som_lista(sats["Action"]))


def _kvs_satser(policy: dict[str, Any]) -> list[dict[str, Any]]:
    """Satserna i policyn med åtgärder i KeyValueStore."""
    return [s for s in policy["Properties"]["PolicyDocument"]["Statement"] if _ar_kvs_sats(s)]


def _kvs_policyn(mall: Template) -> dict[str, Any]:
    """Den enda policyn i sajtstacken med åtgärder i KeyValueStore."""
    policyer = _resurser(mall, "AWS::IAM::Policy").values()
    (policy,) = [policy for policy in policyer if _kvs_satser(policy)]
    return policy


def _policynamnet(mall: Template) -> Any:
    return _kvs_policyn(mall)["Properties"]["PolicyName"]


def _atgarderna(satser: list[dict[str, Any]]) -> set[str]:
    return {atgard for sats in satser for atgard in _som_lista(sats["Action"])}


def _resurserna(satser: list[dict[str, Any]]) -> list[Any]:
    return [resurs for sats in satser for resurs in _som_lista(sats["Resource"])]


def _importer_om_omdirigeringar(mall: Template) -> list[str]:
    """Värdena som mallen importerar från en annan stack och som rör omdirigeringarna."""
    return re.findall(r'"Fn::ImportValue": "[^"]*Omdirigeringar[^"]*"', json.dumps(mall.to_json()))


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


@pytest.mark.parametrize("sajt", SAJTER)
def test_ci_rollen_far_lasa_och_skriva_i_stegets_keyvaluestore(
    mallar: dict[str, Template], sajt: str
) -> None:
    satser = _kvs_satser(_kvs_policyn(mallar[sajt]))

    assert _atgarderna(satser) == KVS_ATGARDER


@pytest.mark.parametrize("sajt", SAJTER)
def test_ci_rollen_far_bara_skriva_i_stegets_egen_keyvaluestore(
    mallar: dict[str, Template], sajt: str
) -> None:
    """Research R21, ändringen 2026-12-26 punkt 3: rätten gäller bara stegets store."""
    mall = mallar[sajt]
    satser = _kvs_satser(_kvs_policyn(mall))

    assert _resurserna(satser) == [{"Fn::GetAtt": [_storens_id(mall), "Arn"]}]


@pytest.mark.parametrize("sajt", SAJTER)
def test_ratten_i_keyvaluestore_ar_kopplad_till_ci_rollen(
    mallar: dict[str, Template], sajt: str
) -> None:
    roller = _kvs_policyn(mallar[sajt])["Properties"]["Roles"]

    assert roller == [CI_ROLLEN]


def test_policyn_for_omdirigeringarna_har_olika_namn_i_sajtstackarna(
    mallar: dict[str, Template],
) -> None:
    """T373: samma namn i båda stegen fick driftsättningen av produktionen att avbrytas."""
    assert _policynamnet(mallar["site"]) != _policynamnet(mallar["test_site"])


@pytest.mark.parametrize("sajt", SAJTER)
def test_policyn_for_omdirigeringarna_har_stackens_namn(
    mallar: dict[str, Template], sajt: str
) -> None:
    """T373: CI-rollen har policyn från båda sajtstackarna, så namnet säger vilken stack."""
    assert STACKARNAS_NAMN[sajt] in _policynamnet(mallar[sajt])


def test_driften_ger_ingen_ratt_i_keyvaluestore(mallar: dict[str, Template]) -> None:
    """Sajtstacken ger själv rätten, så att driften inte beror på att sajten finns först."""
    assert KVS_ATGARD not in json.dumps(mallar["drift"].to_json())


def test_driften_importerar_inget_om_omdirigeringarna(mallar: dict[str, Template]) -> None:
    assert _importer_om_omdirigeringar(mallar["drift"]) == []
