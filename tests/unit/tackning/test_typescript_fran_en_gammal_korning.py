"""TypeScript-täckningen från en gammal körning visas inte (T293, spec 002 US5 scenario 18).

Mätningen i `tests/e2e/typescript_tackning.py` tar bort en gammal `e2e-typescript.json` när
e2e börjar, så att `make tackning` inte visar siffran från en tidigare körning när e2e körs
utan Chromium eller med ett urval som inte startar Chromium. Modulen läser katalogen ur
`DATAKATALOGEN` när den används, så testet pekar den mot fixturens datakatalog.

Testet kör pytest i en egen process med mätningen registrerad som i `tests/e2e/conftest.py`
och ett test som inte använder någon webbläsare. Fixturens gamla data säger att
`frontend/src/kalkylator.ts` är täckt till 50,0 % (`tackningsprojekt.py`).
"""

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from tackningsprojekt import ROT, TYPESCRIPT_DATA, KorSkript, Projekt

GAMLA_SIFFRAN = "50,0"
TYPESCRIPT_KALLA = "frontend/src/"

CONFTEST = """import sys
from pathlib import Path

sys.path.insert(0, r"{e2e}")

import typescript_tackning

typescript_tackning.DATAKATALOGEN = Path(r"{data}")


def pytest_configure(config):
    config.pluginmanager.register(typescript_tackning, "typescript_tackning")
"""

TEST_UTAN_WEBBLASARE = """def test_utan_webblasare():
    assert True
"""


def _kor_e2e_utan_chromium(projekt: Projekt, katalog: Path) -> None:
    """Kör pytest med mätningen och ett test som inte startar någon webbläsare."""
    (katalog / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    conftest = CONFTEST.format(e2e=ROT / "tests" / "e2e", data=projekt.data)
    (katalog / "conftest.py").write_text(conftest, encoding="utf-8")
    (katalog / "test_utan_webblasare.py").write_text(TEST_UTAN_WEBBLASARE, encoding="utf-8")
    resultat = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(katalog)],
        cwd=katalog,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    assert resultat.returncode == 0, resultat.stdout + resultat.stderr


def _typescript_pa_e2e_raden(rapporten: str) -> str:
    """Det som står efter `frontend/src/` på nivån e2e i rapporten."""
    rader = [rad for rad in rapporten.splitlines() if rad.strip().startswith("e2e")]
    assert len(rader) == 1, rapporten
    assert TYPESCRIPT_KALLA in rader[0], rapporten
    return rader[0].split(TYPESCRIPT_KALLA, 1)[1]


def _typescript_raderna(rapporten: str) -> list[str]:
    return [rad for rad in rapporten.splitlines() if TYPESCRIPT_KALLA in rad]


@pytest.mark.scenario("002", "us5_s18")
def test_002_us5_s18_e2e_utan_chromium_tar_bort_den_gamla_typescript_datan(
    projekt: Projekt, tmp_path: Path
) -> None:
    assert (projekt.data / TYPESCRIPT_DATA).exists()

    _kor_e2e_utan_chromium(projekt, tmp_path)

    assert not (projekt.data / TYPESCRIPT_DATA).exists()


@pytest.mark.scenario("002", "us5_s18")
def test_002_us5_s18_rapporten_visar_typescript_som_inte_kord(
    kor_skript: KorSkript, projekt: Projekt, tmp_path: Path
) -> None:
    _kor_e2e_utan_chromium(projekt, tmp_path)

    rapporten = kor_skript("tackning", projekt)

    assert rapporten.returncode == 0, rapporten.stdout + rapporten.stderr
    assert "inte körd" in _typescript_pa_e2e_raden(rapporten.stdout), rapporten.stdout
    rader_med_siffran = [
        rad for rad in _typescript_raderna(rapporten.stdout) if GAMLA_SIFFRAN in rad
    ]
    assert not rader_med_siffran, rapporten.stdout
