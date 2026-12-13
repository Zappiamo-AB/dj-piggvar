"""Varje katalog med tester under tests/ körs av Makefile och av CI (T225).

En katalog som inte står i något pytest-kommando körs aldrig, och det märks inte:
testerna där är varken röda eller gröna.
"""

from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
TESTER = ROT / "tests"
MAKEFILE = ROT / "Makefile"
ARBETSFLODEN = ROT / ".github" / "workflows"

# tests/smoke prövar den driftsatta sajten och körs bara av deploy.yml efter driftsättning.
UNDANTAG_I_MAKEFILE = {"smoke"}


def _kataloger_med_testfiler() -> list[str]:
    return sorted(
        katalog.name
        for katalog in TESTER.iterdir()
        if katalog.is_dir() and any(katalog.rglob("test_*.py"))
    )


def _raden_kor_pytest(rad: str) -> bool:
    return "pytest" in rad.split()


def _delar_av_sokvagen(ordet: str) -> list[str]:
    return ordet.rstrip("/").split("/")


def _ar_katalog_direkt_under_tests(ordet: str) -> bool:
    delar = _delar_av_sokvagen(ordet)
    return len(delar) == 2 and delar[0] == "tests"


def _kataloger_i_raden(rad: str) -> set[str]:
    """Namnen på de kataloger direkt under tests/ som står som ord i raden."""
    return {
        _delar_av_sokvagen(ordet)[1]
        for ordet in rad.split()
        if _ar_katalog_direkt_under_tests(ordet)
    }


def _kataloger_som_pytest_kor(rader: list[str]) -> set[str]:
    """Namnen på de kataloger under tests/ som står som argument till pytest."""
    kataloger: set[str] = set()
    for rad in rader:
        if _raden_kor_pytest(rad):
            kataloger.update(_kataloger_i_raden(rad))
    return kataloger


def _recept_i_makefile() -> list[str]:
    rader = MAKEFILE.read_text(encoding="utf-8").splitlines()
    return [rad for rad in rader if rad.startswith("\t")]


def _rader_i_arbetsfloden() -> list[str]:
    rader: list[str] = []
    for fil in sorted(ARBETSFLODEN.glob("*.yml")):
        rader.extend(fil.read_text(encoding="utf-8").splitlines())
    return rader


def test_det_finns_kataloger_med_testfiler() -> None:
    assert "arkitektur" in _kataloger_med_testfiler()


@pytest.mark.parametrize(
    "katalog", [k for k in _kataloger_med_testfiler() if k not in UNDANTAG_I_MAKEFILE]
)
def test_katalogen_med_tester_kors_av_ett_mal_i_makefile(katalog: str) -> None:
    assert katalog in _kataloger_som_pytest_kor(_recept_i_makefile()), (
        f"tests/{katalog} har testfiler men körs inte av något mål i Makefile"
    )


@pytest.mark.parametrize("katalog", _kataloger_med_testfiler())
def test_katalogen_med_tester_kors_av_ett_steg_i_ci(katalog: str) -> None:
    assert katalog in _kataloger_som_pytest_kor(_rader_i_arbetsfloden()), (
        f"tests/{katalog} har testfiler men körs inte av något steg i .github/workflows/"
    )


def test_undantagen_i_makefile_ar_kataloger_med_tester() -> None:
    """Ett undantag för en katalog som inte finns längre ska tas bort, inte ligga kvar."""
    assert set(_kataloger_med_testfiler()) >= UNDANTAG_I_MAKEFILE
