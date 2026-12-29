"""CDK assertions för certifikat, sajt, API och drift (T013)."""

import json
import tomllib
from pathlib import Path
from typing import Any

import pytest
from aws_cdk.assertions import Match, Template

# Namnet på larmämnet, som larmet i varje ApiStack pekar på (test_api_stack.py).
LARMAMNE = "djpiggvar-larm"
FRAN_MAIN = ":ref:refs/heads/main"
FORETAG = Path(__file__).resolve().parents[2] / "config" / "foretag.toml"


def test_certifikatet_fran_us_east_1_kopplas_till_domanen(mallar: dict[str, Template]) -> None:
    mallar["site"].has_resource_properties(
        "AWS::CloudFront::Distribution",
        {
            "DistributionConfig": Match.object_like(
                {
                    "Aliases": ["djpiggvar.zappiamo.se"],
                    "ViewerCertificate": Match.object_like(
                        {"AcmCertificateArn": Match.string_like_regexp("^arn:aws:acm:us-east-1:")}
                    ),
                }
            )
        },
    )


def test_utan_certifikat_anvands_cloudfronts_egen_doman(
    mallar_utan_certifikat: dict[str, Template],
) -> None:
    konfiguration = mallar_utan_certifikat["site"].find_resources("AWS::CloudFront::Distribution")
    (distribution,) = konfiguration.values()
    assert "Aliases" not in distribution["Properties"]["DistributionConfig"]


def test_alla_stackar_ligger_i_eu_north_1(mallar: dict[str, Template]) -> None:
    assert not mallar["site"].find_resources("AWS::CertificateManager::Certificate")


def test_bucketen_blockerar_publik_atkomst(mallar: dict[str, Template]) -> None:
    mallar["site"].has_resource_properties(
        "AWS::S3::Bucket",
        {
            "PublicAccessBlockConfiguration": {
                "BlockPublicAcls": True,
                "BlockPublicPolicy": True,
                "IgnorePublicAcls": True,
                "RestrictPublicBuckets": True,
            }
        },
    )


def test_cloudfront_anvander_origin_access_control(mallar: dict[str, Template]) -> None:
    mallar["site"].resource_count_is("AWS::CloudFront::OriginAccessControl", 1)


def test_api_gar_via_cloudfront_utan_cache(mallar: dict[str, Template]) -> None:
    mallar["site"].has_resource_properties(
        "AWS::CloudFront::Distribution",
        {
            "DistributionConfig": Match.object_like(
                {
                    "Aliases": ["djpiggvar.zappiamo.se"],
                    "CacheBehaviors": Match.array_with(
                        [Match.object_like({"PathPattern": "/api/*"})]
                    ),
                }
            )
        },
    )


def test_sakerhetshuvuden_enligt_kontraktet(mallar: dict[str, Template]) -> None:
    mallar["site"].has_resource_properties(
        "AWS::CloudFront::ResponseHeadersPolicy",
        {
            "ResponseHeadersPolicyConfig": Match.object_like(
                {
                    "SecurityHeadersConfig": Match.object_like(
                        {
                            "ContentSecurityPolicy": Match.object_like(
                                {
                                    "ContentSecurityPolicy": Match.string_like_regexp(
                                        "default-src 'self'"
                                    )
                                }
                            ),
                            "StrictTransportSecurity": Match.object_like(
                                {"AccessControlMaxAgeSec": 31536000, "IncludeSubdomains": True}
                            ),
                        }
                    )
                }
            )
        },
    )


def test_lambdan_ar_python_313_pa_arm64(mallar: dict[str, Template]) -> None:
    mallar["api"].has_resource_properties(
        "AWS::Lambda::Function",
        {
            "Runtime": "python3.13",
            "Architectures": ["arm64"],
            "Handler": "djpiggvar.ingangar.lambda_api.hantera",
        },
    )


def test_oidc_rollen_litar_bara_pa_main_i_repot_med_id(mallar: dict[str, Template]) -> None:
    mallar["drift"].has_resource_properties(
        "AWS::IAM::Role",
        {
            "AssumeRolePolicyDocument": Match.object_like(
                {
                    "Statement": [
                        Match.object_like(
                            {
                                "Condition": {
                                    "StringEquals": {
                                        "token.actions.githubusercontent.com:aud": (
                                            "sts.amazonaws.com"
                                        ),
                                        "token.actions.githubusercontent.com:sub": (
                                            "repo:Zappiamo-AB@368043067/dj-piggvar@1493283400"
                                            ":ref:refs/heads/main"
                                        ),
                                    }
                                }
                            }
                        )
                    ]
                }
            )
        },
    )


def test_ses_identiteten_har_easy_dkim_och_egen_mail_from(mallar: dict[str, Template]) -> None:
    """Research R6: DKIM signerar för zappiamo.se, och SPF för zappiamo.se rörs inte."""
    mallar["drift"].has_resource_properties(
        "AWS::SES::EmailIdentity",
        {
            "EmailIdentity": "zappiamo.se",
            "DkimAttributes": {"SigningEnabled": True},
            "DkimSigningAttributes": {"NextSigningKeyLength": "RSA_2048_BIT"},
            "MailFromAttributes": {
                "MailFromDomain": "bounce.zappiamo.se",
                "BehaviorOnMxFailure": "USE_DEFAULT_VALUE",
            },
        },
    )


def test_t077_larmamnet_har_namnet_som_larmet_pekar_pa(mallar: dict[str, Template]) -> None:
    """Larmet för kön med misslyckade utskick når ämnet med ett ARN (test_api_stack.py)."""
    mallar["drift"].has_resource_properties("AWS::SNS::Topic", {"TopicName": LARMAMNE})


def test_ses_identiteten_skapas_bara_i_driftstacken(mallar: dict[str, Template]) -> None:
    """Identiteten gäller hela kontot i regionen. ApiStack finns i både test och produktion."""
    mallar["drift"].resource_count_is("AWS::SES::EmailIdentity", 1)
    mallar["api"].resource_count_is("AWS::SES::EmailIdentity", 0)
    mallar["site"].resource_count_is("AWS::SES::EmailIdentity", 0)


@pytest.mark.parametrize("nummer", [1, 2, 3])
@pytest.mark.parametrize(("del_", "attribut"), [("Namn", "Name"), ("Varde", "Value")])
def test_dkim_posterna_visas_efter_driftsattningen(
    mallar: dict[str, Template], nummer: int, del_: str, attribut: str
) -> None:
    """De tre CNAME som ska läggas in hos GoDaddy (docs/drift.md §6).

    Varje utdata pekar på rätt attribut, så att namn och värde inte byter plats.
    """
    (identitet,) = mallar["drift"].find_resources("AWS::SES::EmailIdentity")
    mallar["drift"].has_output(
        f"SesDkim{nummer}{del_}",
        {"Value": {"Fn::GetAtt": [identitet, f"DkimDNSToken{attribut}{nummer}"]}},
    )


def _oidc_rollen_har_satsen(mall: Template, sats: dict[str, object]) -> None:
    mall.has_resource_properties(
        "AWS::IAM::Policy",
        {"PolicyDocument": {"Statement": Match.array_with([Match.object_like(sats)])}},
    )


@pytest.mark.parametrize("stack", ["DjPiggvarSite", "DjPiggvarTestSite"])
def test_oidc_rollen_far_skriva_och_ta_bort_i_bada_stegens_bucket(
    mallar: dict[str, Template], stack: str
) -> None:
    """T151: samma roll synkar sajten till test och produktion från main (research R29)."""
    bucket = {"Fn::ImportValue": Match.string_like_regexp(f"^{stack}:.*SajtBucket")}
    _oidc_rollen_har_satsen(
        mallar["drift"],
        {
            "Action": Match.array_with(["s3:List*", "s3:DeleteObject*", "s3:PutObject"]),
            "Resource": Match.array_with([bucket]),
        },
    )


@pytest.mark.parametrize("stack", ["DjPiggvarSite", "DjPiggvarTestSite"])
def test_oidc_rollen_far_invalidera_bada_stegens_distribution(
    mallar: dict[str, Template], stack: str
) -> None:
    """T151: invalideringen gäller båda stegens distribution och inget annat."""
    distribution = {
        "Fn::Join": [
            "",
            [
                "arn:aws:cloudfront::111111111111:distribution/",
                {"Fn::ImportValue": Match.string_like_regexp(f"^{stack}:.*Distribution")},
            ],
        ]
    }
    _oidc_rollen_har_satsen(
        mallar["drift"],
        {"Sid": "Invalidering", "Resource": Match.array_with([distribution])},
    )


def test_oidc_rollen_far_vanta_pa_invalideringen(mallar: dict[str, Template]) -> None:
    """deploy.yml väntar tills invalideringen är klar innan röktesterna körs (T150)."""
    mallar["drift"].has_resource_properties(
        "AWS::IAM::Policy",
        {
            "PolicyDocument": {
                "Statement": Match.array_with(
                    [
                        Match.object_like(
                            {
                                "Sid": "Invalidering",
                                "Action": [
                                    "cloudfront:CreateInvalidation",
                                    "cloudfront:GetInvalidation",
                                ],
                            }
                        )
                    ]
                )
            }
        },
    )


# T116: publiceringen skickar felmejlet med OIDC-rollen (US4-5, ägarens beslut 2026-12-27).
# Avsändaren begränsas med ses:FromAddress, men inte mottagarna, så att repo-variablerna
# PUBLICERING_MOTTAGARE och PUBLICERING_MOTTAGARE_TEST kan ändras utan driftsättning.


def _foretagets_epost() -> str:
    """Publiceringens avsändare, `epost` i config/foretag.toml (T115)."""
    return str(tomllib.loads(FORETAG.read_text(encoding="utf-8"))["epost"])


def _oidc_rollen(mall: Template) -> str:
    """Det logiska id:t för driftsättningsrollen, som bara main får använda (OIDC).

    Säkerhetskopians roll litar på en GitHub-miljö i stället (T117, test_sakerhetskopia.py)."""
    roller = mall.find_resources("AWS::IAM::Role")
    (roll,) = [namn for namn, roll in roller.items() if FRAN_MAIN in json.dumps(roll)]
    return roll


def _oidc_rollens_satser(mall: Template) -> list[dict[str, Any]]:
    roll = {"Ref": _oidc_rollen(mall)}
    return [
        sats
        for policy in mall.find_resources("AWS::IAM::Policy").values()
        if roll in policy["Properties"]["Roles"]
        for sats in policy["Properties"]["PolicyDocument"]["Statement"]
    ]


def _oidc_rollens_ses_satser(mall: Template) -> list[dict[str, Any]]:
    return [sats for sats in _oidc_rollens_satser(mall) if "ses:" in json.dumps(sats["Action"])]


def _som_lista(varde: str | list[str]) -> list[str]:
    """CDK skriver ett ensamt värde som en sträng."""
    return sorted(varde if isinstance(varde, list) else [varde])


def _felmejlets_sats(mall: Template) -> dict[str, Any]:
    satser = _oidc_rollens_ses_satser(mall)
    assert len(satser) == 1, f"väntade en SES-sats för OIDC-rollen, fick {satser}"
    return satser[0]


def test_t116_oidc_rollen_far_skicka_felmejlet(mallar: dict[str, Template]) -> None:
    sats = _felmejlets_sats(mallar["drift"])

    assert _som_lista(sats["Action"]) == ["ses:SendEmail", "ses:SendRawEmail"]
    assert sats.get("Effect") == "Allow"


def test_t116_oidc_rollen_far_bara_skicka_fran_foretagets_adress(
    mallar: dict[str, Template],
) -> None:
    villkor = _felmejlets_sats(mallar["drift"])["Condition"]

    assert _som_lista(villkor["StringEquals"]["ses:FromAddress"]) == [_foretagets_epost()]


def test_t116_oidc_rollens_felmejl_har_inget_villkor_pa_mottagarna(
    mallar: dict[str, Template],
) -> None:
    villkor = json.dumps(_felmejlets_sats(mallar["drift"]).get("Condition", {}))

    assert "ses:Recipients" not in villkor


# T116: publicera.yml läser sajtstackens utdata med `aws cloudformation describe-stacks`, utan
# att köra `cdk deploy` (ägarens beslut 2026-12-27). Rollen får bara läsa de två sajtstackarna, och
# driftstacken, som har namnet på innehållsreservens bucket i sina utdata (T409, research R61
# punkt 5). Driftstacken heter Drift i testerna (conftest.py).

LASBARA_STACKAR = ["DjPiggvarSite", "DjPiggvarTestSite", "Drift"]
DESCRIBE_STACKS = "cloudformation:DescribeStacks"


def _describe_stacks_satsen(mall: Template) -> dict[str, Any]:
    satser = [s for s in _oidc_rollens_satser(mall) if DESCRIBE_STACKS in json.dumps(s["Action"])]
    assert len(satser) == 1, f"väntade en sats med {DESCRIBE_STACKS}, fick {satser}"
    return satser[0]


def _resurserna(sats: dict[str, Any]) -> list[Any]:
    resurser = sats["Resource"]
    return resurser if isinstance(resurser, list) else [resurser]


def _pekar_pa_stacken(resurs: Any, stack: str) -> bool:
    """Resursen är stackens ARN, som text (`stack/<namn>/...`), som stackens export eller, för
    driftstacken, som stackens eget id."""
    text = json.dumps(resurs)
    if stack == "Drift" and "AWS::StackId" in text:
        return True
    return f"stack/{stack}/" in text or f'"{stack}:' in text


def test_t116_oidc_rollen_far_inte_lasa_alla_stackar(mallar: dict[str, Template]) -> None:
    sats = _describe_stacks_satsen(mallar["drift"])

    assert _som_lista(sats["Action"]) == [DESCRIBE_STACKS]
    assert "*" not in _resurserna(sats)


@pytest.mark.parametrize("stack", LASBARA_STACKAR)
def test_t116_oidc_rollen_far_bara_lasa_sajtstackarnas_och_driftstackens_utdata(
    mallar: dict[str, Template], stack: str
) -> None:
    resurser = _resurserna(_describe_stacks_satsen(mallar["drift"]))

    assert len(resurser) == len(LASBARA_STACKAR)
    assert [r for r in resurser if _pekar_pa_stacken(r, stack)] != [], resurser
