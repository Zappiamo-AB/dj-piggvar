"""Bucketen och rollen för säkerhetskopiorna av innehållet i Sanity (T117, research R24).

`sakerhetskopia.yml` lägger en ny kopia i bucketen varje natt. Rollen får bara lägga till filer:
den kan inte läsa, lista, ta bort eller skriva över en kopia. Driftsättningsrollen har ingen rätt
i bucketen. Återställningen görs för hand med ägarens inloggning (docs/drift.md §10).
"""

from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack
from aws_cdk import aws_iam as iam
from aws_cdk import aws_s3 as s3
from constructs import Construct

from stackar.steg_installningar import GITHUB_OIDC

ROLLENS_NAMN = "djpiggvar-sakerhetskopia"
GITHUB_MILJON = "sakerhetskopia"
"""Miljön i GitHub, som bara `main` får använda (docs/drift.md §10)."""
DAGAR_SOM_AKTUELL = Duration.days(90)
DAGAR_SOM_GAMMAL_VERSION = Duration.days(1)


class Sakerhetskopia(Construct):
    """Kopiornas bucket, och rollen som bara jobb i GitHub-miljön `sakerhetskopia` får använda."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        github: iam.OpenIdConnectProvider,
        github_oidc_repo: str,
    ) -> None:
        super().__init__(scope, construct_id)
        self.bucket = self._skapa_bucketen()
        self.roll = self._skapa_rollen(github, github_oidc_repo)
        self._visa_utdata()

    def _skapa_bucketen(self) -> s3.Bucket:
        """Med versionshantering gör livscykeln först kopian till en gammal version, och tar
        sedan bort den. En kopia finns i omkring 92 dagar (research R24)."""
        return s3.Bucket(
            self,
            "Bucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            versioned=True,
            removal_policy=RemovalPolicy.RETAIN,
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="TaBortGamlaKopior",
                    expiration=DAGAR_SOM_AKTUELL,
                    noncurrent_version_expiration=DAGAR_SOM_GAMMAL_VERSION,
                )
            ],
        )

    def _skapa_rollen(self, github: iam.OpenIdConnectProvider, github_oidc_repo: str) -> iam.Role:
        miljon_i_repot = f"repo:{github_oidc_repo}:environment:{GITHUB_MILJON}"
        roll = iam.Role(
            self,
            "Roll",
            role_name=ROLLENS_NAMN,
            assumed_by=iam.WebIdentityPrincipal(
                github.open_id_connect_provider_arn,
                conditions={
                    "StringEquals": {
                        f"{GITHUB_OIDC}:aud": "sts.amazonaws.com",
                        f"{GITHUB_OIDC}:sub": miljon_i_repot,
                    },
                },
            ),
            description="GitHub Actions lägger säkerhetskopior av innehållet i S3",
        )
        roll.add_to_policy(
            iam.PolicyStatement(
                sid="LaggTillKopior",
                actions=["s3:PutObject"],
                resources=[self.bucket.arn_for_objects("*")],
                # Kräver huvudet If-None-Match, så att S3 nekar en nyckel som redan finns.
                conditions={"Null": {"s3:if-none-match": "false"}},
            )
        )
        return roll

    def _visa_utdata(self) -> None:
        """Utdata direkt i stacken, så att namnen inte får ett suffix."""
        stack = Stack.of(self)
        CfnOutput(stack, "SakerhetskopiaRollArn", value=self.roll.role_arn)
        CfnOutput(stack, "SakerhetskopiaBucketNamn", value=self.bucket.bucket_name)
