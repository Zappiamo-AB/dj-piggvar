"""`make check-dok` för ändringar som bara rör dokument (T325, T466, research R47 punkt 2).

Målet kör `lint`, `kravmatrisgrind`, `arkitekturgrind` och testet för unika uppgifts-id, och inget
annat, för ändringar som bara rör `specs/`, `docs/` och `CLAUDE.md`. Arkitekturgrinden läser
`tasks.md` för att se om ett undantag har gått ut (research R66 punkt 3.3). När CI bara kör
målet prövas i `test_push_med_bara_dokument.py`. Kommandona prövas med `make -n`, som skriver ut
kommandona utan att köra dem.
"""

import os
import subprocess
from collections import Counter
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
MALET = "check-dok"
TESTET_FOR_UNIKA_ID = "tests/unit/test_uppgifter.py::test_uppgifts_id_ar_unika_i_alla_specar"

GRINDARNA = ("lint", "kravmatrisgrind", "arkitekturgrind")

# Variabler som en yttre make sätter, och som annars skulle följa med till underprocessen.
MAKES_VARIABLER = ("MAKEFLAGS", "MFLAGS", "MAKELEVEL")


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


def _utover(kommandon: list[str], malen: list[str]) -> list[str]:
    """Kommandona som finns kvar när målens kommandon har räknats bort, ett för ett."""
    return list((Counter(kommandon) - Counter(malen)).elements())


def _kor_testet_for_unika_id(kommando: str) -> bool:
    return "pytest" in kommando and TESTET_FOR_UNIKA_ID in kommando


@pytest.mark.parametrize("grinden", GRINDARNA)
def test_check_dok_kor_lint_och_grindarna(grinden: str) -> None:
    assert _utover(_kommandona(grinden), _kommandona(MALET)) == []


def test_check_dok_kor_testet_for_unika_uppgifts_id_och_inget_annat() -> None:
    ovriga = _utover(_kommandona(MALET), _kommandona(*GRINDARNA))

    assert len(ovriga) == 1, ovriga
    assert _kor_testet_for_unika_id(ovriga[0]), ovriga
