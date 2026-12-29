"""`make help` visar alla mål i `Makefile` som har en hjälptext (T399, research R60 punkt 5).

En hjälptext står efter `##` på målets rad. Målen läses här ur `Makefile` utan antaganden om
vilka tecken ett namn får ha, så att ett mål som `e2e` inte faller bort (issue #180).
"""

import os
import re
import subprocess
from pathlib import Path

ROT = Path(__file__).resolve().parents[2]
MAKEFILE = ROT / "Makefile"

# Variabler som en yttre make sätter, och som annars skulle följa med till underprocessen.
MAKES_VARIABLER = ("MAKEFLAGS", "MFLAGS", "MAKELEVEL")


def _makefile() -> str:
    return MAKEFILE.read_text(encoding="utf-8")


def _malen_med_hjalptext() -> list[str]:
    malen = re.findall(r"^([^\s#:]+):.*## \S", _makefile(), flags=re.MULTILINE)
    assert malen, "inget mål i Makefile har en hjälptext"
    return malen


def _phony() -> list[str]:
    traff = re.search(r"^\.PHONY:(.*)$", _makefile(), flags=re.MULTILINE)
    assert traff is not None, ".PHONY finns inte i Makefile"
    return traff.group(1).split()


def _malen_i_make_help() -> list[str]:
    """Det första ordet på varje rad som `make help` skriver ut."""
    svar = subprocess.run(
        ["make", "--no-print-directory", "help"],
        cwd=ROT,
        env={namn: varde for namn, varde in os.environ.items() if namn not in MAKES_VARIABLER},
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    return [rad.split()[0] for rad in svar.stdout.splitlines() if rad.strip()]


def test_make_help_visar_alla_mal_med_hjalptext() -> None:
    assert set(_malen_i_make_help()) == set(_malen_med_hjalptext())


def test_alla_mal_med_hjalptext_star_i_phony() -> None:
    assert set(_malen_med_hjalptext()) - set(_phony()) == set()
