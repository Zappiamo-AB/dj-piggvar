"""Namnen som sajten svarar på: distributionen, certifikatet och ALIAS-posterna (T424, R62).

Produktionen svarar på djpiggvar.se och www.djpiggvar.se. Den gamla adressen djpiggvar.zappiamo.se
är nedlagd (T451, FR-061, research R63, *Den gamla adressen*). ALIAS-posterna för de två namnen
ligger i sajtstacken, i zonen från `DjPiggvarDoman`.
Namnen, certifikatet och zonens id kommer ur infra/cdk.json, som i infra/app.py.
"""

import json
import re
from typing import Any

import pytest
from aws_cdk.assertions import Template

from djpiggvar.ingangar.sokvagar import BAS_URL

NAMNEN = ["djpiggvar.se", "www.djpiggvar.se"]
DEN_NEDLAGDA_ADRESSEN = "djpiggvar.zappiamo.se"
ALIAS_POSTERNA = [
    ("djpiggvar.se", "A"),
    ("djpiggvar.se", "AAAA"),
    ("www.djpiggvar.se", "A"),
    ("www.djpiggvar.se", "AAAA"),
]


def _distributionen(mall: Template) -> tuple[str, dict[str, Any]]:
    """Det logiska id:t och konfigurationen för stackens enda distribution."""
    ((logiskt_id, resurs),) = mall.find_resources("AWS::CloudFront::Distribution").items()
    return logiskt_id, resurs["Properties"]["DistributionConfig"]


def _namn_och_typ(post: dict[str, Any]) -> tuple[str, str]:
    """Route 53 godtar namn med och utan punkt sist. De betyder samma sak."""
    return post["Name"].removesuffix("."), post["Type"]


def _posterna(mall: Template) -> list[dict[str, Any]]:
    resurserna = mall.find_resources("AWS::Route53::RecordSet").values()
    return [resurs["Properties"] for resurs in resurserna]


# --- Distributionen ---------------------------------------------------------------------


def test_distributionen_svarar_bara_pa_de_tva_namnen(mallar: dict[str, Template]) -> None:
    _, konfiguration = _distributionen(mallar["site"])

    assert sorted(konfiguration["Aliases"]) == NAMNEN


def test_produktionens_sajtstack_namner_inte_den_nedlagda_adressen(
    mallar: dict[str, Template],
) -> None:
    assert DEN_NEDLAGDA_ADRESSEN not in json.dumps(mallar["site"].to_json())


def test_distributionen_har_certifikatet_i_cdk_json(
    mallar: dict[str, Template], kontext: dict[str, Any]
) -> None:
    _, konfiguration = _distributionen(mallar["site"])

    assert konfiguration["ViewerCertificate"]["AcmCertificateArn"] == kontext["certifikat_arn"]


def test_utan_certifikat_anvands_cloudfronts_egen_doman(
    mallar_utan_certifikat: dict[str, Template],
) -> None:
    _, konfiguration = _distributionen(mallar_utan_certifikat["site"])

    assert "Aliases" not in konfiguration


# --- Sajtens adress (T426) --------------------------------------------------------------


@pytest.mark.scenario("001", "us6_s4")
def test_us6_s4_basadressen_ar_djpiggvar_se() -> None:
    """Testerna läser `BAS_URL` ur koden, så värdet låses här."""
    assert BAS_URL == "https://djpiggvar.se"


@pytest.mark.scenario("001", "us6_s4")
def test_us6_s4_basadressen_ar_det_forsta_namnet_i_cdk_json(domaner: list[str]) -> None:
    """De övriga namnen i `domaner` leder till det första (test_omskrivningen.py)."""
    assert f"https://{domaner[0]}" == BAS_URL


# --- ALIAS-posterna ---------------------------------------------------------------------


def test_sajtstacken_har_bara_alias_poster_for_namnen_i_zonen(
    mallar: dict[str, Template],
) -> None:
    assert sorted(map(_namn_och_typ, _posterna(mallar["site"]))) == ALIAS_POSTERNA


@pytest.mark.parametrize(("namn", "typ"), ALIAS_POSTERNA)
def test_alias_posten_pekar_pa_distributionen(
    mallar: dict[str, Template], namn: str, typ: str
) -> None:
    distributionens_id, _ = _distributionen(mallar["site"])
    (posten,) = [p for p in _posterna(mallar["site"]) if _namn_och_typ(p) == (namn, typ)]

    assert posten["AliasTarget"]["DNSName"] == {"Fn::GetAtt": [distributionens_id, "DomainName"]}


@pytest.mark.parametrize(("namn", "typ"), ALIAS_POSTERNA)
def test_alias_posten_ligger_i_zonen_med_id_i_cdk_json(
    mallar: dict[str, Template], zon_id: str, namn: str, typ: str
) -> None:
    (posten,) = [p for p in _posterna(mallar["site"]) if _namn_och_typ(p) == (namn, typ)]

    assert posten["HostedZoneId"] == zon_id


def test_sajtstacken_importerar_inget_fran_domanstacken(mallar: dict[str, Template]) -> None:
    """Annars går ändringen inte att backa: DjPiggvarDoman driftsätts först, och CloudFormation
    nekar att en export tas bort medan den driftsatta sajtstacken använder den."""
    mallen = json.dumps(mallar["site"].to_json())
    importerna = re.findall(r'"Fn::ImportValue": "([^"]+)"', mallen)

    assert [namn for namn in importerna if namn.startswith("DjPiggvarDoman:")] == []


def test_utan_certifikat_skapas_inga_alias_poster(
    mallar_utan_certifikat: dict[str, Template],
) -> None:
    """Distributionen svarar inte på namnen då, så posterna skulle leda till ett fel."""
    assert _posterna(mallar_utan_certifikat["site"]) == []


def test_teststeget_far_inga_alias_poster(mallar: dict[str, Template]) -> None:
    """Testmiljön ligger kvar på test.djpiggvar.zappiamo.se, hos GoDaddy."""
    assert _posterna(mallar["test_site"]) == []
