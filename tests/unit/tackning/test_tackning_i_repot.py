"""Täckningen och kravmatrisen i repot: Make-målen, baslinjen, markören och underprocesserna.

T288, T289, spec 002 US5, FR-011–FR-016 och research R43. Make-målen står i `CLAUDE.md`
och ordlistan, och `make tackningsgrind` ingår i `make check`. Underprocesserna prövas
genom att köra ett skript i `scripts/` med coverage.py och repots inställningar i
`pyproject.toml`, så som testerna i `tests/unit/` kör skripten.
"""

import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[3]
MAKEFILE = ROT / "Makefile"
BASLINJEN = ROT / "config" / "tackning-baslinje.json"
SKRIPTET = ROT / "scripts" / "uppgifter.py"
DATORNS_PYTHON = Path("/usr/bin/python3")

# Miljövariabler som annars skulle låta coverage.py i testprocessen mäta körningen också.
COVERAGE_VARIABLER = ("COVERAGE_", "COV_CORE_")


def _makefile() -> str:
    return MAKEFILE.read_text(encoding="utf-8")


def _forutsattningar(malet: str) -> list[str]:
    """Målen som står efter kolonet på målets rad i Makefile, före `##`."""
    traff = re.search(rf"^{malet}:([^#\n]*)", _makefile(), flags=re.MULTILINE)
    assert traff is not None, f"målet {malet} finns inte i Makefile"
    return traff.group(1).split()


def _receptet(malet: str) -> str:
    """Raderna i målets recept, de indragna raderna direkt efter målets rad."""
    traff = re.search(rf"^{malet}:.*\n((?:\t.*\n)*)", _makefile(), flags=re.MULTILINE)
    assert traff is not None, f"målet {malet} finns inte i Makefile"
    return traff.group(1)


def _pyproject() -> dict[str, object]:
    return tomllib.loads((ROT / "pyproject.toml").read_text(encoding="utf-8"))


def _miljo_utan_coverage() -> dict[str, str]:
    return {
        namn: varde for namn, varde in os.environ.items() if not namn.startswith(COVERAGE_VARIABLER)
    }


def _coverage(kommandot: str, datafil: Path, *argument: str) -> str:
    """Kör coverage.py med repots inställningar och svarar med utskriften."""
    resultat = subprocess.run(
        [
            sys.executable,
            "-m",
            "coverage",
            kommandot,
            f"--rcfile={ROT / 'pyproject.toml'}",
            f"--data-file={datafil}",
            *argument,
        ],
        cwd=ROT,
        env=_miljo_utan_coverage(),
        capture_output=True,
        text=True,
        check=False,
    )
    return resultat.stdout


def _matta_underprocessen(tolken: Path, katalog: Path) -> list[str]:
    """Filerna med körda rader när ett program kör `uppgifter.py --help` med tolken."""
    drivare = katalog / "drivare.py"
    drivare.write_text(
        f"import subprocess\nsubprocess.run([r'{tolken}', r'{SKRIPTET}', '--help'], check=True)\n",
        encoding="utf-8",
    )
    datafil = katalog / ".coverage"
    _coverage("run", datafil, str(drivare))
    _coverage("combine", datafil, str(katalog))
    filerna = json.loads(_coverage("json", datafil, "-o", "-") or "{}").get("files", {})
    return [fil for fil, data in filerna.items() if data["summary"]["covered_lines"] > 0]


@pytest.mark.parametrize("malet", ["tackning", "tackningsgrind", "tackningsbaslinje", "kravmatris"])
def test_malet_finns_i_makefile_med_hjalptext(malet: str) -> None:
    assert re.search(rf"^{malet}:.*## \S", _makefile(), flags=re.MULTILINE)
    assert malet in _forutsattningar(r"\.PHONY")


def test_make_check_kor_tackningsgrinden() -> None:
    assert "tackningsgrind" in _forutsattningar("check")


def test_tackningsbaslinje_skriver_baslinjen_med_skriptet() -> None:
    receptet = _receptet("tackningsbaslinje")

    assert "scripts/tackning.py" in receptet
    assert "--skriv-baslinjen" in receptet


def test_makefile_skriver_inte_baslinjen_med_omdirigering() -> None:
    assert "> config/tackning-baslinje.json" not in _makefile()


def test_baslinjen_har_totalen_med_en_decimal() -> None:
    baslinjen = json.loads(BASLINJEN.read_text(encoding="utf-8"))

    assert isinstance(baslinjen["total"], float)
    assert round(baslinjen["total"], 1) == baslinjen["total"]


def test_markoren_scenario_ar_registrerad() -> None:
    """FR-016: annars varnar pytest för en okänd markör i varje märkt test."""
    markorerna = _pyproject()["tool"]["pytest"]["ini_options"]["markers"]  # type: ignore[index]

    assert any(markor.startswith("scenario") for markor in markorerna), markorerna


def test_scripts_ar_en_kalla_for_tackningen() -> None:
    kallorna = _pyproject()["tool"]["coverage"]["run"]["source"]  # type: ignore[index]

    assert "scripts" in kallorna, kallorna
    assert "src/djpiggvar" in kallorna, kallorna


@pytest.mark.scenario("002", "us5_s2")
def test_002_us5_s2_skript_i_en_underprocess_med_projektets_python_mats(
    tmp_path: Path,
) -> None:
    filerna = _matta_underprocessen(Path(sys.executable), tmp_path)

    assert "scripts/uppgifter.py" in filerna, filerna


@pytest.mark.skipif(not DATORNS_PYTHON.exists(), reason="datorn saknar /usr/bin/python3")
def test_skript_som_kors_med_datorns_python_mats_inte(tmp_path: Path) -> None:
    """Edge case i spec 002 US5 och research R43 punkt 2."""
    filerna = _matta_underprocessen(DATORNS_PYTHON, tmp_path)

    assert "scripts/uppgifter.py" not in filerna, filerna


def test_kravmatrisen_lyckas_pa_repot_utan_tester_med_id_i_namnet_utan_markning(
    tmp_path: Path,
) -> None:
    """SC-005 och FR-016: varje test med ett scenario-id i namnet har en märkning."""
    resultat = subprocess.run(
        [
            sys.executable,
            str(ROT / "scripts" / "kravmatris.py"),
            "--rot",
            str(ROT),
            "--data",
            str(tmp_path),
        ],
        cwd=ROT,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )

    assert resultat.returncode == 0, resultat.stdout + resultat.stderr
    utan_markning = [rad for rad in resultat.stdout.splitlines() if "ingen märkning" in rad]
    assert not utan_markning, utan_markning


def test_matningen_av_typescript_ar_inte_ett_skript() -> None:
    """Mätningen är testinfrastruktur under `tests/e2e/`, som `bevis()`, så att den inte
    räknas som källkod i täckningen (research R43 punkt 3, ägarens beslut 2026-12-20)."""
    assert not (ROT / "scripts" / "e2e_typescript.py").exists()


@pytest.mark.parametrize("filen", ["Makefile", ".github/workflows/ci.yml"])
def test_e2e_laddar_inte_matningen_med_p(filen: str) -> None:
    """`tests/e2e/conftest.py` registrerar mätningen, så e2e behöver inte `-p e2e_typescript`."""
    assert "e2e_typescript" not in (ROT / filen).read_text(encoding="utf-8")
