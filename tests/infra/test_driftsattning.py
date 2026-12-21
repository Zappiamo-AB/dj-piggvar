"""deploy.yml driftsätter varje stack i infra/app.py (T150).

deploy.yml räknar upp stackarna med --exclusively, i två steg: först teststeget och
DjPiggvarDrift, sedan produktionen. En ny stack i app.py som inte läggs till där skulle
aldrig driftsättas, och inget annat varnar för det.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
INFRA = REPO / "infra"


def _stackarna_i_appen(lambdapaket: Path, utkatalog: Path) -> set[str]:
    """Kör infra/app.py med kontexten från cdk.json, som cdk gör, och läser manifestet."""
    kontext = json.loads((INFRA / "cdk.json").read_text(encoding="utf-8"))["context"]
    kontext["lambda_paket"] = str(lambdapaket)
    miljo = {**os.environ, "CDK_CONTEXT_JSON": json.dumps(kontext), "CDK_OUTDIR": str(utkatalog)}
    subprocess.run([sys.executable, "app.py"], cwd=INFRA, env=miljo, check=True)
    manifest = json.loads((utkatalog / "manifest.json").read_text(encoding="utf-8"))
    return {
        namn
        for namn, artefakt in manifest["artifacts"].items()
        if artefakt["type"] == "aws:cloudformation:stack"
    }


def _stackarna_i_deploy_yml() -> list[list[str]]:
    """Stackarna i varje `cdk deploy` i deploy.yml, i den ordning stegen körs."""
    flode = yaml.safe_load((REPO / ".github/workflows/deploy.yml").read_text(encoding="utf-8"))
    kommandon = [steg.get("run", "") for steg in flode["jobs"]["driftsatt"]["steps"]]
    return [_stackar_efter_deploy(k) for k in kommandon if "npx --no-install cdk deploy" in k]


def _stackar_efter_deploy(kommando: str) -> list[str]:
    ord_ = kommando.split()
    efter = ord_[ord_.index("deploy") + 1 :]
    return [o for o in efter if not o.startswith("-") and o.startswith("DjPiggvar")]


def test_deploy_yml_driftsatter_alla_stackar_i_appen(lambdapaket: Path, tmp_path: Path) -> None:
    driftsatta = {stack for steg in _stackarna_i_deploy_yml() for stack in steg}
    assert driftsatta == _stackarna_i_appen(lambdapaket, tmp_path / "cdk.out")


def test_teststeget_driftsatts_fore_produktionen() -> None:
    forsta, andra = _stackarna_i_deploy_yml()
    assert set(forsta) == {"DjPiggvarTestApi", "DjPiggvarTestSite", "DjPiggvarDrift"}
    assert set(andra) == {"DjPiggvarApi", "DjPiggvarSite"}
