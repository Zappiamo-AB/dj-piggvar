"""Namnen som sajten svarar på: distributionen, certifikatet och ALIAS-posterna (T424, R62).

Produktionen svarar på djpiggvar.se, www.djpiggvar.se och djpiggvar.zappiamo.se (punkt 1) med
ett certifikat för alla tre (punkt 7). ALIAS-posterna för namnen under djpiggvar.se ligger i
sajtstacken, i zonen från `DjPiggvarDoman`. Posten för djpiggvar.zappiamo.se ligger hos GoDaddy.
Namnen och certifikatet kommer ur infra/cdk.json, som i infra/app.py.
"""

import json
from typing import Any

import pytest
from aws_cdk.assertions import Template

NAMNEN = {"djpiggvar.se", "www.djpiggvar.se", "djpiggvar.zappiamo.se"}
# Certifikatet för de tre namnen (docs/drift.md §2, T433).
CERTIFIKATET = "arn:aws:acm:us-east-1:830393773877:certificate/ace43e21-3c9b-4f42-a6cf-3e159c7709c5"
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


def test_distributionen_svarar_pa_de_tre_namnen(mallar: dict[str, Template]) -> None:
    _, konfiguration = _distributionen(mallar["site"])

    assert sorted(konfiguration["Aliases"]) == sorted(NAMNEN)


def test_distributionen_har_certifikatet_for_de_tre_namnen(mallar: dict[str, Template]) -> None:
    _, konfiguration = _distributionen(mallar["site"])

    assert konfiguration["ViewerCertificate"]["AcmCertificateArn"] == CERTIFIKATET


def test_utan_certifikat_anvands_cloudfronts_egen_doman(
    mallar_utan_certifikat: dict[str, Template],
) -> None:
    _, konfiguration = _distributionen(mallar_utan_certifikat["site"])

    assert "Aliases" not in konfiguration


# --- ALIAS-posterna ---------------------------------------------------------------------


def test_sajtstacken_har_bara_alias_poster_for_namnen_i_zonen(
    mallar: dict[str, Template],
) -> None:
    """djpiggvar.zappiamo.se ligger inte i zonen, så det namnet får ingen post här."""
    assert sorted(map(_namn_och_typ, _posterna(mallar["site"]))) == ALIAS_POSTERNA


@pytest.mark.parametrize(("namn", "typ"), ALIAS_POSTERNA)
def test_alias_posten_pekar_pa_distributionen(
    mallar: dict[str, Template], namn: str, typ: str
) -> None:
    distributionens_id, _ = _distributionen(mallar["site"])
    (posten,) = [p for p in _posterna(mallar["site"]) if _namn_och_typ(p) == (namn, typ)]

    assert posten["AliasTarget"]["DNSName"] == {"Fn::GetAtt": [distributionens_id, "DomainName"]}


def test_alias_posterna_ligger_i_zonen_fran_domanstacken(mallar: dict[str, Template]) -> None:
    (zonens_id,) = mallar["doman"].find_resources("AWS::Route53::HostedZone")
    exporterna = [
        utdata["Export"]["Name"]
        for utdata in mallar["doman"].find_outputs("*").values()
        if utdata["Value"] == {"Ref": zonens_id}
    ]
    zonerna = {json.dumps(post["HostedZoneId"]) for post in _posterna(mallar["site"])}

    assert zonerna == {json.dumps({"Fn::ImportValue": namn}) for namn in exporterna}
    assert len(zonerna) == 1


def test_utan_certifikat_skapas_inga_alias_poster(
    mallar_utan_certifikat: dict[str, Template],
) -> None:
    """Distributionen svarar inte på namnen då, så posterna skulle leda till ett fel."""
    assert _posterna(mallar_utan_certifikat["site"]) == []


def test_teststeget_far_inga_alias_poster(mallar: dict[str, Template]) -> None:
    """Testmiljön ligger kvar på test.djpiggvar.zappiamo.se, hos GoDaddy."""
    assert _posterna(mallar["test_site"]) == []
