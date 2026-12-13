"""Gemensamt för CDK assertions-testerna: bygger båda stegen mot ett fejkat Lambda-paket.

Nycklarna utan prefix (`api`, `site`, `drift`) är produktionen, och `test_api` och `test_site`
är teststeget (research R29, T148).
"""

import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "infra"))

import aws_cdk as cdk
from aws_cdk.assertions import Template

from stackar.drift_stack import DriftStack, SesIdentitet
from stackar.steg import skapa_steg
from stackar.steg_installningar import steg_for_produktion, steg_for_test

CERTIFIKAT = "arn:aws:acm:us-east-1:111111111111:certificate/00000000-0000-0000-0000-000000000000"
TESTCERTIFIKAT = (
    "arn:aws:acm:us-east-1:111111111111:certificate/11111111-1111-1111-1111-111111111111"
)


def _bygg(paket: Path, certifikat_arn: str | None) -> dict[str, Template]:
    app = cdk.App()
    stockholm = cdk.Environment(account="111111111111", region="eu-north-1")
    produktion = skapa_steg(
        app,
        steg_for_produktion("djpiggvar.zappiamo.se", certifikat_arn, str(paket)),
        env=stockholm,
    )
    test = skapa_steg(
        app,
        steg_for_test(
            "test.djpiggvar.zappiamo.se", TESTCERTIFIKAT if certifikat_arn else None, str(paket)
        ),
        env=stockholm,
    )
    drift = DriftStack(
        app,
        "Drift",
        github_oidc_repo="Zappiamo-AB@368043067/dj-piggvar@1493283400",
        larm_epost="larm@exempel.se",
        sajter=[produktion.site, test.site],
        env=stockholm,
    )
    SesIdentitet(drift, "SesIdentitet", doman="zappiamo.se")
    return {
        "api": Template.from_stack(produktion.api),
        "site": Template.from_stack(produktion.site),
        "test_api": Template.from_stack(test.api),
        "test_site": Template.from_stack(test.site),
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
