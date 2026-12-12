"""CDK assertions för certifikat, sajt, API och drift (T013)."""

from aws_cdk.assertions import Match, Template


def test_certifikatet_galler_doman_och_valideras_med_dns(mallar: dict[str, Template]) -> None:
    mallar["cert"].has_resource_properties(
        "AWS::CertificateManager::Certificate",
        {"DomainName": "djpiggvar.zappiamo.se", "ValidationMethod": "DNS"},
    )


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


def test_budgeten_ar_5_usd_med_larm_vid_80_och_100_procent(mallar: dict[str, Template]) -> None:
    mallar["budget"].has_resource_properties(
        "AWS::Budgets::Budget",
        {
            "Budget": Match.object_like({"BudgetLimit": {"Amount": 5, "Unit": "USD"}}),
            "NotificationsWithSubscribers": Match.array_with(
                [
                    Match.object_like({"Notification": Match.object_like({"Threshold": 80})}),
                    Match.object_like({"Notification": Match.object_like({"Threshold": 100})}),
                ]
            ),
        },
    )


def test_oidc_rollen_litar_bara_pa_main_i_repot(mallar: dict[str, Template]) -> None:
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
                                        )
                                    },
                                    "StringLike": {
                                        "token.actions.githubusercontent.com:sub": (
                                            "repo:Zappiamo-AB/dj-piggvar:ref:refs/heads/main"
                                        )
                                    },
                                }
                            }
                        )
                    ]
                }
            )
        },
    )
