"""Projektet som täckningens och kravmatrisens skript körs mot (T288, T289, R43).

Skripten körs mot ett litet projekt i en temporär katalog, med samma form som repot:

- källorna `src/djpiggvar/` och `scripts/`, och TypeScript i `frontend/src/`,
- två specar, `specs/001-webbplats/spec.md` och `specs/002-arbetssatt/spec.md`,
- märkta tester under `tests/<niva>/`, som skriptet läser med `pytest --collect-only`,
- baslinjen `config/tackning-baslinje.json` med nyckeln `total` och en decimal.

Täckningsdatan ligger i en egen katalog, som skripten får med `--data <katalog>`:

- `<niva>.coverage`: coverage.py:s data för en testnivå (`unit`, `integration`, `arkitektur`,
  `infra`, `innehall`, `sajt`, `e2e`), ihopslagen och med grenar. Kontexten är testets
  nod-id med `|run` sist, som pytest-cov skriver med `--cov-context=test`. Rader som en
  underprocess kör har ingen kontext.
- `e2e-typescript.json`: täckningen av `frontend/src/*.ts` under e2e, i Istanbuls format,
  som `v8-to-istanbul` ger.

Skripten anropas som `scripts/<skript>.py --rot <projekt> --data <katalog>`, där skriptet är
`tackning`, `tackningsgrind` eller `kravmatris`. Datan skrivs genom att köra fixturens kod
med `coverage run`, så att den har samma form som när testerna körs.

Vad nivåerna kör, och därför den totala täckningen (rader och grenar, inga grenar finns):

| Fil | Satser | Körda utan e2e | Körda med e2e |
|-----|--------|----------------|---------------|
| `src/djpiggvar/ingangar/bygg.py` | 2 | 2 (sajt) | 2 |
| `src/djpiggvar/ingangar/dev_server.py` | 2 | 0 | 2 (e2e) |
| `src/djpiggvar/prissattning/pris.py` | 4 | 4 (`grundpris` och `extra_timme`) | 4 |
| `scripts/verktyg.py` | 3 | 3 (underprocess under unit) | 3 |
| `scripts/systemskript.py` | 1 | 0 (körs med `/usr/bin/python3`) | 0 |

Totalen för grinden är alltså 9 av 12, 75,0 %, och 91,7 % om e2e räknades med. Raden
`return 800` i `pris.py` körs bara av ett test utan märkning.
"""

import json
import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

ROT = Path(__file__).resolve().parents[3]
SKRIPT = ROT / "scripts"

TOTALEN = "75.0"  # 9 av 12 satser, se tabellen ovan
BASLINJEN = "config/tackning-baslinje.json"
TYPESCRIPT_DATA = "e2e-typescript.json"

PRIS = """def grundpris() -> int:
    return 3200


def extra_timme() -> int:
    return 800
"""

BYGG = """def bygg() -> str:
    return "dist"
"""

DEV_SERVER = """def starta() -> str:
    return "http://localhost:8000"
"""

VERKTYG = """def kor() -> int:
    return 0


kor()
"""

SPEC_001 = """# Spec 001

### User Story 1 - Få ett prisförslag (Priority: P1)

**Acceptance Scenarios**:

1. **Given** ett postnummer i Linköping, **When** prisförslaget visas, **Then** syns resan.
2. **Given** ett datum som har passerat, **When** besökaren anger det, **Then** visas ett
   felmeddelande och inget prisförslag, enligt FR-002.
3. *(Ny i revision 8.)* **Given** ett tillval med en beskrivning, **When** kalkylatorn visas,
   **Then** visas beskrivningen vid tillvalet.

### User Story 4 - Redigera innehållet (Priority: P4)

**Acceptance Scenarios**:

1. **Given** en redigerare, **When** en sida ändras, **Then** byggs sajten om.

## Requirements

### Functional Requirements

- **FR-001**: Systemet MÅSTE beräkna ett prisförslag.
- **FR-002**: Ett datum som har passerat MÅSTE avvisas.
"""

SPEC_002 = """# Spec 002

### User Story 3 - Större PR:er (Priority: P1)

**Acceptance Scenarios**:

1. **Given** två specar, **When** en session tar ett id, **Then** är det unikt.
2. **Given** att en PR med `Closes #n` har mergats, **When** issuen stängs, **Then** står
   issuens kort på Done. *(Kontrolleras för hand
   på boarden, inget automatiskt test.)*

### User Story 4 - Arkitekturen (Priority: P2)

**Acceptance Scenarios**:

1. **Given** en cykel mellan kontexter, **When** grinden körs, **Then** fallerar den (FR-001).
2. **Given** en ny kontext, **When** grinden körs, **Then** namnger den kontexten.

## Requirements

### Functional Requirements

- **FR-001**: Grinden MÅSTE fallera vid en ny cykel.
- **FR-002**: Baslinjen MÅSTE vara skyddad.
"""

UNIT_TESTER = """import pytest


@pytest.mark.scenario("001", "us1_s1")
def test_us1_s1_resan_syns() -> None:
    pass


@pytest.mark.scenario("001", "us1_s2")
@pytest.mark.scenario("001", "us1_s3")
def test_us1_s2_datum_och_tillval() -> None:
    pass


@pytest.mark.scenario("002", "us4_s1")
def test_us4_s1_cykeln_i_unit() -> None:
    pass


@pytest.mark.scenario("002", "us4_s1")
def test_us4_s1_cykeln_en_gang_till() -> None:
    pass


@pytest.mark.scenario("002", "us4_s9")
def test_us4_s9_scenariot_finns_inte() -> None:
    pass


@pytest.mark.scenario("001", "us1_s1")
def test_us1_s3_namnet_har_ett_annat_id() -> None:
    pass


def test_us1_s1_utan_markning() -> None:
    pass


def test_vanligt_test() -> None:
    pass
"""

E2E_CONFTEST = """import pytest


@pytest.fixture
def page() -> object:
    return object()


@pytest.fixture
def bevis() -> object:
    return lambda sida, id_: None
"""

E2E_TESTER = """import pytest


@pytest.mark.scenario("002", "us4_s1")
def test_us4_s1_i_webblasaren(page: object, bevis: object) -> None:
    bevis(page, "us4_s1_utan_js")
"""

PYPROJECT = """[tool.pytest.ini_options]
addopts = "--import-mode=importlib"
markers = ["scenario(spec, id): testet hör till ett acceptansscenario"]
"""

FILERNA = {
    "src/djpiggvar/__init__.py": "",
    "src/djpiggvar/ingangar/__init__.py": "",
    "src/djpiggvar/ingangar/bygg.py": BYGG,
    "src/djpiggvar/ingangar/dev_server.py": DEV_SERVER,
    "src/djpiggvar/prissattning/__init__.py": "",
    "src/djpiggvar/prissattning/pris.py": PRIS,
    "scripts/verktyg.py": VERKTYG,
    "scripts/systemskript.py": 'print("körs med /usr/bin/python3")\n',
    "frontend/src/kalkylator.ts": "export const pris = 3200;\nexport const moms = 800;\n",
    "frontend/src/formular.ts": "export const falt = 1;\n",
    "specs/001-webbplats/spec.md": SPEC_001,
    "specs/002-arbetssatt/spec.md": SPEC_002,
    "tests/unit/test_pris.py": UNIT_TESTER,
    "tests/e2e/conftest.py": E2E_CONFTEST,
    "tests/e2e/test_webblasaren.py": E2E_TESTER,
    "pyproject.toml": PYPROJECT,
    BASLINJEN: json.dumps({"total": float(TOTALEN)}, indent=2) + "\n",
}


@dataclass(frozen=True)
class Korning:
    """En körning med coverage.py: nivån, testets kontext och koden som körs."""

    niva: str
    kontext: str | None
    kod: str


IMPORT_PRIS = "from djpiggvar.prissattning.pris import grundpris\ngrundpris()\n"

KORNINGARNA = [
    Korning("unit", "tests/unit/test_pris.py::test_us1_s1_resan_syns|run", IMPORT_PRIS),
    Korning(
        "unit",
        "tests/unit/test_pris.py::test_vanligt_test|run",
        "from djpiggvar.prissattning.pris import extra_timme\nextra_timme()\n",
    ),
    Korning("unit", None, "import runpy\nrunpy.run_path(r'{projekt}/scripts/verktyg.py')\n"),
    Korning("integration", "tests/integration/test_api.py::test_api|run", IMPORT_PRIS),
    Korning("arkitektur", "tests/arkitektur/test_kontrakt.py::test_kontrakt|run", IMPORT_PRIS),
    Korning("infra", "tests/infra/test_stack.py::test_stack|run", IMPORT_PRIS),
    Korning("innehall", "tests/innehall/test_bild.py::test_bild|run", IMPORT_PRIS),
    Korning(
        "sajt",
        "tests/sajt/test_bygg.py::test_bygget|run",
        "from djpiggvar.ingangar.bygg import bygg\nbygg()\n",
    ),
    Korning(
        "e2e",
        "tests/e2e/test_webblasaren.py::test_us4_s1_i_webblasaren[chromium]|run",
        "from djpiggvar.ingangar.dev_server import starta\nstarta()\n",
    ),
]

# Miljövariabler som annars skulle låta pytest-cov eller coverage.py i testprocessen mäta
# fixturens körningar också.
COVERAGE_VARIABLER = ("COVERAGE_", "COV_CORE_")


@dataclass(frozen=True)
class Projekt:
    """Fixturens projekt och katalogen med dess täckningsdata."""

    rot: Path
    data: Path


KorSkript = Callable[..., subprocess.CompletedProcess[str]]


def _miljo_utan_coverage() -> dict[str, str]:
    return {
        namn: varde for namn, varde in os.environ.items() if not namn.startswith(COVERAGE_VARIABLER)
    }


def _skriv_filerna(rot: Path) -> None:
    for fil, text in FILERNA.items():
        (rot / fil).parent.mkdir(parents=True, exist_ok=True)
        (rot / fil).write_text(text, encoding="utf-8")


def _kommando_for_korningen(korningen: Korning, projekt: Projekt, drivare: Path) -> list[str]:
    kallor = f"{projekt.rot / 'src' / 'djpiggvar'},{projekt.rot / 'scripts'}"
    kommando = [sys.executable, "-m", "coverage", "run", "--branch", "--append"]
    kommando += [f"--data-file={projekt.data / f'{korningen.niva}.coverage'}"]
    kommando += [f"--source={kallor}"]
    if korningen.kontext is not None:
        kommando += [f"--context={korningen.kontext}"]
    return [*kommando, str(drivare)]


def _kor_med_coverage(korningen: Korning, projekt: Projekt, nummer: int) -> None:
    """Kör korningens kod med coverage.py och lägger datan i nivåns fil."""
    drivare = projekt.data.parent / "drivare" / f"korning_{nummer}.py"
    drivare.parent.mkdir(exist_ok=True)
    sokvagar = f"import sys\nsys.path[:0] = [r'{projekt.rot / 'src'}']\n"
    drivare.write_text(sokvagar + korningen.kod.format(projekt=projekt.rot), encoding="utf-8")
    subprocess.run(
        _kommando_for_korningen(korningen, projekt, drivare),
        cwd=projekt.rot,
        env=_miljo_utan_coverage(),
        check=True,
        capture_output=True,
        text=True,
    )


def _typescript_data(rot: Path) -> dict[str, object]:
    """Istanbuls format för `kalkylator.ts`: två satser, varav den första körd."""
    fil = str(rot / "frontend" / "src" / "kalkylator.ts")
    satser = {
        "0": {"start": {"line": 1, "column": 0}, "end": {"line": 1, "column": 25}},
        "1": {"start": {"line": 2, "column": 0}, "end": {"line": 2, "column": 24}},
    }
    tackning = {"path": fil, "statementMap": satser, "fnMap": {}, "branchMap": {}}
    return {fil: tackning | {"s": {"0": 1, "1": 0}, "f": {}, "b": {}}}


def skapa_projektet(katalog: Path) -> Projekt:
    projekt = Projekt(rot=katalog / "projekt", data=katalog / "data")
    _skriv_filerna(projekt.rot)
    projekt.data.mkdir()
    for nummer, korningen in enumerate(KORNINGARNA):
        _kor_med_coverage(korningen, projekt, nummer)
    typescript = json.dumps(_typescript_data(projekt.rot), indent=2)
    (projekt.data / TYPESCRIPT_DATA).write_text(typescript, encoding="utf-8")
    return projekt


def kor(skript: str, projekt: Projekt, *argument: str) -> subprocess.CompletedProcess[str]:
    """Kör `scripts/<skript>.py` mot projektet och dess täckningsdata, med fler argument."""
    return subprocess.run(
        [
            sys.executable,
            str(SKRIPT / f"{skript}.py"),
            "--rot",
            str(projekt.rot),
            "--data",
            str(projekt.data),
            *argument,
        ],
        cwd=ROT,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
