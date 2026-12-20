"""Spårningen under testerna (T275, spec 002 US4 scenario 5, FR-010, research R42 punkt 1 och 14).

`scripts/spar.py [--rot KATALOG] [--paket NAMN] <scenario>` kör scenariots tester under
`<rot>/tests` i samma process som pytest, utom Playwright-testerna i `tests/e2e/`, med
`<rot>/src` först i `sys.path` som `arkitekturmatt.py`. En pytest-plugin räknar anropen till
kontexternas publicerade moduler (`<paket>.<kontext>`), och skriptet skriver en rad per anrop
mellan kontexterna med anroparens kontext (eller `ingangar`), den anropade funktionen med
den publicerade modulens namn (`matpaket.kassa.summa`) och antalet anrop. En metod i en
publicerad klass räknas också, med klassens namn (`matpaket.lager.Lagret.reservera`), för
vanliga metoder, `staticmethod` och `classmethod`. Anrop direkt från ett test skrivs inte ut.
`make spar [<spec>] <scenario>` kör skriptet för repot.

Testerna väljs efter märkningen `@pytest.mark.scenario("<spec>", "<id>")`, inte efter namnet
(T291, spec 002 US4 scenario 9, FR-010, research R43 punkt 20). Specen anges före id:t,
`spar.py ... 002 us8_s1`. Utan spec räcker id:t när det bara finns i en spec. Finns det i
flera fallerar skriptet och namnger specarna.

Paketfixturen får en funktion i kompositionsroten, två specar och märkta tester för tre
scenarier i spec 002:

- `us9_s1` anropar `hantera` i `ingangar` tre gånger (ingangar -> frakt.boka -> kassa.summa
  -> lager.saldo) och `frakt.boka` direkt två gånger. `kassa.summa` anropar också
  `Lagret.oppna` (classmethod), `Lagret.hylla` (staticmethod) och `reservera` en gång var,
- `us9_s12` och Playwright-testet för `us9_s1` anropar `hantera` sju och elva gånger, och
  hör inte till scenariot `us9_s1`,
- `us9_s2` anropar lagret direkt och ger inga anrop mellan kontexterna.

Id:t `us8_s1` finns i båda specarna. Testet märkt med spec 001 anropar `hantera` 13 gånger och
testet märkt med spec 002 17 gånger.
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

import pytest

from matpaket.frakt import boka
from matpaket.ingangar.hantera import hantera
from matpaket.lager import saldo


@pytest.mark.scenario("002", "us9_s1")
def test_us9_s1_flodet_gar_genom_ingangar() -> None:
    for _ in range(3):
        hantera("vara")
    for _ in range(2):
        boka("vara")


@pytest.mark.scenario("002", "us9_s12")
def test_us9_s12_ett_annat_scenario() -> None:
    for _ in range(7):
        hantera("vara")


@pytest.mark.scenario("002", "us9_s2")
def test_us9_s2_testet_anropar_lagret_direkt() -> None:
    assert saldo("vara") == 4
'''

SAMMA_ID = '''"""Samma id i två specar."""

import pytest

from matpaket.ingangar.hantera import hantera


@pytest.mark.scenario("001", "us8_s1")
def test_us8_s1_i_spec_001() -> None:
    for _ in range(13):
        hantera("vara")


@pytest.mark.scenario("002", "us8_s1")
def test_us8_s1_i_spec_002() -> None:
    for _ in range(17):
        hantera("vara")
'''

PLAYWRIGHT = '''"""Ett test i tests/e2e, som spårningen inte kör."""

import pytest

from matpaket.ingangar.hantera import hantera


@pytest.mark.scenario("002", "us9_s1")
def test_us9_s1_i_webblasaren() -> None:
    for _ in range(11):
        hantera("vara")
'''

PYPROJECT = """[tool.pytest.ini_options]
markers = ["scenario(spec, id): testet hör till ett acceptansscenario"]
"""


def _user_story(nummer: int, antal: int) -> str:
    """En user story med `antal` acceptansscenarier, i samma form som i `spec.md`."""
    scenarierna = "\n".join(
        f"{plats}. **Given** ett läge, **When** något händer, **Then** syns det."
        for plats in range(1, antal + 1)
    )
    return (
        f"### User Story {nummer} - Berättelse {nummer} (Priority: P1)\n\n"
        f"**Acceptance Scenarios**:\n\n{scenarierna}\n\n"
    )


SPEC_001 = "# Spec 001\n\n" + _user_story(8, 1)
SPEC_002 = "# Spec 002\n\n" + _user_story(8, 1) + _user_story(9, 12)

FILERNA = {
    "src/matpaket/ingangar/hantera.py": HANTERA,
    "tests/integration/test_flode.py": TESTERNA,
    "tests/integration/test_samma_id.py": SAMMA_ID,
    "tests/e2e/test_webblasaren.py": PLAYWRIGHT,
    "pyproject.toml": PYPROJECT,
    "specs/001-webbplats/spec.md": SPEC_001,
    "specs/002-arbetssatt/spec.md": SPEC_002,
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


def _spara(projekt: Path, *scenario: str) -> subprocess.CompletedProcess[str]:
    """Kör spårningen för scenariot, med id:t eller med specen och id:t."""
    return subprocess.run(
        [
            sys.executable,
            str(ROT / "scripts" / "spar.py"),
            "--rot",
            str(projekt),
            "--paket",
            "matpaket",
            *scenario,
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


# --- Spårningen efter märkningen (T291, spec 002 US4 scenario 9, research R43 punkt 20) ----

BOKA = "matpaket.frakt.boka"


@pytest.fixture(scope="module")
def projekt_med_specarna(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """En kopia av paketfixturen med specarna och de märkta testerna, som inget test ändrar."""
    projekt = tmp_path_factory.mktemp("spar_spec") / "matprojekt"
    shutil.copytree(MATPROJEKT, projekt)
    _skriv_scenarierna(projekt)
    return projekt


def _antalet_anrop_till_boka(resultat: subprocess.CompletedProcess[str]) -> int:
    """Antalet anrop från `ingangar` till `frakt.boka` i spåret."""
    assert resultat.returncode == 0, resultat.stdout + resultat.stderr
    rader = _rader_om_funktionen(resultat.stdout, BOKA)
    assert len(rader) == 1, resultat.stdout
    assert _har_ordet(rader[0], "ingangar"), rader[0]
    return int(re.findall(r"\b\d+\b", rader[0].split(BOKA, 1)[1])[0])


@pytest.mark.scenario("002", "us4_s9")
@pytest.mark.parametrize(("spec", "antal"), [("002", 17), ("001", 13)])
def test_002_us4_s9_spar_med_spec_kor_bara_testerna_med_den_markningen(
    spec: str, antal: int, projekt_med_specarna: Path
) -> None:
    resultat = _spara(projekt_med_specarna, spec, "us8_s1")

    assert _antalet_anrop_till_boka(resultat) == antal


@pytest.mark.scenario("002", "us4_s9")
def test_002_us4_s9_id_i_flera_specar_utan_spec_fallerar_och_namnger_specarna(
    projekt_med_specarna: Path,
) -> None:
    resultat = _spara(projekt_med_specarna, "us8_s1")

    utskriften = resultat.stdout + resultat.stderr
    assert resultat.returncode != 0, utskriften
    assert _har_ordet(utskriften, "001"), utskriften
    assert _har_ordet(utskriften, "002"), utskriften
    assert "Traceback" not in utskriften, utskriften


@pytest.mark.scenario("002", "us4_s9")
@pytest.mark.parametrize("specen", [(), ("002",)], ids=["utan_spec", "med_spec"])
def test_002_us4_s9_id_i_en_spec_spars_med_och_utan_spec(
    specen: tuple[str, ...], projekt_med_specarna: Path
) -> None:
    resultat = _spara(projekt_med_specarna, *specen, "us9_s1")

    assert _antalet_anrop_till_boka(resultat) == 3


@pytest.mark.scenario("002", "us4_s9")
@pytest.mark.parametrize("spec", ["001", "003"])
def test_002_us4_s9_spec_utan_id_fallerar_och_namnger_specen_och_id(
    spec: str, projekt_med_specarna: Path
) -> None:
    """Spec 001 har inte `us9_s1`, och spec 003 finns inte. Inga tester ska inte se ut som
    ett scenario utan anrop mellan kontexterna."""
    resultat = _spara(projekt_med_specarna, spec, "us9_s1")

    utskriften = resultat.stdout + resultat.stderr
    assert resultat.returncode != 0, utskriften
    assert _har_ordet(utskriften, spec), utskriften
    assert _har_ordet(utskriften, "us9_s1"), utskriften
    assert INGA_ANROP not in utskriften, utskriften
    assert "Traceback" not in utskriften, utskriften
