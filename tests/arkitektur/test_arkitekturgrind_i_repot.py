"""Arkitekturgrinden i repot: Make-målen, CI, beroendena och baslinjen (T272–T276, T281).

`make arkitekturgrind` körs av `make check` och i CI direkt efter import-linter (research R42
punkt 5 och 11), och grinden lyckas på `main` mot baslinjen (spec 002 US4, *Independent Test*).
Jobbet med grinden i CI hämtar hela gitloggen för historiken (R42 punkt 13), baslinjen
uppdateras med `make arkitekturbaslinje` (T281) och `make spar <scenario>` skriver spåret
(spec 002 US4 scenario 5).

Inget testnamn här får innehålla scenariot som `make spar` kör, eftersom spårningen då skulle
köra testet som kör spårningen.
"""

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml

ROT = Path(__file__).resolve().parents[2]
MAKEFILE = ROT / "Makefile"
CI = ROT / ".github" / "workflows" / "ci.yml"
BASLINJEN = ROT / "config" / "arkitektur-baslinje.json"
UTCHECKNING = "actions/checkout@"

# Historikens trösklar i baslinjen (research R42 punkt 4).
HISTORIKENS_TROSKLAR = [("fonster", 200), ("min_commits_par", 5), ("min_commits_testfil", 20)]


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


def _receptet(malet: str) -> list[str]:
    """Raderna i målets recept, de indragna raderna direkt efter målets rad."""
    rader = _makefile().splitlines()
    malets_rad = [nummer for nummer, rad in enumerate(rader) if rad.startswith(f"{malet}:")]
    assert malets_rad, f"målet {malet} finns inte i Makefile"
    recept = []
    for rad in rader[malets_rad[0] + 1 :]:
        if not rad.startswith("\t"):
            break
        recept.append(rad.strip())
    return recept


def _utcheckningen_i_jobbet(jobb: str) -> dict[str, Any]:
    stegen = yaml.safe_load(CI.read_text(encoding="utf-8"))["jobs"][jobb]["steps"]
    utcheckningar = [steg for steg in stegen if str(steg.get("uses", "")).startswith(UTCHECKNING)]
    assert len(utcheckningar) == 1, utcheckningar
    steget: dict[str, Any] = utcheckningar[0]
    return steget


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


# --- Historiken, uppdateringen av baslinjen och spårningen (T274, T275, T281) ---------------


@pytest.mark.parametrize("malet", ["arkitekturbaslinje", "spar"])
def test_de_nya_malen_finns_i_makefile_med_hjalptext(malet: str) -> None:
    assert re.search(rf"^{malet}:.*## \S", _makefile(), flags=re.MULTILINE)
    assert malet in _forutsattningar(r"\.PHONY")


def test_arkitekturbaslinje_skriver_baslinjen_med_skriptet() -> None:
    recept = " ".join(_receptet("arkitekturbaslinje"))

    assert "scripts/arkitekturmatt.py" in recept
    assert "--skriv-baslinjen" in recept


def test_makefile_skriver_inte_baslinjen_med_omdirigering() -> None:
    assert "> config/arkitektur-baslinje.json" not in _makefile()


def test_ci_hamtar_hela_gitloggen_i_jobbet_med_arkitekturgrinden() -> None:
    utcheckningen = _utcheckningen_i_jobbet("kvalitet")

    assert utcheckningen.get("with", {}).get("fetch-depth") == 0, utcheckningen


@pytest.mark.parametrize(("nyckel", "varde"), HISTORIKENS_TROSKLAR)
def test_baslinjen_har_historikens_trosklar(nyckel: str, varde: int) -> None:
    baslinjen = json.loads(BASLINJEN.read_text(encoding="utf-8"))

    assert baslinjen["historik"][nyckel] == varde


# Anrop som `make spar us2_s1` ska skriva: (anroparen, den anropade funktionen eller metoden).
ANROPEN_I_US2_S1 = [
    ("ingangar", "djpiggvar.forfragningar.ta_emot_forfragan"),
    ("forfragningar", "djpiggvar.prissattning.Prisberakning.rakna_ut"),
]


@pytest.fixture(scope="module")
def make_spar() -> subprocess.CompletedProcess[str]:
    """Spåret för us2_s1 i repot, kört en gång för alla anropen."""
    return subprocess.run(
        ["make", "spar", "us2_s1"],
        cwd=ROT,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )


@pytest.mark.parametrize(("anroparen", "funktionen"), ANROPEN_I_US2_S1)
@pytest.mark.scenario("002", "us4_s5")
def test_us4_s5_make_spar_skriver_anropen_mellan_kontexterna(
    anroparen: str, funktionen: str, make_spar: subprocess.CompletedProcess[str]
) -> None:
    assert make_spar.returncode == 0, make_spar.stdout + make_spar.stderr
    rader = [
        rad
        for rad in make_spar.stdout.splitlines()
        if re.search(re.escape(funktionen) + r"\b", rad)
    ]
    assert rader, make_spar.stdout
    assert any(
        re.search(rf"\b{anroparen}\b", rad) and re.search(r"\b\d+\b", rad) for rad in rader
    ), make_spar.stdout
