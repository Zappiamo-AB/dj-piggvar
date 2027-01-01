"""Gemensamt för CDK assertions-testerna: bygger båda stegen mot ett fejkat Lambda-paket.

Nycklarna utan prefix (`api`, `site`, `drift`) är produktionen, och `test_api` och `test_site`
är teststeget (research R29, T148). `doman` är stacken med zonen (research R62). Produktionens
namn, certifikat och zon, SES-domänen och testmiljöns tillåtna mottagare läses ur
infra/cdk.json, så att testerna prövar de värden som driftsätts (T077, T189, T424). Apparna får
boundaryn på alla roller med `satt_grans`, som i infra/app.py (research R53 punkt 2, T310).
`mallar_fran_appen` är i stället mallarna som infra/app.py själv syntetiserar.
"""

import json
import os
import subprocess
import sys
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "infra"))
# Så att testerna kan importera cloudfrontfunktioner.py, som i tests/unit/.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import aws_cdk as cdk
from aws_cdk.assertions import Template

from stackar.doman_stack import DomanStack, Zoninstallningar
from stackar.drift_stack import DriftStack
from stackar.grans import satt_grans
from stackar.steg import skapa_steg
from stackar.steg_installningar import Zon, steg_for_produktion, steg_for_test

TESTCERTIFIKAT = (
    "arn:aws:acm:us-east-1:111111111111:certificate/11111111-1111-1111-1111-111111111111"
)


def cdk_kontext() -> dict[str, Any]:
    """Kontexten i infra/cdk.json, samma värden som app.py läser."""
    cdk_json = Path(__file__).resolve().parents[2] / "infra" / "cdk.json"
    innehall = json.loads(cdk_json.read_text(encoding="utf-8"))
    return dict(innehall["context"])


def _bygg(paket: Path, certifikat_arn: str | None) -> dict[str, Template]:
    app = cdk.App()
    kontext = cdk_kontext()
    stockholm = cdk.Environment(account="111111111111", region="eu-north-1")
    zon = Zon(id=kontext["zon_id"], namn=kontext["ny_doman"])
    produktion = skapa_steg(
        app,
        steg_for_produktion(kontext["domaner"], certifikat_arn, str(paket), zon),
        env=stockholm,
        ses_doman=kontext["ses_doman"],
    )
    test = skapa_steg(
        app,
        steg_for_test(
            "test.djpiggvar.zappiamo.se",
            TESTCERTIFIKAT if certifikat_arn else None,
            str(paket),
            kontext.get("test_tillatna_mottagare", []),
        ),
        env=stockholm,
        ses_doman=kontext["ses_doman"],
    )
    drift = DriftStack(
        app,
        "Drift",
        github_oidc_repo="Zappiamo-AB@368043067/dj-piggvar@1493283400",
        larm_epost="larm@exempel.se",
        sajter=[produktion.site, test.site],
        env=stockholm,
    )
    drift.lat_publiceringen_mejla(kontext["ses_doman"])
    satt_grans(app)
    return {
        "api": Template.from_stack(produktion.api),
        "site": Template.from_stack(produktion.site),
        "test_api": Template.from_stack(test.api),
        "test_site": Template.from_stack(test.site),
        "drift": Template.from_stack(drift),
    }


def bygg_doman(google_verifiering: str | None) -> Template:
    """Stacken med zonen, i en egen app eftersom den inte behöver de andra stackarna (T420)."""
    app = cdk.App()
    kontext = cdk_kontext()
    stack = DomanStack(
        app,
        "DjPiggvarDoman",
        installningar=Zoninstallningar(
            doman=kontext["ny_doman"],
            google_verifiering=google_verifiering,
            google_dkim=kontext["google_dkim"],
            dmarc_rapporter=kontext["dmarc_rapporter"],
            certifikatvalidering=kontext["certifikatvalidering"],
        ),
        env=cdk.Environment(account="111111111111", region="eu-north-1"),
    )
    satt_grans(app)
    return Template.from_stack(stack)


@pytest.fixture(scope="session")
def lambdapaket(tmp_path_factory: pytest.TempPathFactory) -> Path:
    paket = tmp_path_factory.mktemp("lambda") / "lambda.zip"
    with zipfile.ZipFile(paket, "w") as zf:
        zf.writestr("djpiggvar/__init__.py", "")
    return paket


@pytest.fixture
def kontext(lambdapaket: Path) -> dict[str, Any]:
    """Kontexten i infra/cdk.json med ett Lambda-paket som finns, att ändra i ett test (T439)."""
    return {**cdk_kontext(), "lambda_paket": str(lambdapaket)}


@pytest.fixture(scope="session")
def ses_doman() -> str:
    """SES-domänen i infra/cdk.json, som företagets adress måste ligga i (T256)."""
    return str(cdk_kontext()["ses_doman"])


@pytest.fixture(scope="session")
def domaner() -> list[str]:
    """Produktionens namn i infra/cdk.json, med sajtens adress först (T426)."""
    return list(cdk_kontext()["domaner"])


@pytest.fixture(scope="session")
def zon_id() -> str:
    """Id:t i Route 53 för zonen djpiggvar.se, i infra/cdk.json (T424)."""
    return str(cdk_kontext()["zon_id"])


@pytest.fixture(scope="session")
def certifikatvalidering() -> dict[str, str]:
    """Certifikatets valideringsposter i infra/cdk.json, från postens namn till värdet (T432)."""
    return dict(cdk_kontext()["certifikatvalidering"])


@pytest.fixture(scope="session")
def google_dkim() -> str:
    """Googles DKIM-nyckel för djpiggvar.se i infra/cdk.json (T423)."""
    return str(cdk_kontext()["google_dkim"])


@pytest.fixture(scope="session")
def mall_doman() -> Template:
    """Stacken med zonen, med värdena i infra/cdk.json."""
    return bygg_doman(cdk_kontext()["google_verifiering"] or None)


@pytest.fixture(scope="session")
def mallar(lambdapaket: Path, mall_doman: Template) -> dict[str, Template]:
    return {**_bygg(lambdapaket, cdk_kontext()["certifikat_arn"]), "doman": mall_doman}


@pytest.fixture(scope="session")
def mallar_utan_certifikat(lambdapaket: Path) -> dict[str, Template]:
    return _bygg(lambdapaket, None)


def _syntetisera_appen(lambdapaket: Path, utkatalog: Path) -> dict[str, dict[str, Any]]:
    """Kör infra/app.py som cdk gör och läser mallen för varje stack, med stackens namn.

    Manifestet har `stackName` bara när namnet skiljer sig från artefaktens id."""
    infra = Path(__file__).resolve().parents[2] / "infra"
    kontext = {**cdk_kontext(), "lambda_paket": str(lambdapaket)}
    miljo = {**os.environ, "CDK_CONTEXT_JSON": json.dumps(kontext), "CDK_OUTDIR": str(utkatalog)}
    subprocess.run([sys.executable, "app.py"], cwd=infra, env=miljo, check=True)
    manifest = json.loads((utkatalog / "manifest.json").read_text(encoding="utf-8"))
    return {
        artefakt["properties"].get("stackName", namn): json.loads(
            (utkatalog / artefakt["properties"]["templateFile"]).read_text("utf-8")
        )
        for namn, artefakt in manifest["artifacts"].items()
        if artefakt["type"] == "aws:cloudformation:stack"
    }


@pytest.fixture(scope="session")
def mallar_fran_appen(
    lambdapaket: Path, tmp_path_factory: pytest.TempPathFactory
) -> dict[str, dict[str, Any]]:
    """Mallarna som infra/app.py syntetiserar, med stackarnas namn i drift."""
    return _syntetisera_appen(lambdapaket, tmp_path_factory.mktemp("appen") / "cdk.out")


DomanByggare = Callable[[str | None], Template]


@pytest.fixture
def doman_med_verifiering() -> DomanByggare:
    """Bygger stacken med zonen med ett visst värde för Googles verifiering, eller utan."""
    return bygg_doman


Satser = Callable[[Template, str], list[dict[str, Any]]]


def _funktionens_roll(mall: Template, hanterare: str) -> str:
    """Det logiska id:t för rollen som Lambda-funktionen med hanteraren kör som."""
    (funktion,) = mall.find_resources(
        "AWS::Lambda::Function", {"Properties": {"Handler": hanterare}}
    ).values()
    return str(funktion["Properties"]["Role"]["Fn::GetAtt"][0])


def _rollens_satser(mall: Template, roll: str) -> list[dict[str, Any]]:
    policyer = mall.find_resources("AWS::IAM::Policy").values()
    return [
        sats
        for policy in policyer
        if {"Ref": roll} in policy["Properties"]["Roles"]
        for sats in policy["Properties"]["PolicyDocument"]["Statement"]
    ]


def _satser_for_funktion(mall: Template, hanterare: str) -> list[dict[str, Any]]:
    return _rollens_satser(mall, _funktionens_roll(mall, hanterare))


@pytest.fixture
def satser_for_funktion() -> Satser:
    """Policysatserna för Lambda-funktionen med en viss hanterare (minsta behörighet, §6)."""
    return _satser_for_funktion
