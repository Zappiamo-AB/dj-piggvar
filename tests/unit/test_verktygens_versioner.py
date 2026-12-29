"""Versionen av uv och typkontrollen av skripten (T285, T286, research R44 punkt 1).

uv har en lägsta version i `pyproject.toml` (`required-version = ">=<versionen>"` under
`[tool.uv]`), och `astral-sh/setup-uv` i alla arbetsflöden är låst till samma version med
`version:`, så att `uv.lock` skrivs av samma uv lokalt och i CI. Testerna säger inte vilken
version det är, bara att alla ställen har samma.

mypy i `make check` täcker `scripts/` (T285, issue #87), och skripten som körs med datorns
`/usr/bin/python3` (3.9 på macOS) går fortfarande att läsa in med den.
"""

import os
import re
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml

ROT = Path(__file__).resolve().parents[2]
ARBETSFLODEN = ROT / ".github" / "workflows"
SETUP_UV = "astral-sh/setup-uv"
DATORNS_PYTHON = Path("/usr/bin/python3")

# Skripten som hookarna och `agent/start.sh` kör med datorns egen python3.
SKRIPTEN_MED_DATORNS_PYTHON = [
    "agentskydd",
    "agentskyddat",
    "agentsession",
    "agentstopp",
    "agentprofil",
    "agentstart",
    "agenttoken",
    "agentbetrodda",
    "agentflaggor",
    "agentkedja",
    "subagentskydd",
    "omradesskydd",
]


def _pyproject() -> dict[str, Any]:
    return tomllib.loads((ROT / "pyproject.toml").read_text(encoding="utf-8"))


def _stegen(fil: Path) -> list[dict[str, Any]]:
    flodet = yaml.safe_load(fil.read_text(encoding="utf-8"))
    return [steg for jobb in flodet["jobs"].values() for steg in jobb.get("steps", [])]


def _setup_uv_stegen() -> list[tuple[str, dict[str, Any]]]:
    """Varje steg som använder `astral-sh/setup-uv`, med arbetsflödets namn."""
    return [
        (fil.name, steg)
        for fil in sorted(ARBETSFLODEN.glob("*.yml"))
        for steg in _stegen(fil)
        if str(steg.get("uses", "")).startswith(SETUP_UV)
    ]


def _versionerna_i_arbetsfloden() -> set[str]:
    return {str(steg.get("with", {}).get("version", "")) for _, steg in _setup_uv_stegen()}


def test_arbetsfloden_anvander_setup_uv() -> None:
    assert _setup_uv_stegen()


@pytest.mark.parametrize(("flodet", "steget"), _setup_uv_stegen())
def test_setup_uv_ar_last_till_en_version(flodet: str, steget: dict[str, Any]) -> None:
    versionen = str(steget.get("with", {}).get("version", ""))

    assert re.fullmatch(r"\d+\.\d+\.\d+", versionen), f"{flodet}: {steget}"


def test_alla_arbetsfloden_har_samma_version_av_uv() -> None:
    assert len(_versionerna_i_arbetsfloden()) == 1, _versionerna_i_arbetsfloden()


def test_required_version_ar_den_lagsta_versionen_och_samma_som_i_ci() -> None:
    """En för gammal uv stannar med ett fel i stället för att skriva om `uv.lock`."""
    kravet = _pyproject()["tool"]["uv"].get("required-version")

    assert kravet == f">={min(_versionerna_i_arbetsfloden())}", kravet


def test_mypy_kontrollerar_skripten() -> None:
    """Regel 8 i `CLAUDE.md` gäller skripten också (T285)."""
    assert "scripts" in _pyproject()["tool"]["mypy"]["files"]


def _las_in_med_datorns_python(skriptet: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            str(DATORNS_PYTHON),
            "-I",
            "-c",
            f"import sys; sys.path.insert(0, 'scripts'); import {skriptet}",
        ],
        cwd=ROT,
        env={"PATH": os.environ.get("PATH", "")},
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


@pytest.mark.skipif(not DATORNS_PYTHON.exists(), reason="datorn saknar /usr/bin/python3")
@pytest.mark.parametrize("skriptet", SKRIPTEN_MED_DATORNS_PYTHON)
def test_skripten_gar_att_lasa_in_med_datorns_python(skriptet: str) -> None:
    """T285: typerna som mypy kräver får inte bryta skripten i Python 3.9."""
    resultat = _las_in_med_datorns_python(skriptet)

    assert resultat.returncode == 0, resultat.stderr
