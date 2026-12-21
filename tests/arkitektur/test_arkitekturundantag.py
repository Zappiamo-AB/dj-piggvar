"""Undantag i historikmåttet medan en user story utvecklas (T327, spec 002 US4 scenario 10, 11).

Besluten står i research R42 punkt 16 och FR-020. Baslinjen får listan `historik.undantag`,
där varje undantag har den här formen:

    {
      "kontexter": ["kassa", "lager"],
      "spec": "001",
      "user_story": "US3",
      "motivering": "...",
      "beslut": "..."
    }

`kontexter` är kontextparet, sorterat. Undantaget gäller så länge fasen
`## Phase N: User Story 3 - …` i `<rot>/specs/001-*/tasks.md` har uppgifter som inte är
avbockade (`- [ ]`). Avbockade uppgifter (`- [X]` och `- [x]`) räknas inte, och inte heller
uppgifter i andra faser, även om de är märkta `[US3]`.

Ett undantag som gäller hoppar bara över nya filpar i historiken i det kontextparet.
Strukturen (cykler, fan-in och fan-out) och dubbletterna prövas som förut. Paketfixturen i
`conftest.py` har kontexterna kassa, lager och frakt.
"""

import json
import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

KorSkript = Callable[[str, Path], subprocess.CompletedProcess[str]]
KorGit = Callable[..., str]
LaggTillDubblett = Callable[[Path, str], tuple[str, str]]

BASLINJEN = "config/arkitektur-baslinje.json"
TASKS = "specs/001-matprojekt/tasks.md"

KASSA = "src/matpaket/kassa/rabatt.py"
LAGER = "src/matpaket/lager/reserv.py"
FRAKT = "src/matpaket/frakt/vikt.py"

PAR_OVER_TROSKELN = 5  # minst 5 gemensamma commits (R42 punkt 4)

# Fasen för User Story 3 har tre uppgifter kvar: en bland testerna och två i genomförandet.
# Uppgifterna kvar i andra faser, också den som är märkt [US3], räknas inte.
UPPGIFTER_KVAR = 3
TASKS_MED_UPPGIFTER_KVAR = """# Tasks

## Phase 1: Setup (Shared Infrastructure)

- [X] T001 Skapa projektet

## Phase 3: User Story 1 - Få ett prisförslag direkt (Priority: P1)

- [ ] T010 [US1] Bygg prisräknaren

## Phase 5: User Story 3 - Hitta och förstå DJ Piggvar (Priority: P3)

**Goal**: Alla fasta sidor.

### Tests for User Story 3

- [X] T082 [P] [US3] Skriv sajttester
- [ ] T083 [P] [US3] Skriv valideringen av strukturerad data

### Implementation for User Story 3

- [ ] T086 [US3] Utöka ögonblicksbilden
- [x] T087 [US3] Lägg till dataclasses
- [X] T098 [US3] Fyll i företagets uppgifter
- [ ] T099 [US3] Implementera indexnow

**Checkpoint**: US1–US3 fungerar.

---

## Phase 6: User Story 4 - Redigera innehållet (Priority: P4)

- [ ] T101 [US4] Koppla Sanity
- [ ] T102 [US4] Skriv schemat

## Phase 8: Polish & Cross-Cutting Concerns

- [ ] T200 [US3] Efterarbete för sidorna
"""

# Samma tasks.md när alla uppgifter i fasen för User Story 3 är avbockade.
TASKS_UTAN_UPPGIFTER_KVAR = (
    TASKS_MED_UPPGIFTER_KVAR.replace("- [ ] T083", "- [X] T083")
    .replace("- [ ] T086", "- [X] T086")
    .replace("- [ ] T099", "- [x] T099")
)


def _undantaget(kontexter: list[str]) -> dict[str, Any]:
    return {
        "kontexter": sorted(kontexter),
        "spec": "001",
        "user_story": "US3",
        "motivering": "Porten och bygget ändras ihop när en ny sorts innehåll läggs till.",
        "beslut": "Ägarens beslut 2026-12-21, issue #18",
    }


@dataclass(frozen=True)
class Repot:
    """Kopian av paketfixturen som git-repo, och verktygen för att ändra och pröva den."""

    katalog: Path
    kor_git: KorGit
    kor_skript: KorSkript

    def andra(self, filer: list[str], antal: int) -> None:
        """Gör `antal` commits som var och en ändrar alla filerna."""
        for nummer in range(antal):
            self._committa(filer, f"feat: ändring {nummer}")

    def _committa(self, filer: list[str], meddelande: str) -> None:
        for fil in filer:
            _lagg_till_rad(self.katalog / fil, f"# {meddelande}\n")
        self.kor_git(self.katalog, "add", "--all")
        self.kor_git(self.katalog, "commit", "--quiet", "--message", meddelande)

    def skriv(self, fil: str, text: str) -> None:
        (self.katalog / fil).parent.mkdir(parents=True, exist_ok=True)
        (self.katalog / fil).write_text(text, encoding="utf-8")

    def satt_undantag(self, undantag: list[dict[str, Any]], tasks: str) -> None:
        """Lägger undantagen i baslinjen och skriver specens tasks.md, utan att committa."""
        fil = self.katalog / BASLINJEN
        baslinjen = json.loads(fil.read_text(encoding="utf-8"))
        baslinjen["historik"]["undantag"] = undantag
        fil.write_text(json.dumps(baslinjen, indent=2), encoding="utf-8")
        self.skriv(TASKS, tasks)

    def grinden(self) -> subprocess.CompletedProcess[str]:
        return self.kor_skript("arkitekturgrind", self.katalog)


@pytest.fixture
def repot(matprojekt: Path, kor_git: KorGit, kor_skript: KorSkript) -> Repot:
    return Repot(matprojekt, kor_git, kor_skript)


def _lagg_till_rad(sokvag: Path, rad: str) -> None:
    sokvag.parent.mkdir(parents=True, exist_ok=True)
    with sokvag.open("a", encoding="utf-8") as fil:
        fil.write(rad)


def _utskriften(resultat: subprocess.CompletedProcess[str]) -> str:
    return resultat.stdout + resultat.stderr


def _rader_med(resultat: subprocess.CompletedProcess[str], *orden: str) -> list[str]:
    """Raderna i grindens utskrift som har alla orden, utan hänsyn till stora bokstäver."""
    rader = _utskriften(resultat).splitlines()
    return [rad for rad in rader if all(ordet.lower() in rad.lower() for ordet in orden)]


def _undantaget_som_galler(resultat: subprocess.CompletedProcess[str], antal: int) -> list[str]:
    """Raderna som säger att undantaget gäller, för kassa och lager, med uppgifterna kvar."""
    rader = _rader_med(resultat, "undantag", "gäller", "kassa", "lager")
    return [rad for rad in rader if re.search(rf"\b{antal} uppgift", rad)]


def _fynd_for_paret(resultat: subprocess.CompletedProcess[str], filer: list[str]) -> list[str]:
    """Försämringarna som namnger båda filerna och antalet gemensamma commits."""
    rader = _rader_med(resultat, "försämring", *filer)
    return [rad for rad in rader if re.search(rf"\b{PAR_OVER_TROSKELN}\b", rad)]


# --- Undantaget gäller (scenario 10) ----------------------------------------


@pytest.mark.scenario("002", "us4_s10")
def test_us4_s10_nytt_par_i_kontextparet_med_undantag_lyckas_och_skriver_undantaget(
    repot: Repot,
) -> None:
    repot.andra([KASSA, LAGER], PAR_OVER_TROSKELN)
    repot.satt_undantag([_undantaget(["kassa", "lager"])], TASKS_MED_UPPGIFTER_KVAR)

    resultat = repot.grinden()

    assert resultat.returncode == 0, _utskriften(resultat)
    assert _undantaget_som_galler(resultat, UPPGIFTER_KVAR), _utskriften(resultat)
    assert not _fynd_for_paret(resultat, [KASSA, LAGER]), _utskriften(resultat)


@pytest.mark.scenario("002", "us4_s10")
def test_us4_s10_undantag_som_galler_skrivs_ut_utan_nya_par(repot: Repot) -> None:
    repot.satt_undantag([_undantaget(["kassa", "lager"])], TASKS_MED_UPPGIFTER_KVAR)

    resultat = repot.grinden()

    assert resultat.returncode == 0, _utskriften(resultat)
    assert _undantaget_som_galler(resultat, UPPGIFTER_KVAR), _utskriften(resultat)


@pytest.mark.scenario("002", "us4_s10")
def test_us4_s10_nytt_par_i_ett_annat_kontextpar_fallerar_som_forut(repot: Repot) -> None:
    repot.andra([FRAKT, KASSA], PAR_OVER_TROSKELN)
    repot.satt_undantag([_undantaget(["kassa", "lager"])], TASKS_MED_UPPGIFTER_KVAR)

    resultat = repot.grinden()

    assert resultat.returncode != 0, _utskriften(resultat)
    assert _fynd_for_paret(resultat, [FRAKT, KASSA]), _utskriften(resultat)


@dataclass(frozen=True)
class Strukturfallet:
    """En import som ändrar strukturen mellan kontexterna i undantaget, och fyndet den ger."""

    kontexter: list[str]
    fil: str
    importen: str
    orden: tuple[str, ...]


LAGER_IMPORTERAR_KASSA = ("src/matpaket/lager/pris.py", "from matpaket.kassa import summa\n")
FRAKT_IMPORTERAR_LAGER = ("src/matpaket/frakt/lagerkoll.py", "from matpaket.lager import saldo\n")
STRUKTURFALLEN = {
    "cykel": Strukturfallet(
        ["kassa", "lager"], *LAGER_IMPORTERAR_KASSA, ("cykel", "kassa", "lager")
    ),
    "fan-in": Strukturfallet(
        ["frakt", "lager"], *FRAKT_IMPORTERAR_LAGER, ("lager", "frakt", "fan-in 2 (baslinjen 1)")
    ),
    "fan-out": Strukturfallet(
        ["frakt", "lager"], *FRAKT_IMPORTERAR_LAGER, ("frakt", "lager", "fan-out 2 (baslinjen 1)")
    ),
}


@pytest.mark.parametrize("fallet", STRUKTURFALLEN.values(), ids=STRUKTURFALLEN.keys())
@pytest.mark.scenario("002", "us4_s10")
def test_us4_s10_strukturen_mellan_kontexterna_med_undantag_fallerar_som_forut(
    fallet: Strukturfallet, repot: Repot
) -> None:
    repot.skriv(fallet.fil, fallet.importen)
    repot.satt_undantag([_undantaget(fallet.kontexter)], TASKS_MED_UPPGIFTER_KVAR)

    resultat = repot.grinden()

    assert resultat.returncode != 0, _utskriften(resultat)
    assert _rader_med(resultat, "försämring", *fallet.orden), _utskriften(resultat)


@pytest.mark.scenario("002", "us4_s10")
def test_us4_s10_dubblett_mellan_kontexterna_med_undantag_fallerar_som_forut(
    repot: Repot, lagg_till_dubblett: LaggTillDubblett
) -> None:
    filer = lagg_till_dubblett(repot.katalog, "python")
    repot.satt_undantag([_undantaget(["frakt", "kassa"])], TASKS_MED_UPPGIFTER_KVAR)

    resultat = repot.grinden()

    assert resultat.returncode != 0, _utskriften(resultat)
    assert _rader_med(resultat, "dubblett", *filer), _utskriften(resultat)


@pytest.mark.parametrize("faltet", ["motivering", "beslut"])
def test_undantag_utan_motivering_eller_beslut_fallerar_och_namnger_faltet(
    faltet: str, repot: Repot
) -> None:
    undantaget = _undantaget(["kassa", "lager"])
    del undantaget[faltet]
    repot.satt_undantag([undantaget], TASKS_MED_UPPGIFTER_KVAR)

    resultat = repot.grinden()

    assert resultat.returncode != 0, _utskriften(resultat)
    assert _rader_med(resultat, "undantag", faltet), _utskriften(resultat)
    assert "Traceback" not in _utskriften(resultat)


def _fel_utan_traceback(resultat: subprocess.CompletedProcess[str], *orden: str) -> bool:
    """Grinden fallerade med en rad som har orden, och utan Traceback."""
    utskriften = _utskriften(resultat)
    return bool(_rader_med(resultat, *orden)) and "Traceback" not in utskriften


def test_undantag_utan_specens_tasks_fil_fallerar_och_namnger_filen(repot: Repot) -> None:
    repot.satt_undantag([_undantaget(["kassa", "lager"])], TASKS_MED_UPPGIFTER_KVAR)
    (repot.katalog / TASKS).unlink()

    resultat = repot.grinden()

    assert resultat.returncode != 0, _utskriften(resultat)
    assert _fel_utan_traceback(resultat, "001", "tasks.md"), _utskriften(resultat)


def test_undantag_for_en_user_story_utan_fas_fallerar_och_namnger_filen(repot: Repot) -> None:
    undantaget = _undantaget(["kassa", "lager"]) | {"user_story": "US9"}
    repot.satt_undantag([undantaget], TASKS_MED_UPPGIFTER_KVAR)

    resultat = repot.grinden()

    assert resultat.returncode != 0, _utskriften(resultat)
    assert _fel_utan_traceback(resultat, TASKS), _utskriften(resultat)


# --- Undantaget har gått ut (scenario 11) -----------------------------------


@pytest.mark.scenario("002", "us4_s11")
def test_us4_s11_undantag_som_gatt_ut_fallerar_och_ska_tas_bort(repot: Repot) -> None:
    repot.satt_undantag([_undantaget(["kassa", "lager"])], TASKS_UTAN_UPPGIFTER_KVAR)

    resultat = repot.grinden()

    assert resultat.returncode != 0, _utskriften(resultat)
    assert _rader_med(resultat, "undantag", "kassa", "lager", "gått ut", "bort", "baslinjen"), (
        _utskriften(resultat)
    )
    assert not _rader_med(resultat, "undantag", "gäller"), _utskriften(resultat)


@pytest.mark.scenario("002", "us4_s11")
def test_us4_s11_paren_i_kontextparet_provas_som_forut_nar_undantaget_gatt_ut(
    repot: Repot,
) -> None:
    repot.andra([KASSA, LAGER], PAR_OVER_TROSKELN)
    repot.satt_undantag([_undantaget(["kassa", "lager"])], TASKS_UTAN_UPPGIFTER_KVAR)

    resultat = repot.grinden()

    assert resultat.returncode != 0, _utskriften(resultat)
    assert _fynd_for_paret(resultat, [KASSA, LAGER]), _utskriften(resultat)
