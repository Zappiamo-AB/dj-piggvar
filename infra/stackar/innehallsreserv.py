"""Bucketen för innehållsreserven, det senast fungerande innehållet från Sanity (T409, FR-029,
research R61 punkt 5).

`deploy.yml` och `publicera.yml` sparar svaren från Sanity som `<miljö>/sanity-svaret.json` efter
varje lyckad synk. En driftsättning av kod bygger från filen när det senaste innehållet inte
fungerar. Bucketen har ingen versionshantering, så att en borttagen DJ försvinner ur reserven vid
nästa publicering.
"""

from aws_cdk import CfnOutput, RemovalPolicy, Stack
from aws_cdk import aws_iam as iam
from aws_cdk import aws_s3 as s3
from constructs import Construct


class Innehallsreserv(Construct):
    """Reservens bucket, som bara driftsättningsrollen får läsa, lista och skriva i."""

    def __init__(self, scope: Construct, construct_id: str, *, roll: iam.Role) -> None:
        super().__init__(scope, construct_id)
        self.bucket = s3.Bucket(
            self,
            "Bucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            removal_policy=RemovalPolicy.RETAIN,
        )
        self._ge_rollen_reserven(roll)
        # Utdata direkt i stacken, så att namnet inte får ett suffix.
        CfnOutput(Stack.of(self), "InnehallsreservBucketNamn", value=self.bucket.bucket_name)

    def _ge_rollen_reserven(self, roll: iam.Role) -> None:
        """Rollen får inte ta bort reserven. Utan rätt att lista svarar S3 med 403 i stället för
        404 när filen saknas."""
        roll.add_to_policy(
            iam.PolicyStatement(
                sid="LasOchSkrivReserven",
                actions=["s3:GetObject", "s3:PutObject"],
                resources=[self.bucket.arn_for_objects("*/sanity-svaret.json")],
            )
        )
        roll.add_to_policy(
            iam.PolicyStatement(
                sid="ListaReserven",
                actions=["s3:ListBucket"],
                resources=[self.bucket.bucket_arn],
            )
        )
