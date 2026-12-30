"""CDK assertions för teststeget (research R29, T148, T189, T256, T261, T268).

Teststeget har egna stackar, en egen tabell och adressen test.djpiggvar.zappiamo.se, och
stänger ute sökmotorer med X-Robots-Tag och robots.txt. Teststegets mejl-Lambda får bara
skicka till SES-simulatorn och de tillåtna mottagarna i infra/cdk.json, som är tom (T268),
och skickar DJ-mejlet till simulatorn. Produktionen påverkas inte.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import aws_cdk as cdk
import pytest
from aws_cdk.assertions import Match, Template

from stackar.steg import skapa_steg
from stackar.steg_installningar import Steg, steg_for_produktion, steg_for_test

MEJLHANTERARE = "djpiggvar.ingangar.lambda_utskick.hantera"
MOTTAGARE = "ses:Recipients"
# Bara SES-simulatorn: test_tillatna_mottagare i infra/cdk.json är tom (T268, research R29).
TILLATNA_MOTTAGARE = ["*@simulator.amazonses.com"]
DJ_MOTTAGARE = "DJPIGGVAR_DJ_MOTTAGARE"
SES_SIMULATORN = "success@simulator.amazonses.com"


def _robots_beteende() -> dict[str, object]:
    return Match.object_like({"PathPattern": "/robots.txt"})  # type: ignore[no-any-return]


def _teststeg_utan_mottagare(doman: str, certifikat_arn: str | None, paket: str) -> Steg:
    return steg_for_test(doman, certifikat_arn, paket, [])


def _produktion_med_ett_namn(doman: str, certifikat_arn: str | None, paket: str) -> Steg:
    return steg_for_produktion([doman], certifikat_arn, paket)


@pytest.mark.parametrize(
    ("skapa", "stacknamn"),
    [
        (_teststeg_utan_mottagare, ("DjPiggvarTestApi", "DjPiggvarTestSite")),
        (_produktion_med_ett_namn, ("DjPiggvarApi", "DjPiggvarSite")),
    ],
)
def test_stegen_har_egna_stackar_och_produktionen_behaller_sina_namn(
    lambdapaket: Path,
    ses_doman: str,
    skapa: Callable[[str, str | None, str], Steg],
    stacknamn: tuple[str, str],
) -> None:
    steg = skapa("exempel.se", None, str(lambdapaket))
    stackar = skapa_steg(cdk.App(), steg, env=None, ses_doman=ses_doman)
    assert (stackar.api.stack_name, stackar.site.stack_name) == stacknamn


@pytest.mark.parametrize("skapa", [_teststeg_utan_mottagare, _produktion_med_ett_namn])
def test_t256_syntesen_stoppas_nar_avsandaren_inte_ligger_i_ses_domanen(
    lambdapaket: Path, skapa: Callable[[str, str | None, str], Steg]
) -> None:
    """Ett mejl från en adress utanför SES-identiteten skulle nekas vid varje utskick i drift."""
    steg = skapa("exempel.se", None, str(lambdapaket))
    with pytest.raises(ValueError, match="SES-domänen"):
        skapa_steg(cdk.App(), steg, env=None, ses_doman="exempel.se")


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


# T189: testmiljöns mejl-Lambda får bara skicka till tillåtna mottagare (research R29).

Satser = Callable[[Template, str], list[dict[str, Any]]]


def _ses_satser(satser: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [sats for sats in satser if "ses:" in json.dumps(sats["Action"])]


def _alla_satser(mall: Template) -> list[dict[str, Any]]:
    """Satserna i alla policyer i stacken, oavsett vilken roll de gäller."""
    return [
        sats
        for policy in mall.find_resources("AWS::IAM::Policy").values()
        for sats in policy["Properties"]["PolicyDocument"]["Statement"]
    ]


def _mejl_lambdans_ses_sats(mall: Template, satser_for_funktion: Satser) -> dict[str, Any]:
    (sats,) = _ses_satser(satser_for_funktion(mall, MEJLHANTERARE))
    return sats


def _atgarder(sats: dict[str, Any]) -> list[str]:
    """Satsens åtgärder i bokstavsordning. CDK skriver en ensam åtgärd som en sträng."""
    atgarder = sats["Action"]
    return sorted(atgarder if isinstance(atgarder, list) else [atgarder])


def _tillatna_mottagare(sats: dict[str, Any]) -> list[str]:
    varden = sats["Condition"]["ForAllValues:StringLike"][MOTTAGARE]
    return sorted(varden if isinstance(varden, list) else [varden])


def _maste_ha_mottagare(sats: dict[str, Any]) -> bool:
    """Null-kontrollen: med värdet false nekas ett anrop som saknar mottagare."""
    return str(sats["Condition"]["Null"][MOTTAGARE]).lower() == "false"


def test_t189_teststegets_mejl_lambda_skickar_bara_till_tillatna_mottagare(
    mallar: dict[str, Template], satser_for_funktion: Satser
) -> None:
    sats = _mejl_lambdans_ses_sats(mallar["test_api"], satser_for_funktion)
    assert _atgarder(sats) == ["ses:SendEmail", "ses:SendRawEmail"]
    assert _tillatna_mottagare(sats) == TILLATNA_MOTTAGARE


def test_t189_teststegets_mejl_lambda_nekas_ett_anrop_utan_mottagare(
    mallar: dict[str, Template], satser_for_funktion: Satser
) -> None:
    sats = _mejl_lambdans_ses_sats(mallar["test_api"], satser_for_funktion)
    assert _maste_ha_mottagare(sats)


def test_t189_ingen_annan_sats_i_teststeget_slapper_igenom_mejl(
    mallar: dict[str, Template],
) -> None:
    ses = _ses_satser(_alla_satser(mallar["test_api"]))
    assert ses
    assert all(_tillatna_mottagare(sats) == TILLATNA_MOTTAGARE for sats in ses)
    assert all(_maste_ha_mottagare(sats) for sats in ses)


def test_t189_produktionens_mejl_lambda_har_ingen_begransning_av_mottagare(
    mallar: dict[str, Template], satser_for_funktion: Satser
) -> None:
    sats = _mejl_lambdans_ses_sats(mallar["api"], satser_for_funktion)
    assert MOTTAGARE not in json.dumps(sats.get("Condition", {}))


def test_t256_teststegets_ses_sats_har_avsandaren_och_mottagarna(
    mallar: dict[str, Template], satser_for_funktion: Satser
) -> None:
    """T256 lägger till villkoret på avsändaren, och T189:s villkor ligger kvar i samma sats."""
    sats = _mejl_lambdans_ses_sats(mallar["test_api"], satser_for_funktion)
    assert set(sats["Condition"]) == {"StringEquals", "ForAllValues:StringLike", "Null"}
    assert _tillatna_mottagare(sats) == TILLATNA_MOTTAGARE
    assert _maste_ha_mottagare(sats)


# T268: teststegets DJ-mejl går till SES-simulatorn (research R29, ändrat 2026-12-18).


def _mejl_lambdans_miljo(mall: Template) -> dict[str, Any]:
    (funktion,) = mall.find_resources(
        "AWS::Lambda::Function", {"Properties": {"Handler": MEJLHANTERARE}}
    ).values()
    return dict(funktion["Properties"]["Environment"]["Variables"])


def test_t268_teststegets_mejl_lambda_skickar_dj_mejlet_till_simulatorn(
    mallar: dict[str, Template],
) -> None:
    assert _mejl_lambdans_miljo(mallar["test_api"])[DJ_MOTTAGARE] == SES_SIMULATORN


def test_t268_produktionens_mejl_lambda_har_ingen_egen_dj_mottagare(
    mallar: dict[str, Template],
) -> None:
    assert DJ_MOTTAGARE not in _mejl_lambdans_miljo(mallar["api"])


def test_t268_teststeget_far_inte_skicka_till_foretagets_adress(
    mallar: dict[str, Template], satser_for_funktion: Satser
) -> None:
    sats = _mejl_lambdans_ses_sats(mallar["test_api"], satser_for_funktion)
    assert "djpiggvar@zappiamo.se" not in _tillatna_mottagare(sats)
