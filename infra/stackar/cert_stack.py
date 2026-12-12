"""Certifikat för CloudFront. Måste ligga i us-east-1 (research R3).

DNS-valideringen görs manuellt hos GoDaddy: CDK väntar tills CNAME-posten finns
(docs/drift.md).
"""

from aws_cdk import Stack
from aws_cdk import aws_certificatemanager as acm
from constructs import Construct


class CertStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str, *, doman: str, **kwargs: object
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)  # type: ignore[arg-type]
        self.certifikat = acm.Certificate(
            self,
            "Certifikat",
            domain_name=doman,
            validation=acm.CertificateValidation.from_dns(),
        )
