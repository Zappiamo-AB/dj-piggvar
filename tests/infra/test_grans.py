"""Boundaryn på alla roller som appen skapar (T310, research R53 punkt 2 och 4).

Exekveringsrollen får bara skapa och ändra roller som har boundaryn `djpiggvar-cdk-grans`.
En roll utan boundaryn skulle alltså fälla driftsättningen. Testerna prövar mallarna från
conftest.py och mallarna som infra/app.py själv syntetiserar, eftersom boundaryn läggs på
hela appen med `satt_grans` och conftest.py bygger sin egen app.
"""

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from aws_cdk.assertions import Template

from stackar.grans import GRANS_NAMN

REPO = Path(__file__).resolve().parents[2]
INFRA = REPO / "infra"
STACKARNA = ["api", "site", "test_api", "test_site", "drift"]


def _som_text(varde: Any) -> str:
    """Värdet som text. `Fn::Join` sätts ihop och `Ref` skrivs som `${namn}`."""
    if isinstance(varde, str):
        return varde
    if isinstance(varde, dict) and "Fn::Join" in varde:
        avgransare, delar = varde["Fn::Join"]
        return str(avgransare).join(_som_text(del_) for del_ in delar)
    if isinstance(varde, dict) and "Ref" in varde:
        return "${" + str(varde["Ref"]) + "}"
    return json.dumps(varde)


def _har_boundaryn(roll: dict[str, Any]) -> bool:
    boundary = roll.get("Properties", {}).get("PermissionsBoundary")
    return boundary is not None and _som_text(boundary).endswith(f":policy/{GRANS_NAMN}")


def _roller_utan_boundaryn(resurser: dict[str, Any]) -> list[str]:
    """De logiska id:na för rollerna i mallen som saknar boundaryn."""
    return [
        namn
        for namn, resurs in resurser.items()
        if resurs["Type"] == "AWS::IAM::Role" and not _har_boundaryn(resurs)
    ]


def test_boundaryns_namn_ar_det_som_beslutet_anger() -> None:
    assert GRANS_NAMN == "djpiggvar-cdk-grans"


@pytest.mark.parametrize("stack", STACKARNA)
def test_varje_roll_i_stacken_har_boundaryn(mallar: dict[str, Template], stack: str) -> None:
    resurser = mallar[stack].to_json()["Resources"]

    assert _roller_utan_boundaryn(resurser) == []


def _mallarna_fran_appen(lambdapaket: Path, utkatalog: Path) -> dict[str, dict[str, Any]]:
    """Kör infra/app.py som cdk gör och läser mallen för varje stack i manifestet."""
    kontext = json.loads((INFRA / "cdk.json").read_text(encoding="utf-8"))["context"]
    kontext["lambda_paket"] = str(lambdapaket)
    miljo = {**os.environ, "CDK_CONTEXT_JSON": json.dumps(kontext), "CDK_OUTDIR": str(utkatalog)}
    subprocess.run([sys.executable, "app.py"], cwd=INFRA, env=miljo, check=True)
    manifest = json.loads((utkatalog / "manifest.json").read_text(encoding="utf-8"))
    return {
        namn: json.loads((utkatalog / artefakt["properties"]["templateFile"]).read_text("utf-8"))
        for namn, artefakt in manifest["artifacts"].items()
        if artefakt["type"] == "aws:cloudformation:stack"
    }


def test_app_py_satter_boundaryn_pa_varje_roll(lambdapaket: Path, tmp_path: Path) -> None:
    mallarna = _mallarna_fran_appen(lambdapaket, tmp_path / "cdk.out")
    saknar = {stack: _roller_utan_boundaryn(mall["Resources"]) for stack, mall in mallarna.items()}

    assert mallarna
    assert {stack: roller for stack, roller in saknar.items() if roller} == {}
