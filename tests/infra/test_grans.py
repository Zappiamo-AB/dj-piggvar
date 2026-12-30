"""Boundaryn på alla roller som appen skapar (T310, research R53 punkt 2 och 4).

Exekveringsrollen får bara skapa och ändra roller som har boundaryn `djpiggvar-cdk-grans`.
En roll utan boundaryn skulle alltså fälla driftsättningen. Testerna prövar mallarna från
conftest.py och mallarna som infra/app.py själv syntetiserar, eftersom boundaryn läggs på
hela appen med `satt_grans` och conftest.py bygger sin egen app.

Exekveringspolicyn får bara skapa och ändra roller vars namn matchar mönstren i satserna
RollerMedBoundaryn och AppensRoller i `infra/policyer/exekvering.json`. En roll med ett
uttryckligt `RoleName` ska matcha mönstren. En roll utan `RoleName` får ett namn som börjar
med stackens namn, så då ska stackens namn matcha (förgranskningen av PR #172).

En roll får aldrig mer än boundaryn tillåter, så varje åtgärd i rollernas policyer ska
tillåtas av en Allow-sats i `infra/policyer/grans.json`. Annars nekas den i drift, fast
mallen säger att den är tillåten (agentgranskningen av PR #172). Testet läser policyerna
`AWS::IAM::Policy` och rollernas inbäddade policyer (`Properties.Policies`). Förvaltade
policyer som `AWSLambdaBasicExecutionRole` står bara som ARN i mallen, så deras åtgärder kan
inte läsas ur syntesen och prövas inte här. En åtgärd med jokertecken i rollens policy, till
exempel `s3:GetObject*`, tillåts bara av ett mönster som omfattar den, till exempel `s3:*`.
"""

import fnmatch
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
STACKARNA = ["api", "site", "test_api", "test_site", "drift", "doman"]
ROLLSATSERNA = ["RollerMedBoundaryn", "AppensRoller"]
ROLL_I_ARN = ":role/"
GRANSEN = INFRA / "policyer" / "grans.json"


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
    """Kör infra/app.py som cdk gör och läser mallen för varje stack, med stackens namn.

    Manifestet har `stackName` bara när namnet skiljer sig från artefaktens id."""
    kontext = json.loads((INFRA / "cdk.json").read_text(encoding="utf-8"))["context"]
    kontext["lambda_paket"] = str(lambdapaket)
    miljo = {**os.environ, "CDK_CONTEXT_JSON": json.dumps(kontext), "CDK_OUTDIR": str(utkatalog)}
    subprocess.run([sys.executable, "app.py"], cwd=INFRA, env=miljo, check=True)
    manifest = json.loads((utkatalog / "manifest.json").read_text(encoding="utf-8"))
    return {
        artefakt["properties"].get("stackName", namn): json.loads(
            (utkatalog / artefakt["properties"]["templateFile"]).read_text("utf-8")
        )
        for namn, artefakt in manifest["artifacts"].items()
        if artefakt["type"] == "aws:cloudformation:stack"
    }


def test_app_py_satter_boundaryn_pa_varje_roll(lambdapaket: Path, tmp_path: Path) -> None:
    mallarna = _mallarna_fran_appen(lambdapaket, tmp_path / "cdk.out")
    saknar = {stack: _roller_utan_boundaryn(mall["Resources"]) for stack, mall in mallarna.items()}

    assert mallarna
    assert {stack: roller for stack, roller in saknar.items() if roller} == {}


# --- Rollernas namn ---------------------------------------------------------------------


def _rollnamnsmonstren(sid: str) -> list[str]:
    """Rollnamnen som satsen i exekveringspolicyn gäller, som mönster utan ARN:ens början."""
    policy = json.loads((INFRA / "policyer" / "exekvering.json").read_text(encoding="utf-8"))
    (sats,) = [sats for sats in policy["Statement"] if sats.get("Sid") == sid]
    resurserna = [sats["Resource"]] if isinstance(sats["Resource"], str) else sats["Resource"]
    return [arn.split(ROLL_I_ARN, 1)[1] for arn in resurserna if ROLL_I_ARN in arn]


def _rollens_namn(stack: str, roll: dict[str, Any]) -> str:
    """Rollens namn, eller stackens namn när rollen inte har något `RoleName`."""
    namn = roll.get("Properties", {}).get("RoleName")
    return stack if namn is None else _som_text(namn)


def _rollnamnen(mallarna: dict[str, dict[str, Any]]) -> list[str]:
    return [
        _rollens_namn(stack, resurs)
        for stack, mall in mallarna.items()
        for resurs in mall["Resources"].values()
        if resurs["Type"] == "AWS::IAM::Role"
    ]


def _matchar_inget(namnen: list[str], monstren: list[str]) -> list[str]:
    return [namn for namn in namnen if not any(fnmatch.fnmatchcase(namn, m) for m in monstren)]


@pytest.mark.parametrize("sid", ROLLSATSERNA)
def test_varje_roll_i_appen_har_ett_namn_som_exekveringspolicyn_tillater(
    lambdapaket: Path, tmp_path: Path, sid: str
) -> None:
    monstren = _rollnamnsmonstren(sid)
    namnen = _rollnamnen(_mallarna_fran_appen(lambdapaket, tmp_path / "cdk.out"))

    assert monstren, f"satsen {sid} gäller inga roller"
    assert namnen
    assert _matchar_inget(namnen, monstren) == []


# --- Rollernas åtgärder och boundaryn ---------------------------------------------------


def _som_lista(varde: Any) -> list[str]:
    return [varde] if isinstance(varde, str) else list(varde)


def _gransens_monster() -> list[str]:
    """Åtgärderna som boundaryns Allow-satser tillåter, som mönster med små bokstäver."""
    policy = json.loads(GRANSEN.read_text(encoding="utf-8"))
    return [
        monster.lower()
        for sats in policy["Statement"]
        if sats["Effect"] == "Allow"
        for monster in _som_lista(sats.get("Action", []))
    ]


def _policydokumenten(resurs: dict[str, Any]) -> list[dict[str, Any]]:
    """Policydokumenten i en `AWS::IAM::Policy` eller i en rolls `Properties.Policies`."""
    egenskaper = resurs.get("Properties", {})
    if resurs["Type"] == "AWS::IAM::Policy":
        return [egenskaper["PolicyDocument"]]
    if resurs["Type"] == "AWS::IAM::Role":
        return [policy["PolicyDocument"] for policy in egenskaper.get("Policies", [])]
    return []


def _atgarderna(resurser: dict[str, Any]) -> set[str]:
    """Varje `Action` i mallens policyer och rollernas inbäddade policyer."""
    return {
        atgard
        for resurs in resurser.values()
        for dokument in _policydokumenten(resurs)
        for sats in dokument["Statement"]
        for atgard in _som_lista(sats.get("Action", []))
    }


def _tillats_av_gransen(atgard: str, monstren: list[str]) -> bool:
    return any(fnmatch.fnmatchcase(atgard.lower(), monster) for monster in monstren)


@pytest.mark.parametrize("stack", STACKARNA)
def test_boundaryn_tillater_varje_atgard_i_rollernas_policyer(
    mallar: dict[str, Template], stack: str
) -> None:
    monstren = _gransens_monster()
    atgarderna = _atgarderna(mallar[stack].to_json()["Resources"])

    assert sorted(a for a in atgarderna if not _tillats_av_gransen(a, monstren)) == []
