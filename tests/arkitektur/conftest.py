"""Paketfixturen för arkitekturmåtten och arkitekturgrinden (T272, T273, T276).

`fixtur/matprojekt/` har samma form som repot: paketet `matpaket` under `src/`, TypeScript
under `frontend/src/` och en baslinje i `config/arkitektur-baslinje.json`. Kontexterna är
kassa, lager och frakt, och `ingangar` är kompositionsroten:

- kassa importerar lagrets publicerade modul (kassa -> lager),
- frakt importerar kassans publicerade modul (frakt -> kassa, och indirekt lager),
- lager importerar frakt bara under TYPE_CHECKING, vilket inte räknas,
- ingangar importerar kassa och frakt.

Varje test får en egen kopia, så att det kan lägga till filer utan att ändra fixturen.
"""

import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
MATPROJEKT = Path(__file__).parent / "fixtur" / "matprojekt"
SKRIPT = ROT / "scripts"

KorSkript = Callable[[str, Path], subprocess.CompletedProcess[str]]
LaggTillDubblett = Callable[[Path, str], tuple[str, str]]

# Block som är längre än jscpd:s tröskel på 50 tokens, att lägga i två filer (T276).
PYTHON = '''"""Ett block som finns i två filer."""


def fordela_rabatt(belopp: int, antal: int, procent: int) -> list[int]:
    rabatt = belopp * procent // 100
    per_rad = rabatt // antal
    rest = rabatt - per_rad * antal
    rader = [per_rad for _ in range(antal)]
    for index in range(rest):
        rader[index] = rader[index] + 1
    summa = sum(rader)
    if summa != rabatt:
        raise ValueError(f"rabatten {summa} skiljer sig från {rabatt}")
    return [belopp // antal - rad for rad in rader]
'''

TYPESCRIPT = """export function fordelaRabatt(
  belopp: number,
  antal: number,
  procent: number,
): number[] {
  const rabatt = Math.floor((belopp * procent) / 100);
  const perRad = Math.floor(rabatt / antal);
  const rest = rabatt - perRad * antal;
  const rader = Array.from({ length: antal }, () => perRad);
  for (let index = 0; index < rest; index += 1) {
    rader[index] = rader[index] + 1;
  }
  const summa = rader.reduce((a, b) => a + b, 0);
  if (summa !== rabatt) {
    throw new Error(`rabatten ${summa} skiljer sig från ${rabatt}`);
  }
  return rader.map((rad) => Math.floor(belopp / antal) - rad);
}
"""

# Två filer i olika kontexter med samma Python-block, och två TypeScript-filer.
PYTHON_FILER = ("src/matpaket/frakt/etikett.py", "src/matpaket/kassa/kvitto.py")
TYPESCRIPT_FILER = ("frontend/src/etikett.ts", "frontend/src/kvitto.ts")
BLOCKEN = {"python": (PYTHON, PYTHON_FILER), "typescript": (TYPESCRIPT, TYPESCRIPT_FILER)}


def _kopiera_matprojektet(katalog: Path) -> Path:
    kopia = katalog / "matprojekt"
    shutil.copytree(MATPROJEKT, kopia)
    return kopia


@pytest.fixture
def matprojekt(tmp_path: Path) -> Path:
    """En kopia av paketfixturen, som testet får ändra i."""
    return _kopiera_matprojektet(tmp_path)


@pytest.fixture(scope="session")
def orort_matprojekt(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """En kopia som inget test ändrar i, för tester som bara läser rapporten."""
    return _kopiera_matprojektet(tmp_path_factory.mktemp("orort"))


def _kor(skript: str, projekt: Path) -> subprocess.CompletedProcess[str]:
    """Kör `scripts/<skript>.py` mot projektet, från repots rot där node_modules finns."""
    return subprocess.run(
        [
            sys.executable,
            str(SKRIPT / f"{skript}.py"),
            "--rot",
            str(projekt),
            "--paket",
            "matpaket",
        ],
        cwd=ROT,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )


@pytest.fixture(scope="session")
def kor_skript() -> KorSkript:
    """Kör `arkitekturmatt` eller `arkitekturgrind` mot en paketfixtur."""
    return _kor


def _lagg_till_dubblett(projekt: Path, sprak: str) -> tuple[str, str]:
    """Lägger samma block i två filer och svarar med filernas sökvägar relativt projektet."""
    block, filer = BLOCKEN[sprak]
    for fil in filer:
        (projekt / fil).write_text(block, encoding="utf-8")
    return filer


@pytest.fixture
def lagg_till_dubblett() -> LaggTillDubblett:
    """Lägger samma block i två filer, på Python (`"python"`) eller TypeScript."""
    return _lagg_till_dubblett
