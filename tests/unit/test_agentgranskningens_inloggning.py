"""Agentgranskningens utcheckning sparar inte jobbets token (T295, research R34,
*Genomgången av issue #85*).

`actions/checkout` skriver annars jobbets token i `.git/config`, som granskaren kan läsa.
Prövas på riktigt vid första agentgranskningen efter merge.
"""

from pathlib import Path
from typing import Any

import pytest
import yaml

ROT = Path(__file__).resolve().parents[2]
AGENTGRANSKNINGEN = ROT / ".github" / "workflows" / "agentgranskning.yml"


def _utcheckningarna() -> list[dict[str, Any]]:
    flodet = yaml.safe_load(AGENTGRANSKNINGEN.read_text(encoding="utf-8"))
    stegen = [steg for jobb in flodet["jobs"].values() for steg in jobb.get("steps", [])]
    return [steg for steg in stegen if str(steg.get("uses", "")).startswith("actions/checkout")]


def test_agentgranskningen_checkar_ut_koden() -> None:
    assert _utcheckningarna()


@pytest.mark.parametrize("steget", _utcheckningarna())
def test_utcheckningen_sparar_inte_jobbets_token(steget: dict[str, Any]) -> None:
    assert steget.get("with", {}).get("persist-credentials") is False, steget
