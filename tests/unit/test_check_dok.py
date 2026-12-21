"""`make check-dok` för ändringar som bara rör dokument (T325, research R47 punkt 2).

Målet kör `lint`, `kravmatrisgrind` och testet för unika uppgifts-id, och inget annat, för
ändringar som bara rör `specs/`, `docs/` och `CLAUDE.md`. Hela `make check` körs i CI före
merge som förut. Kommandona prövas med `make -n`, som skriver ut kommandona utan att köra dem.
"""

import os
import re
import subprocess
from collections import Counter
from pathlib import Path

ROT = Path(__file__).resolve().parents[2]
MAKEFILE = ROT / "Makefile"
MALET = "check-dok"
TESTET_FOR_UNIKA_ID = "tests/unit/test_uppgifter.py::test_uppgifts_id_ar_unika_i_alla_specar"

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


def _utover(kommandon: list[str], malen: list[str]) -> list[str]:
    """Kommandona som finns kvar när målens kommandon har räknats bort, ett för ett."""
    return list((Counter(kommandon) - Counter(malen)).elements())


def _kor_testet_for_unika_id(kommando: str) -> bool:
    return "pytest" in kommando and TESTET_FOR_UNIKA_ID in kommando


def test_check_dok_kor_lint_och_kravmatrisgrind() -> None:
    lint_och_grind = _kommandona("lint", "kravmatrisgrind")

    assert _utover(lint_och_grind, _kommandona(MALET)) == []


def test_check_dok_kor_testet_for_unika_uppgifts_id_och_inget_annat() -> None:
    ovriga = _utover(_kommandona(MALET), _kommandona("lint", "kravmatrisgrind"))

    assert len(ovriga) == 1, ovriga
    assert _kor_testet_for_unika_id(ovriga[0]), ovriga


def test_check_dok_syns_i_make_help() -> None:
    svar = _make("help")

    malen = [rad.split()[0] for rad in svar.stdout.splitlines() if rad.strip()]
    assert MALET in malen, svar.stdout
