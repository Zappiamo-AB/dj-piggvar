"""CDK-appen för DJ Piggvar (research R3, R4).

Alla stackar ligger i projektets region eu-north-1: ApiStack, SiteStack och DriftStack.
Certifikatet för CloudFront och budgeten skapas med AWS CLI (scripts/skapa_certifikat.sh,
scripts/skapa_budget.sh), eftersom projektets regler inte tillåter CloudFormation i us-east-1.
"""

import os

import aws_cdk as cdk

from stackar.api_stack import ApiStack
from stackar.drift_stack import DriftStack, SesIdentitet
from stackar.site_stack import SiteStack

app = cdk.App()
stockholm = cdk.Environment(account=os.environ.get("CDK_DEFAULT_ACCOUNT"), region="eu-north-1")

api = ApiStack(
    app,
    "DjPiggvarApi",
    lambda_paket=str(app.node.try_get_context("lambda_paket")),
    env=stockholm,
)
certifikat_arn = app.node.try_get_context("certifikat_arn") or None
site = SiteStack(
    app,
    "DjPiggvarSite",
    doman=str(app.node.try_get_context("doman")),
    certifikat_arn=str(certifikat_arn) if certifikat_arn else None,
    api_doman=api.api_doman,
    env=stockholm,
)
drift = DriftStack(
    app,
    "DjPiggvarDrift",
    github_oidc_repo=str(app.node.try_get_context("github_oidc_repo")),
    larm_epost=str(app.node.try_get_context("larm_epost")),
    sajt_bucket=site.bucket,
    distribution=site.distribution,
    env=stockholm,
)
SesIdentitet(drift, "SesIdentitet", doman=str(app.node.try_get_context("ses_doman")))

cdk.Tags.of(app).add("projekt", "dj-piggvar")
app.synth()
