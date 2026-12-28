"""End-to-end-testerna körs i Chromium och Firefox (T254, research R39).

Webbläsarna väljs på ett ställe, i pytests inställningar i `pyproject.toml`, så insamlingen
utan egna flaggor ska visa varje e2e-test med `[chromium]` och `[firefox]`. Mobiltestet
(`tests/e2e/test_mobil.py`, SC-012) väljer själv WebKit och Chromium och körs inte en gång
per `--browser`, eftersom Playwrights Firefox inte kan efterlikna en mobil (R39 punkt 1).
Ett mobiltest får köras i bara en av dem, som T386:s test som bara gäller WebKit, men har
alltid motorn i sitt id, och minst ett mobiltest körs i båda. Motorn i id:t behövs för att
sandlådans urval `-k "not webkit"` ska välja bort varje test som startar WebKit.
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
MOBILMOTORER = {"chromium", "webkit"}


def _insamlade_tester(*urval: str) -> list[str]:
    """Id:t för varje e2e-test, som `uv run pytest tests/e2e --collect-only -q` visar dem.

    `urval` är extra flaggor till pytest, till exempel `-k "not webkit"` som i sandlådan.
    """
    svar = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/e2e",
            "--collect-only",
            "-q",
            "-p",
            "no:cov",
            *urval,
        ],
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


def _mobiltester(webblasare_per_test: dict[str, set[str]]) -> dict[str, set[str]]:
    """Webbläsarna för varje test i mobiltestets fil."""
    return {
        namn: webblasare
        for namn, webblasare in webblasare_per_test.items()
        if namn.startswith(MOBILTESTET)
    }


def test_mobiltestet_kors_inte_en_gang_per_browser(
    webblasare_per_test: dict[str, set[str]],
) -> None:
    mobiltester = _mobiltester(webblasare_per_test)
    assert mobiltester, "mobiltestet samlades inte in"
    utanfor_mobilmotorerna = {
        namn: sorted(webblasare - MOBILMOTORER)
        for namn, webblasare in mobiltester.items()
        if webblasare - MOBILMOTORER
    }
    assert utanfor_mobilmotorerna == {}, "mobiltester utanför Chromium och WebKit"
    utan_motor = sorted(namn for namn, webblasare in mobiltester.items() if not webblasare)
    assert utan_motor == [], "mobiltester utan motorn i sitt id"
    assert MOBILMOTORER in mobiltester.values(), "inget mobiltest körs i både Chromium och WebKit"


def test_urvalet_utan_webkit_samlar_bara_in_chromium_och_firefox() -> None:
    """Sandlådan kör `make e2e` med `E2E_URVAL="not webkit"`, eftersom WebKit inte fungerar där
    (`scripts/agentprofil.py`, `docs/autonomt.md`). Ett test vars id saknar motorn kommer med i
    urvalet även om det startar WebKit, så varje test som samlas in ska ha Chromium eller
    Firefox i sitt id."""
    utan_motor = [
        test_id
        for test_id in _insamlade_tester("-k", "not webkit")
        if not _delar(test_id)[1] & WEBBLASARE
    ]
    assert utan_motor == [], "tester i urvalet utan webkit som inte körs i Chromium eller Firefox"
