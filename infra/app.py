"""CDK-appen för DJ Piggvar (research R3, R4).

Stackarna: CertStack (us-east-1, certifikat för CloudFront), ApiStack och SiteStack
(eu-north-1), DriftStack (larm och GitHub OIDC) och BudgetStack (us-east-1).
"""

import os

import aws_cdk as cdk

from stackar.api_stack import ApiStack
from stackar.budget_stack import BudgetStack
from stackar.cert_stack import CertStack
from stackar.drift_stack import DriftStack
from stackar.site_stack import SiteStack

app = cdk.App()
konto = os.environ.get("CDK_DEFAULT_ACCOUNT")
stockholm = cdk.Environment(account=konto, region="eu-north-1")
virginia = cdk.Environment(account=konto, region="us-east-1")

doman = str(app.node.try_get_context("doman"))

cert = CertStack(app, "DjPiggvarCert", doman=doman, env=virginia, cross_region_references=True)
api = ApiStack(
    app,
    "DjPiggvarApi",
    lambda_paket=str(app.node.try_get_context("lambda_paket")),
    env=stockholm,
)
site = SiteStack(
    app,
    "DjPiggvarSite",
    doman=doman,
    certifikat=cert.certifikat,
    api_doman=api.api_doman,
    env=stockholm,
    cross_region_references=True,
)
DriftStack(
    app,
    "DjPiggvarDrift",
    github_repo=str(app.node.try_get_context("github_repo")),
    larm_epost=str(app.node.try_get_context("larm_epost")),
    sajt_bucket=site.bucket,
    distribution=site.distribution,
    env=stockholm,
)

BudgetStack(
    app,
    "DjPiggvarBudget",
    larm_epost=str(app.node.try_get_context("larm_epost")),
    budget_usd=float(app.node.try_get_context("budget_usd")),
    env=virginia,
)

cdk.Tags.of(app).add("projekt", "dj-piggvar")
app.synth()
