"""Jobbet `granska` hoppar över PR:er med text från obetrodda avsändare (T309, spec 002 US6
scenario 6 och 7, FR-022, research R47 punkt 3).

Ett steg i jobbet kör `scripts/betrodd_text.py granskas <pr>` innan granskaren startar, och
`anthropics/claude-code-action` körs bara när det steget säger att all text är betrodd.
Skriptet och listan tas från `main`, inte från PR:ens utcheckning: `main` checkas ut i en egen
katalog, och steget kör skriptet där. Skriptet läser `config/betrodda.toml` bredvid sig
själv (`test_betrodd_text.py`). Vad skriptet svarar prövas i `test_betrodd_text.py`.
"""

from pathlib import Path
from typing import Any

import pytest
import yaml

ROT = Path(__file__).resolve().parents[2]
AGENTGRANSKNINGEN = ROT / ".github" / "workflows" / "agentgranskning.yml"

KOMMANDOT = "betrodd_text.py granskas"
REFERENSER_TILL_MAIN = {
    "main",
    "${{ github.event.pull_request.base.ref }}",
    "${{ github.event.pull_request.base.sha }}",
    "${{ github.event.repository.default_branch }}",
}


def _stegen() -> list[dict[str, Any]]:
    flodet = yaml.safe_load(AGENTGRANSKNINGEN.read_text(encoding="utf-8"))
    stegen: list[dict[str, Any]] = flodet["jobs"]["granska"]["steps"]
    return stegen


def _index_for(villkoret: str) -> list[int]:
    return [nummer for nummer, steg in enumerate(_stegen()) if villkoret in str(steg)]


def _provningens_index() -> int:
    index = [nummer for nummer, steg in enumerate(_stegen()) if KOMMANDOT in str(steg.get("run"))]
    assert len(index) == 1, f"ett steg ska köra {KOMMANDOT}"
    return index[0]


def _granskarens_index() -> int:
    index = _index_for("anthropics/claude-code-action@")
    assert len(index) == 1
    return index[0]


def _ar_utcheckning_av_main(steg: dict[str, Any]) -> bool:
    utcheckning = str(steg.get("uses", "")).startswith("actions/checkout@")
    return utcheckning and steg.get("with", {}).get("ref") in REFERENSER_TILL_MAIN


def _katalogerna_med_main() -> list[str]:
    """Katalogerna där `main` checkas ut före provningen."""
    fore = _stegen()[: _provningens_index()]
    return [str(steg["with"].get("path", "")) for steg in fore if _ar_utcheckning_av_main(steg)]


@pytest.mark.scenario("002", "us6_s6")
def test_002_us6_s6_provningen_kors_fore_granskaren() -> None:
    assert _provningens_index() < _granskarens_index()


@pytest.mark.scenario("002", "us6_s6")
def test_002_us6_s6_granskaren_kors_bara_nar_provningen_sager_betrodd() -> None:
    provningen = _stegen()[_provningens_index()]
    villkoret = str(_stegen()[_granskarens_index()].get("if", ""))

    assert "id" in provningen, provningen
    assert f"steps.{provningen['id']}." in villkoret, villkoret


@pytest.mark.scenario("002", "us6_s6")
def test_002_us6_s6_main_checkas_ut_i_en_egen_katalog_fore_provningen() -> None:
    katalogerna = _katalogerna_med_main()

    assert len(katalogerna) == 1, katalogerna
    assert katalogerna[0] not in {"", "."}, katalogerna


def _kor_i_katalogen(steg: dict[str, Any], katalogen: str) -> bool:
    """Sant när steget kör skriptet i katalogen, med sökvägen eller med `working-directory`."""
    med_sokvagen = f"{katalogen}/scripts/{KOMMANDOT}" in str(steg["run"])
    return med_sokvagen or str(steg.get("working-directory", "")).rstrip("/") == katalogen


@pytest.mark.scenario("002", "us6_s6")
def test_002_us6_s6_provningen_kor_skriptet_fran_main() -> None:
    provningen = _stegen()[_provningens_index()]
    katalogen = _katalogerna_med_main()[0].rstrip("/")

    assert _kor_i_katalogen(provningen, katalogen), provningen
