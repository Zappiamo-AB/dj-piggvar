"""End-to-end i en autonom session (T207, research R34, *End-to-end och CodeScene i sandlådan*).

Sandlådan låter testservern lyssna bara på en fast port, som profilen ger sessionen i
`DJPIGGVAR_E2E_PORT`. WebKit läses från CI, så `make e2e` väljer webbläsare med `E2E_URVAL`,
som blir pytests `-k`. Kommandona prövas med `make -n`, som skriver ut dem utan att köra dem,
som i `test_check_dok.py`.
"""

import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "e2e"))

from serverport import serverns_port

ROT = Path(__file__).resolve().parents[2]

# Variabler som en yttre make sätter, och som annars skulle följa med till underprocessen.
MAKES_VARIABLER = ("MAKEFLAGS", "MFLAGS", "MAKELEVEL")


@pytest.mark.parametrize("miljo", [{}, {"DJPIGGVAR_E2E_PORT": ""}])
def test_utan_port_i_miljon_tar_testservern_en_ledig_port(miljo: dict[str, str]) -> None:
    assert serverns_port(miljo) == 0


def test_testservern_lyssnar_pa_porten_i_miljon() -> None:
    assert serverns_port({"DJPIGGVAR_E2E_PORT": "8765"}) == 8765


def _miljo(urval: str | None) -> dict[str, str]:
    """Miljön utan yttre make, med `E2E_URVAL` som sessionens profil sätter den."""
    miljo = {namn: varde for namn, varde in os.environ.items() if namn not in MAKES_VARIABLER}
    miljo.pop("E2E_URVAL", None)
    if urval is not None:
        miljo["E2E_URVAL"] = urval
    return miljo


def _e2e_kommandot(urval: str | None) -> list[str]:
    """Pytest-kommandot som `make e2e` skulle köra, uppdelat i argument."""
    svar = subprocess.run(
        ["make", "--no-print-directory", "-n", "e2e"],
        cwd=ROT,
        env=_miljo(urval),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert svar.returncode == 0, svar.stdout + svar.stderr
    rader = [rad for rad in svar.stdout.splitlines() if "pytest tests/e2e" in rad]
    assert len(rader) == 1, svar.stdout
    return shlex.split(rader[0])


def _urvalet(argument: list[str]) -> str:
    assert argument.count("-k") == 1, argument
    return argument[argument.index("-k") + 1]


def test_make_e2e_valjer_webblasare_med_e2e_urval() -> None:
    assert _urvalet(_e2e_kommandot("not webkit")) == "not webkit"


def test_make_e2e_utan_urval_kor_alla_webblasare() -> None:
    assert "-k" not in _e2e_kommandot(None)
