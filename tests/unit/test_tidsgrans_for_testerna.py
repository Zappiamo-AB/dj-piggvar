"""Tidsgränsen för testerna (T255, research R39 punkt 5).

Mekanismen har två lager. Det inre är en tidsgräns per test med pytest-timeout, satt i pytests
inställningar i `pyproject.toml`, så att ett test som hänger fäller sig självt med namn och
stackspår och körningen går vidare. Det yttre är `timeout-minutes` på varje jobb i
`.github/workflows/` som kör tester, om pytest själv hänger.

Provet med ett test som hänger kör pytest i en underprocess med projektets inställningar.
Bara gränsen sänks, med `-o timeout=2`, så att provet inte behöver vänta ut projektets gräns.
"""

import subprocess
import sys
import time
import tomllib
from pathlib import Path

import yaml

ROT = Path(__file__).resolve().parents[2]
PROVETS_GRANS_SEKUNDER = 2
UNDERPROCESSENS_GRANS_SEKUNDER = 30
ETT_TEST_SOM_HANGER = """
import time


def test_som_hanger():
    time.sleep(600)


def test_som_kors_efterat():
    assert True
"""
KOMMANDON_SOM_KOR_TESTER = ("pytest", "make check", "make test", "make e2e")


def _pytests_installningar() -> dict[str, object]:
    innehall = tomllib.loads((ROT / "pyproject.toml").read_text(encoding="utf-8"))
    installningar: dict[str, object] = innehall["tool"]["pytest"]["ini_options"]
    return installningar


def _kor_pytest_pa(testfil: Path) -> subprocess.CompletedProcess[str]:
    """Kör pytest med projektets inställningar på en testfil utanför `tests/`."""
    kommando = [
        sys.executable,
        "-m",
        "pytest",
        str(testfil),
        "-c",
        str(ROT / "pyproject.toml"),
        "--rootdir",
        str(testfil.parent),
        "-o",
        f"timeout={PROVETS_GRANS_SEKUNDER}",
        "-p",
        "no:cacheprovider",
    ]
    try:
        return subprocess.run(
            kommando,
            cwd=testfil.parent,
            check=False,
            capture_output=True,
            text=True,
            timeout=UNDERPROCESSENS_GRANS_SEKUNDER,
        )
    except subprocess.TimeoutExpired as fel:
        raise AssertionError("testet som hänger fällde inte sig självt inom gränsen") from fel


def test_pytests_installningar_har_en_tidsgrans_per_test() -> None:
    grans = _pytests_installningar().get("timeout")
    assert grans is not None, "pytests inställningar i pyproject.toml saknar timeout"
    assert float(str(grans)) > 0


def test_ett_test_som_hanger_faller_sig_sjalvt_med_namn(tmp_path: Path) -> None:
    testfil = tmp_path / "test_prov_som_hanger.py"
    testfil.write_text(ETT_TEST_SOM_HANGER, encoding="utf-8")

    start = time.monotonic()
    svar = _kor_pytest_pa(testfil)
    tid = time.monotonic() - start

    utskrift = svar.stdout + svar.stderr
    assert svar.returncode == 1, utskrift
    assert "Timeout" in utskrift, utskrift
    assert "FAILED" in utskrift, utskrift
    assert "test_som_hanger" in utskrift, utskrift
    assert "1 failed, 1 passed" in utskrift, "körningen gick inte vidare efter testet som hängde"
    assert tid < UNDERPROCESSENS_GRANS_SEKUNDER


def _kor_tester(steg: dict[str, object]) -> bool:
    kommando = str(steg.get("run", ""))
    return any(namn in kommando for namn in KOMMANDON_SOM_KOR_TESTER)


def _jobb_som_kor_tester() -> dict[str, dict[str, object]]:
    """Varje jobb i `.github/workflows/` med ett steg som kör tester, som `fil:jobb`."""
    jobb_som_kor_tester: dict[str, dict[str, object]] = {}
    for arbetsflode in sorted((ROT / ".github" / "workflows").glob("*.yml")):
        alla_jobb = yaml.safe_load(arbetsflode.read_text(encoding="utf-8"))["jobs"]
        for namn, jobb in alla_jobb.items():
            if any(_kor_tester(steg) for steg in jobb.get("steps", [])):
                jobb_som_kor_tester[f"{arbetsflode.name}:{namn}"] = jobb
    return jobb_som_kor_tester


def test_varje_jobb_som_kor_tester_har_timeout_minutes() -> None:
    jobb_som_kor_tester = _jobb_som_kor_tester()
    assert jobb_som_kor_tester, "hittade inga jobb som kör tester"
    utan_grans = sorted(
        namn for namn, jobb in jobb_som_kor_tester.items() if "timeout-minutes" not in jobb
    )
    assert utan_grans == [], "jobb som kör tester utan timeout-minutes"
