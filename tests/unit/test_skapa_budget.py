"""`scripts/skapa_budget.sh` räknar förbrukningen före krediterna (T449, US7-1, research R63).

Skriptet körs med en låtsad `aws` först i PATH, som skriver ner varje anrop och svarar om budgeten
finns. `IncludeCredit` är sant i AWS Budgets när den inte anges, och då visar budgeten 0 USD så
länge det finns krediter. En budget som redan finns ska därför uppdateras, inte hoppas över.
"""

import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

SKRIPTET = Path(__file__).resolve().parents[2] / "scripts" / "skapa_budget.sh"
LATSAD_AWS = """#!{python}
import json, os, sys
with open(os.environ["AWS_LOGG"], "a", encoding="utf-8") as logg:
    logg.write(json.dumps(sys.argv[1:]) + "\\n")
if sys.argv[1] == "sts":
    print("111111111111")
if sys.argv[1:3] == ["budgets", "describe-budget"]:
    sys.exit(int(os.environ["BUDGETEN_SAKNAS"]))
"""

Anrop = list[str]
Korning = Callable[[bool], list[Anrop]]


@pytest.fixture
def kor_skriptet(tmp_path: Path) -> Korning:
    """Kör skriptet och ger anropen till `aws`. Argumentet säger om budgeten redan finns."""
    aws = tmp_path / "aws"
    aws.write_text(LATSAD_AWS.format(python=sys.executable), encoding="utf-8")
    aws.chmod(0o755)
    logg = tmp_path / "anrop.ndjson"

    def _kor(budgeten_finns: bool) -> list[Anrop]:
        miljo = {
            "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
            "AWS_LOGG": str(logg),
            "BUDGETEN_SAKNAS": "0" if budgeten_finns else "254",
        }
        subprocess.run(["bash", str(SKRIPTET)], env=miljo, check=True, capture_output=True)
        return [json.loads(rad) for rad in logg.read_text(encoding="utf-8").splitlines()]

    return _kor


def _anropen_till(anropen: list[Anrop], kommando: str) -> list[Anrop]:
    return [anrop for anrop in anropen if anrop[:2] == ["budgets", kommando]]


def _flaggans_json(anrop: Anrop, flagga: str) -> Any:
    return json.loads(anrop[anrop.index(flagga) + 1])


def _ar_fem_dollar_i_manaden_fore_krediterna(budget: dict[str, Any]) -> bool:
    grans = budget["BudgetLimit"]
    return (float(grans["Amount"]), grans["Unit"], budget["TimeUnit"]) == (
        5,
        "USD",
        "MONTHLY",
    ) and budget.get("CostTypes", {}).get("IncludeCredit") is False


@pytest.mark.scenario("001", "us7_s1")
def test_us7_s1_en_ny_budget_raknas_fore_krediterna(kor_skriptet: Korning) -> None:
    (skapa,) = _anropen_till(kor_skriptet(False), "create-budget")

    assert _ar_fem_dollar_i_manaden_fore_krediterna(_flaggans_json(skapa, "--budget"))


@pytest.mark.scenario("001", "us7_s1")
def test_us7_s1_en_ny_budget_mejlar_vid_80_och_100_procent(kor_skriptet: Korning) -> None:
    (skapa,) = _anropen_till(kor_skriptet(False), "create-budget")

    larmen = _flaggans_json(skapa, "--notifications-with-subscribers")
    assert [
        (larm["Notification"]["Threshold"], larm["Notification"]["ThresholdType"])
        for larm in larmen
    ] == [
        (80, "PERCENTAGE"),
        (100, "PERCENTAGE"),
    ]
    assert {
        mottagare["SubscriptionType"] for larm in larmen for mottagare in larm["Subscribers"]
    } == {"EMAIL"}


@pytest.mark.scenario("001", "us7_s1")
def test_us7_s1_en_budget_som_finns_uppdateras_till_fore_krediterna(
    kor_skriptet: Korning,
) -> None:
    anropen = kor_skriptet(True)

    assert _anropen_till(anropen, "create-budget") == []
    (uppdatera,) = _anropen_till(anropen, "update-budget")
    budget = _flaggans_json(uppdatera, "--new-budget")
    assert budget["BudgetName"] == "djpiggvar-manadsbudget"
    assert _ar_fem_dollar_i_manaden_fore_krediterna(budget)
