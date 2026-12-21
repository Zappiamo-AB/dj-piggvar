"""Utcheckningarna i CI sparar inte jobbets token (T314, research R45 punkt 3).

`actions/checkout` skriver annars jobbets token i `.git/config`, där koden som jobbet kör kan
läsa den. Varje utcheckning i `.github/workflows/ci.yml` har `persist-credentials: false`,
som T295 gjorde för agentgranskningen.
"""

from pathlib import Path
from typing import Any

import pytest
import yaml

ROT = Path(__file__).resolve().parents[2]
CI = ROT / ".github" / "workflows" / "ci.yml"


def _stegen_med_jobbets_namn() -> list[tuple[str, dict[str, Any]]]:
    flodet = yaml.safe_load(CI.read_text(encoding="utf-8"))
    return [(namn, steg) for namn, jobb in flodet["jobs"].items() for steg in jobb.get("steps", [])]


def _ar_utcheckning(steg: dict[str, Any]) -> bool:
    return str(steg.get("uses", "")).startswith("actions/checkout@")


def _utcheckningarna() -> list[tuple[str, dict[str, Any]]]:
    return [(namn, steg) for namn, steg in _stegen_med_jobbets_namn() if _ar_utcheckning(steg)]


def test_ci_checkar_ut_koden() -> None:
    assert _utcheckningarna()


@pytest.mark.parametrize(
    "steget",
    [steg for _, steg in _utcheckningarna()],
    ids=[namn for namn, _ in _utcheckningarna()],
)
def test_utcheckningen_i_ci_sparar_inte_jobbets_token(steget: dict[str, Any]) -> None:
    assert steget.get("with", {}).get("persist-credentials") is False, steget
