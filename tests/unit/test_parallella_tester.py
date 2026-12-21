"""Parallella enhets- och arkitekturtester med pytest-xdist (T324, research R47 punkt 1).

`pytest-xdist` är ett utvecklingsberoende, och `make test` kör `tests/unit` och
`tests/arkitektur` med `-n auto` och de andra nivåerna i följd som förut. Täckningen med
`--cov-context=test` ska ge samma resultat som förut: kravmatrisen läser vilket test som
körde varje rad ur kontexterna (`<nod-id>|run`), så de prövas här i en underprocess som kör
ett litet testprojekt med två arbetare.
"""

import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import coverage
import pytest

ROT = Path(__file__).resolve().parents[2]
MAKEFILE = ROT / "Makefile"
PARALLELLT = "-n auto"
PARALLELLA_NIVAER = ["unit", "arkitektur"]
NIVAER_I_FOLJD = ["integration", "infra", "innehall"]

# Miljövariabler som annars skulle låta coverage.py i testprocessen mäta körningen också.
COVERAGE_VARIABLER = ("COVERAGE_", "COV_CORE_")

MODULEN = """def dubbla(tal: int) -> int:
    return tal * 2


def halvera(tal: int) -> int:
    return tal // 2
"""

TESTERNA = """from modulen import dubbla, halvera


def test_dubbla() -> None:
    assert dubbla(2) == 4


def test_halvera() -> None:
    assert halvera(4) == 2
"""

KONTEXTERNA = {"test_prov.py::test_dubbla|run", "test_prov.py::test_halvera|run"}


def _utvecklingsberoendena() -> list[str]:
    innehall = tomllib.loads((ROT / "pyproject.toml").read_text(encoding="utf-8"))
    beroenden: list[str] = innehall["dependency-groups"]["dev"]
    return beroenden


def _paketnamnet(beroende: str) -> str:
    """Namnet före versionen och tilläggen, `pytest-cov>=6.0` blir `pytest-cov`."""
    return re.split(r"[\s<>=!~\[;]", beroende, maxsplit=1)[0]


def _raden_som_kor_nivan(niva: str) -> str:
    """Raden i receptet för `make test` som kör pytest på `tests/<niva>`."""
    traff = re.search(r"^test:.*\n((?:\t.*\n)*)", MAKEFILE.read_text(encoding="utf-8"), re.M)
    assert traff is not None, "målet test finns inte i Makefile"
    rader = [rad for rad in traff.group(1).splitlines() if f"pytest tests/{niva} " in rad]
    assert len(rader) == 1, f"make test ska köra tests/{niva} på en rad: {rader}"
    return rader[0]


def _miljo_utan_coverage() -> dict[str, str]:
    return {
        namn: varde for namn, varde in os.environ.items() if not namn.startswith(COVERAGE_VARIABLER)
    }


def _skriv_testprojektet(katalog: Path) -> None:
    (katalog / "modulen.py").write_text(MODULEN, encoding="utf-8")
    (katalog / "test_prov.py").write_text(TESTERNA, encoding="utf-8")
    (katalog / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")


def _kor_med_tackning_i_tva_arbetare(katalog: Path) -> subprocess.CompletedProcess[str]:
    """Kör testprojektet med två arbetare och täckning per test, som `make test` gör."""
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-n",
            "2",
            "--cov=modulen",
            "--cov-context=test",
            "--cov-report=",
            "-p",
            "no:cacheprovider",
        ],
        cwd=katalog,
        env=_miljo_utan_coverage() | {"COVERAGE_FILE": str(katalog / ".coverage")},
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def _kontexterna(datafil: Path) -> set[str]:
    datan = coverage.CoverageData(basename=str(datafil))
    datan.read()
    return datan.measured_contexts()


def test_pytest_xdist_ar_ett_utvecklingsberoende() -> None:
    namnen = [_paketnamnet(beroende) for beroende in _utvecklingsberoendena()]

    assert "pytest-xdist" in namnen


@pytest.mark.parametrize("niva", PARALLELLA_NIVAER)
def test_make_test_kor_nivan_parallellt(niva: str) -> None:
    assert PARALLELLT in _raden_som_kor_nivan(niva)


@pytest.mark.parametrize("niva", NIVAER_I_FOLJD)
def test_make_test_kor_de_andra_nivaerna_i_foljd(niva: str) -> None:
    raden = _raden_som_kor_nivan(niva)

    assert " -n " not in raden
    assert "--numprocesses" not in raden


def test_tackningen_med_xdist_har_en_kontext_per_test(tmp_path: Path) -> None:
    _skriv_testprojektet(tmp_path)

    svar = _kor_med_tackning_i_tva_arbetare(tmp_path)

    assert svar.returncode == 0, svar.stdout + svar.stderr
    assert _kontexterna(tmp_path / ".coverage") >= KONTEXTERNA
