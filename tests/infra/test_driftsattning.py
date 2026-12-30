"""deploy.yml driftsätter varje stack i infra/app.py (T150).

deploy.yml räknar upp stackarna med --exclusively, i två jobb (T382, research R61 punkt 7):
`test` med teststeget, DjPiggvarDrift och DjPiggvarDoman, och sedan `produktion`. En ny stack
i app.py som inte läggs till där skulle aldrig driftsättas, och inget annat varnar för det.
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


def _stackarna_i_jobbet(jobbet: str) -> set[str]:
    """Stackarna i jobbets enda `cdk deploy` i deploy.yml."""
    flode = yaml.safe_load((REPO / ".github/workflows/deploy.yml").read_text(encoding="utf-8"))
    kommandon = [steg.get("run", "") for steg in flode["jobs"][jobbet]["steps"]]
    (kommandot,) = [k for k in kommandon if "npx --no-install cdk deploy" in k]
    return set(_stackar_efter_deploy(kommandot))


def _stackar_efter_deploy(kommando: str) -> list[str]:
    ord_ = kommando.split()
    efter = ord_[ord_.index("deploy") + 1 :]
    return [o for o in efter if not o.startswith("-") and o.startswith("DjPiggvar")]


def test_deploy_yml_driftsatter_alla_stackar_i_appen(lambdapaket: Path, tmp_path: Path) -> None:
    driftsatta = _stackarna_i_jobbet("test") | _stackarna_i_jobbet("produktion")
    assert driftsatta == _stackarna_i_appen(lambdapaket, tmp_path / "cdk.out")


def test_teststeget_driftsatts_fore_produktionen() -> None:
    """Att produktionen väntar på `test` prövas i test_driftsattning_med_reserv.py."""
    teststeget = {"DjPiggvarTestApi", "DjPiggvarTestSite", "DjPiggvarDrift", "DjPiggvarDoman"}
    assert _stackarna_i_jobbet("test") == teststeget
    assert _stackarna_i_jobbet("produktion") == {"DjPiggvarApi", "DjPiggvarSite"}
