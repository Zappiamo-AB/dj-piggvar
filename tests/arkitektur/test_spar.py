"""Spårningen under testerna (T275, spec 002 US4 scenario 5, FR-010, research R42 punkt 1 och 14).

`scripts/spar.py [--rot KATALOG] [--paket NAMN] <scenario>` kör scenariots tester under
`<rot>/tests` i samma process som pytest, utom Playwright-testerna i `tests/e2e/`, med
`<rot>/src` först i `sys.path` som `arkitekturmatt.py`. En pytest-plugin räknar anropen till
kontexternas publicerade moduler (`<paket>.<kontext>`), och skriptet skriver en rad per anrop
mellan kontexterna med anroparens kontext (eller `ingangar`), den anropade funktionen med
den publicerade modulens namn (`matpaket.kassa.summa`) och antalet anrop. En metod i en
publicerad klass räknas också, med klassens namn (`matpaket.lager.Lagret.reservera`), för
vanliga metoder, `staticmethod` och `classmethod`. Anrop direkt från ett test skrivs inte ut.
`make spar <scenario>` kör skriptet för repot.

Paketfixturen får en funktion i kompositionsroten och tester för tre scenarier:

- `us9_s1` anropar `hantera` i `ingangar` tre gånger (ingangar -> frakt.boka -> kassa.summa
  -> lager.saldo) och `frakt.boka` direkt två gånger. `kassa.summa` anropar också
  `Lagret.oppna` (classmethod), `Lagret.hylla` (staticmethod) och `reservera` en gång var,
- `us9_s12` och Playwright-testet för `us9_s1` anropar `hantera` sju och elva gånger, och
  hör inte till scenariot `us9_s1`,
- `us9_s2` anropar lagret direkt och ger inga anrop mellan kontexterna.
"""

import importlib
import inspect
import pkgutil
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest

import djpiggvar

ROT = Path(__file__).resolve().parents[2]
SRC = ROT / "src" / "djpiggvar"
MATPROJEKT = Path(__file__).parent / "fixtur" / "matprojekt"

HANTERA = '''"""Kompositionsroten anropar frakten."""

from matpaket.frakt import boka


def hantera(vara: str) -> int:
    return boka(vara)
'''

TESTERNA = '''"""Scenarierna i paketfixturen."""

from matpaket.frakt import boka
from matpaket.ingangar.hantera import hantera
from matpaket.lager import saldo


def test_us9_s1_flodet_gar_genom_ingangar() -> None:
    for _ in range(3):
        hantera("vara")
    for _ in range(2):
        boka("vara")


def test_us9_s12_ett_annat_scenario() -> None:
    for _ in range(7):
        hantera("vara")


def test_us9_s2_testet_anropar_lagret_direkt() -> None:
    assert saldo("vara") == 4
'''

PLAYWRIGHT = '''"""Ett test i tests/e2e, som spårningen inte kör."""

from matpaket.ingangar.hantera import hantera


def test_us9_s1_i_webblasaren() -> None:
    for _ in range(11):
        hantera("vara")
'''

FILERNA = {
    "src/matpaket/ingangar/hantera.py": HANTERA,
    "tests/integration/test_flode.py": TESTERNA,
    "tests/e2e/test_webblasaren.py": PLAYWRIGHT,
}

# Anropen mellan kontexterna i us9_s1: (anroparen, den anropade funktionen, antalet).
ANROPEN = [
    ("ingangar", "matpaket.frakt.boka", 3),
    ("frakt", "matpaket.kassa.summa", 5),
    ("kassa", "matpaket.lager.saldo", 5),
    ("kassa", "matpaket.lager.Lagret.oppna", 5),
    ("kassa", "matpaket.lager.Lagret.hylla", 5),
    ("kassa", "matpaket.lager.Lagret.reservera", 5),
]

INGA_ANROP = "Inga anrop mellan kontexterna"


def _skriv_scenarierna(projekt: Path) -> None:
    for fil, text in FILERNA.items():
        (projekt / fil).parent.mkdir(parents=True, exist_ok=True)
        (projekt / fil).write_text(text, encoding="utf-8")


def _spara(projekt: Path, scenario: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(ROT / "scripts" / "spar.py"),
            "--rot",
            str(projekt),
            "--paket",
            "matpaket",
            scenario,
        ],
        cwd=ROT,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )


def _rader_om_funktionen(utskrift: str, funktion: str) -> list[str]:
    """Raderna som namnger funktionen, men inte en modul som börjar med samma namn."""
    monster = re.compile(re.escape(funktion) + r"\b")
    return [rad for rad in utskrift.splitlines() if monster.search(rad)]


def _har_ordet(rad: str, ordet: str) -> bool:
    return re.search(rf"\b{re.escape(ordet)}\b", rad) is not None


def _publicerade_moduler() -> list[ModuleType]:
    """Kontexternas publicerade moduler i djpiggvar, utan kompositionsroten."""
    return [
        importlib.import_module(f"djpiggvar.{modul.name}")
        for modul in pkgutil.iter_modules(djpiggvar.__path__)
        if modul.ispkg and modul.name != "ingangar"
    ]


def _publicerade_funktioner() -> list[Callable[..., object]]:
    """Funktionerna som kontexternas publicerade moduler exporterar med `__all__`."""
    objekten = [
        getattr(modul, namn)
        for modul in _publicerade_moduler()
        for namn in getattr(modul, "__all__", [])
    ]
    return [objekt for objekt in objekten if inspect.isfunction(objekt)]


@pytest.fixture(scope="module")
def sparet(tmp_path_factory: pytest.TempPathFactory) -> subprocess.CompletedProcess[str]:
    """Spåret för us9_s1 i en kopia av paketfixturen med scenarierna."""
    projekt = tmp_path_factory.mktemp("spar") / "matprojekt"
    shutil.copytree(MATPROJEKT, projekt)
    _skriv_scenarierna(projekt)
    return _spara(projekt, "us9_s1")


@pytest.mark.parametrize(("anroparen", "funktionen", "antal"), ANROPEN)
@pytest.mark.scenario("002", "us4_s5")
def test_us4_s5_spar_skriver_anropen_mellan_kontexterna_med_anroparen_och_antalet(
    anroparen: str,
    funktionen: str,
    antal: int,
    sparet: subprocess.CompletedProcess[str],
) -> None:
    assert sparet.returncode == 0, sparet.stdout + sparet.stderr

    rader = _rader_om_funktionen(sparet.stdout, funktionen)

    assert len(rader) == 1, sparet.stdout
    assert _har_ordet(rader[0], anroparen), rader[0]
    assert _har_ordet(rader[0], str(antal)), rader[0]


@pytest.mark.scenario("002", "us4_s5")
def test_us4_s5_spar_skriver_inte_ut_anrop_direkt_fran_testet(
    sparet: subprocess.CompletedProcess[str],
) -> None:
    rader = _rader_om_funktionen(sparet.stdout, "matpaket.frakt.boka")

    assert rader, sparet.stdout + sparet.stderr
    assert all(_har_ordet(rad, "ingangar") for rad in rader), sparet.stdout


@pytest.mark.scenario("002", "us4_s5")
def test_us4_s5_scenario_utan_anrop_mellan_kontexterna_ger_raden_inga_anrop(
    matprojekt: Path,
) -> None:
    _skriv_scenarierna(matprojekt)

    resultat = _spara(matprojekt, "us9_s2")

    assert resultat.returncode == 0, resultat.stdout + resultat.stderr
    assert INGA_ANROP in [rad.strip() for rad in resultat.stdout.splitlines()], resultat.stdout


@pytest.mark.parametrize(
    "funktion", _publicerade_funktioner(), ids=lambda funktion: funktion.__qualname__
)
def test_sparningen_ar_avstangd_nar_den_inte_begars(funktion: Callable[..., object]) -> None:
    """Under `make test` är de publicerade funktionerna originalen, utan omslag."""
    fil = Path(inspect.getfile(funktion)).resolve()

    assert fil.is_relative_to(SRC), f"{funktion.__qualname__} kommer från {fil}"
    assert sys.getprofile() is None
