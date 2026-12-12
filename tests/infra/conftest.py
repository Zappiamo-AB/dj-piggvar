"""Gemensamt för CDK assertions-testerna: bygger alla stackar mot ett fejkat Lambda-paket."""

import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "infra"))

import aws_cdk as cdk
from aws_cdk.assertions import Template

from stackar.api_stack import ApiStack
from stackar.budget_stack import BudgetStack
from stackar.cert_stack import CertStack
from stackar.drift_stack import DriftStack
from stackar.site_stack import SiteStack


@pytest.fixture(scope="session")
def mallar(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Template]:
    paket = tmp_path_factory.mktemp("lambda") / "lambda.zip"
    with zipfile.ZipFile(paket, "w") as zf:
        zf.writestr("djpiggvar/__init__.py", "")
    app = cdk.App()
    stockholm = cdk.Environment(account="111111111111", region="eu-north-1")
    virginia = cdk.Environment(account="111111111111", region="us-east-1")
    cert = CertStack(
        app, "Cert", doman="djpiggvar.zappiamo.se", env=virginia, cross_region_references=True
    )
    api = ApiStack(app, "Api", lambda_paket=str(paket), env=stockholm)
    site = SiteStack(
        app,
        "Site",
        doman="djpiggvar.zappiamo.se",
        certifikat=cert.certifikat,
        api_doman=api.api_doman,
        env=stockholm,
        cross_region_references=True,
    )
    drift = DriftStack(
        app,
        "Drift",
        github_repo="Zappiamo-AB/dj-piggvar",
        larm_epost="larm@exempel.se",
        sajt_bucket=site.bucket,
        distribution=site.distribution,
        env=stockholm,
    )
    budget = BudgetStack(app, "Budget", larm_epost="larm@exempel.se", budget_usd=5, env=virginia)
    return {
        "cert": Template.from_stack(cert),
        "api": Template.from_stack(api),
        "site": Template.from_stack(site),
        "drift": Template.from_stack(drift),
        "budget": Template.from_stack(budget),
    }
