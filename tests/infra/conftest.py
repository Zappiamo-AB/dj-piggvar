"""Gemensamt för CDK assertions-testerna: bygger stackarna mot ett fejkat Lambda-paket."""

import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "infra"))

import aws_cdk as cdk
from aws_cdk.assertions import Template

from stackar.api_stack import ApiStack
from stackar.drift_stack import DriftStack, SesIdentitet
from stackar.site_stack import SiteStack

CERTIFIKAT = "arn:aws:acm:us-east-1:111111111111:certificate/00000000-0000-0000-0000-000000000000"


def _bygg(paket: Path, certifikat_arn: str | None) -> dict[str, Template]:
    app = cdk.App()
    stockholm = cdk.Environment(account="111111111111", region="eu-north-1")
    api = ApiStack(app, "Api", lambda_paket=str(paket), env=stockholm)
    site = SiteStack(
        app,
        "Site",
        doman="djpiggvar.zappiamo.se",
        certifikat_arn=certifikat_arn,
        api_doman=api.api_doman,
        env=stockholm,
    )
    drift = DriftStack(
        app,
        "Drift",
        github_oidc_repo="Zappiamo-AB@368043067/dj-piggvar@1493283400",
        larm_epost="larm@exempel.se",
        sajt_bucket=site.bucket,
        distribution=site.distribution,
        env=stockholm,
    )
    SesIdentitet(drift, "SesIdentitet", doman="zappiamo.se")
    return {
        "api": Template.from_stack(api),
        "site": Template.from_stack(site),
        "drift": Template.from_stack(drift),
    }


@pytest.fixture(scope="session")
def lambdapaket(tmp_path_factory: pytest.TempPathFactory) -> Path:
    paket = tmp_path_factory.mktemp("lambda") / "lambda.zip"
    with zipfile.ZipFile(paket, "w") as zf:
        zf.writestr("djpiggvar/__init__.py", "")
    return paket


@pytest.fixture(scope="session")
def mallar(lambdapaket: Path) -> dict[str, Template]:
    return _bygg(lambdapaket, CERTIFIKAT)


@pytest.fixture(scope="session")
def mallar_utan_certifikat(lambdapaket: Path) -> dict[str, Template]:
    return _bygg(lambdapaket, None)
