"""`make check-dok` för ändringar som bara rör dokument (T325, research R47 punkt 2).

Målet kör `lint` och `kravmatrisgrind`, och inget annat, för ändringar som bara rör `specs/`,
`docs/` och `CLAUDE.md`. Hela `make check` körs i CI före merge som förut. Kommandona prövas
med `make -n`, som skriver ut kommandona utan att köra dem.
"""

import os
import re
import subprocess
from pathlib import Path

ROT = Path(__file__).resolve().parents[2]
MAKEFILE = ROT / "Makefile"
MALET = "check-dok"

# Variabler som en yttre make sätter, och som annars skulle följa med till underprocessen.
MAKES_VARIABLER = ("MAKEFLAGS", "MFLAGS", "MAKELEVEL")


def _makefile() -> str:
    return MAKEFILE.read_text(encoding="utf-8")


def _phony() -> list[str]:
    traff = re.search(r"^\.PHONY:(.*)$", _makefile(), flags=re.MULTILINE)
    assert traff is not None, ".PHONY finns inte i Makefile"
    return traff.group(1).split()


def _miljo_utan_yttre_make() -> dict[str, str]:
    return {namn: varde for namn, varde in os.environ.items() if namn not in MAKES_VARIABLER}


def _make(*argument: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["make", "--no-print-directory", *argument],
        cwd=ROT,
        env=_miljo_utan_yttre_make(),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def _kommandona(*malen: str) -> list[str]:
    """Kommandona som make skulle köra för målen, utan att köra dem."""
    svar = _make("-n", *malen)
    assert svar.returncode == 0, svar.stdout + svar.stderr
    return svar.stdout.splitlines()


def test_check_dok_finns_i_makefile_med_hjalptext() -> None:
    assert re.search(rf"^{MALET}:.*## \S", _makefile(), flags=re.MULTILINE)
    assert MALET in _phony()


def test_check_dok_kor_lint_och_kravmatrisgrind_och_inget_annat() -> None:
    assert _kommandona(MALET) == _kommandona("lint", "kravmatrisgrind")


def test_check_dok_syns_i_make_help() -> None:
    svar = _make("help")

    malen = [rad.split()[0] for rad in svar.stdout.splitlines() if rad.strip()]
    assert MALET in malen, svar.stdout
