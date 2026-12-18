"""End-to-end-testerna körs i Chromium och Firefox (T254, research R39).

Webbläsarna väljs på ett ställe, i pytests inställningar i `pyproject.toml`, så insamlingen
utan egna flaggor ska visa varje e2e-test med `[chromium]` och `[firefox]`. Mobiltestet
(`tests/e2e/test_mobil.py`, SC-012) väljer själv WebKit och Chromium och körs inte en gång
per `--browser`, eftersom Playwrights Firefox inte kan efterlikna en mobil (R39 punkt 1).
"""

import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
MOBILTESTET = "tests/e2e/test_mobil.py"
WEBBLASARE = {"chromium", "firefox"}


def _insamlade_tester() -> list[str]:
    """Id:t för varje e2e-test, som `uv run pytest tests/e2e --collect-only -q` visar dem."""
    svar = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/e2e", "--collect-only", "-q", "-p", "no:cov"],
        cwd=ROT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [rad for rad in svar.stdout.splitlines() if "::" in rad]


def _delar(test_id: str) -> tuple[str, set[str]]:
    """`fil::test[chromium-klubb]` blir ("fil::test", {"chromium", "klubb"})."""
    traff = re.fullmatch(r"(.+?)(?:\[(.*)\])?", test_id)
    assert traff is not None
    parametrar = traff.group(2) or ""
    return traff.group(1), set(parametrar.split("-"))


@pytest.fixture(scope="module")
def webblasare_per_test() -> dict[str, set[str]]:
    """Webbläsarna som varje e2e-test (utan sina övriga parametrar) samlas in för."""
    per_test: dict[str, set[str]] = defaultdict(set)
    for test_id in _insamlade_tester():
        namn, parametrar = _delar(test_id)
        per_test[namn].update(parametrar & (WEBBLASARE | {"webkit"}))
    return dict(per_test)


def test_varje_e2e_test_kors_i_chromium_och_firefox(
    webblasare_per_test: dict[str, set[str]],
) -> None:
    saknade_per_test = {
        namn: sorted(WEBBLASARE - webblasare)
        for namn, webblasare in webblasare_per_test.items()
        if not namn.startswith(MOBILTESTET)
    }
    saknar = {namn: saknade for namn, saknade in saknade_per_test.items() if saknade}
    assert saknar == {}, "e2e-tester som inte körs i både Chromium och Firefox"


def test_mobiltestet_kors_inte_en_gang_per_browser(
    webblasare_per_test: dict[str, set[str]],
) -> None:
    mobiltester = {
        namn: webblasare
        for namn, webblasare in webblasare_per_test.items()
        if namn.startswith(MOBILTESTET)
    }
    assert mobiltester, "mobiltestet samlades inte in"
    assert all(webblasare == {"chromium", "webkit"} for webblasare in mobiltester.values())
