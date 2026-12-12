"""Drift: GitHub OIDC-roll och larmämne (constitution VII). Budgeten: scripts/skapa_budget.sh.

OIDC-rollen får bara driftsätta via CDK:s bootstrap-roller, synka sajtens bucket och
invalidera distributionen, och bara från main i repot. GitHub anger repot med organisationens
och repots id-nummer (`Organisation@id/repo@id`), som inte går att återanvända om repot döps
om eller tas bort. `github_oidc_repo` i cdk.json har det formatet.
"""

from aws_cdk import Stack
from aws_cdk import aws_cloudfront as cloudfront
from aws_cdk import aws_iam as iam
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_sns as sns
from aws_cdk import aws_sns_subscriptions as prenumerationer
from constructs import Construct

GITHUB_OIDC = "token.actions.githubusercontent.com"


class DriftStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        github_oidc_repo: str,
        larm_epost: str,
        sajt_bucket: s3.IBucket,
        distribution: cloudfront.IDistribution,
        **kwargs: object,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)  # type: ignore[arg-type]

        self.larm = sns.Topic(self, "Larm", display_name="DJ Piggvar larm")
        self.larm.add_subscription(prenumerationer.EmailSubscription(larm_epost))

        leverantor = iam.OpenIdConnectProvider(
            self, "GithubOidc", url=f"https://{GITHUB_OIDC}", client_ids=["sts.amazonaws.com"]
        )
        self.driftsattningsroll = iam.Role(
            self,
            "GithubDriftsattning",
            role_name="djpiggvar-github-driftsattning",
            assumed_by=iam.WebIdentityPrincipal(
                leverantor.open_id_connect_provider_arn,
                conditions={
                    "StringEquals": {
                        f"{GITHUB_OIDC}:aud": "sts.amazonaws.com",
                        f"{GITHUB_OIDC}:sub": f"repo:{github_oidc_repo}:ref:refs/heads/main",
                    },
                },
            ),
            description="GitHub Actions driftsätter DJ Piggvar från main",
        )
        self.driftsattningsroll.add_to_policy(
            iam.PolicyStatement(
                sid="CdkBootstrapRoller",
                actions=["sts:AssumeRole"],
                resources=[f"arn:aws:iam::{self.account}:role/cdk-hnb659fds-*"],
            )
        )
        sajt_bucket.grant_read_write(self.driftsattningsroll)
        sajt_bucket.grant_delete(self.driftsattningsroll)
        self.driftsattningsroll.add_to_policy(
            iam.PolicyStatement(
                sid="Invalidering",
                actions=["cloudfront:CreateInvalidation"],
                resources=[
                    f"arn:aws:cloudfront::{self.account}:distribution/{distribution.distribution_id}"
                ],
            )
        )
