"""Arkitekturgrinden i repot: Make-målen, CI, beroendena och baslinjen (T272, T273, T276).

`make arkitekturgrind` körs av `make check` och i CI direkt efter import-linter (research R42
punkt 5 och 11), och grinden lyckas på `main` mot baslinjen (spec 002 US4, *Independent Test*).
"""

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
MAKEFILE = ROT / "Makefile"
CI = ROT / ".github" / "workflows" / "ci.yml"
BASLINJEN = ROT / "config" / "arkitektur-baslinje.json"


def _makefile() -> str:
    return MAKEFILE.read_text(encoding="utf-8")


def _forutsattningar(malet: str) -> list[str]:
    """Målen som står efter kolonet på målets rad i Makefile, före `##`."""
    traff = re.search(rf"^{malet}:([^#\n]*)", _makefile(), flags=re.MULTILINE)
    assert traff is not None, f"målet {malet} finns inte i Makefile"
    return traff.group(1).split()


def _stegnamnen_i_ci() -> list[str]:
    rader = CI.read_text(encoding="utf-8").splitlines()
    return [rad.strip().removeprefix("- name:").strip() for rad in rader if "- name:" in rad]


def _raden_efter_steget(namn: str) -> str:
    rader = [rad.strip() for rad in CI.read_text(encoding="utf-8").splitlines()]
    return rader[rader.index(f"- name: {namn}") + 1]


@pytest.mark.parametrize("malet", ["arkitekturmatt", "arkitekturgrind"])
def test_malet_finns_i_makefile_med_hjalptext(malet: str) -> None:
    assert re.search(rf"^{malet}:.*## \S", _makefile(), flags=re.MULTILINE)
    assert malet in _forutsattningar(r"\.PHONY")


def test_make_check_kor_arkitekturgrinden() -> None:
    assert "arkitekturgrind" in _forutsattningar("check")


def test_ci_kor_arkitekturgrinden_direkt_efter_import_linter() -> None:
    namnen = _stegnamnen_i_ci()

    import_linter = namnen.index("Arkitekturkontroll (import-linter)")
    assert namnen[import_linter + 1] == "Arkitekturgrind"
    assert _raden_efter_steget("Arkitekturgrind") == "run: make arkitekturgrind"


def test_grimp_ar_ett_direkt_utvecklingsberoende() -> None:
    projekt = tomllib.loads((ROT / "pyproject.toml").read_text(encoding="utf-8"))
    beroenden = projekt["dependency-groups"]["dev"]

    assert any(re.match(r"grimp\b", beroende) for beroende in beroenden), beroenden


def test_jscpd_ar_ett_utvecklingsberoende_fran_npm() -> None:
    paket = json.loads((ROT / "package.json").read_text(encoding="utf-8"))

    assert "jscpd" in paket["devDependencies"]


def test_baslinjen_har_troskeln_for_jscpd() -> None:
    baslinjen = json.loads(BASLINJEN.read_text(encoding="utf-8"))

    assert baslinjen["dubbletter"]["min_tokens"] == 50


def test_grinden_lyckas_pa_repot_mot_baslinjen() -> None:
    resultat = subprocess.run(
        [sys.executable, str(ROT / "scripts" / "arkitekturgrind.py")],
        cwd=ROT,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )

    assert resultat.returncode == 0, resultat.stdout + resultat.stderr
