"""Skriptet som delar ut uppgifts-id och bockar av uppgifter efter merge (R33, T169, T170)."""

import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import uppgifter as skript

ROT = Path(__file__).resolve().parents[2]

TASKS = """# Tasks

## Phase 1

- [X] T001 Skapa projektet
- [ ] T002 [P] Skriv testet
- [ ] T010 Bygg sidan

## Notes

- Manuella uppgifter (T001, T099) görs av ägaren
"""


def test_uppgifter_i_text_raknar_bara_uppgiftsrader() -> None:
    assert skript.uppgifter_i_text(TASKS) == {"T001", "T002", "T010"}


def test_nya_uppgifter_i_diff_tar_bara_tillagda_rader_i_ratt_fil() -> None:
    diff = "\n".join(
        [
            "diff --git a/specs/001/tasks.md b/specs/001/tasks.md",
            "+++ b/specs/001/tasks.md",
            "+- [ ] T170 Ny uppgift",
            "-- [ ] T002 Borttagen rad",
            " - [ ] T010 Oförändrad",
            "diff --git a/specs/002/tasks.md b/specs/002/tasks.md",
            "+++ b/specs/002/tasks.md",
            "+- [ ] T180 Annan spec",
        ]
    )
    assert skript.nya_uppgifter_i_diff(diff, "specs/001/tasks.md") == {"T170"}


def test_nasta_id_ar_ett_efter_det_hogsta() -> None:
    assert skript.nasta_id({"T001", "T169"}, {"T172"}) == "T173"
    assert skript.nasta_id(set()) == "T001"


def test_klara_uppgifter_lases_fran_pr_texten() -> None:
    text = "## Vad\n\nNågot om T999.\n\nKlara uppgifter: T169, T170 och T171\n\nRefs #21"
    assert skript.klara_uppgifter(text) == ["T169", "T170", "T171"]
    assert skript.klara_uppgifter("Uppgift: T167") == []


def test_bocka_av_markerar_bara_angivna_oppna_uppgifter() -> None:
    ny_text, bockade = skript.bocka_av(TASKS, ["T002", "T001", "T404"])
    assert "- [X] T002 [P] Skriv testet" in ny_text
    assert "- [ ] T010 Bygg sidan" in ny_text
    assert bockade == ["T002"]


def test_bocka_av_i_filer_skriver_bara_andrade_filer(tmp_path: Path) -> None:
    forsta, andra = tmp_path / "001.md", tmp_path / "002.md"
    forsta.write_text(TASKS)
    andra.write_text(TASKS.replace("T001", "T101").replace("T002", "T102").replace("T010", "T110"))
    assert skript.bocka_av_i_filer([forsta, andra], ["T110"]) == {andra: ["T110"]}
    assert forsta.read_text() == TASKS
    assert "- [X] T110 Bygg sidan" in andra.read_text()


def test_bocka_av_i_filer_vagrar_id_som_finns_i_flera_specar(tmp_path: Path) -> None:
    for spec in ("001", "002"):
        (tmp_path / spec).mkdir()
        (tmp_path / spec / "tasks.md").write_text(TASKS)
    with pytest.raises(skript.OtydligtId, match="T002"):
        skript.bocka_av_i_filer(sorted(tmp_path.glob("*/tasks.md")), ["T002"])


def test_bocka_av_i_filer_med_en_spec(tmp_path: Path) -> None:
    fil = tmp_path / "tasks.md"
    fil.write_text(TASKS)
    assert skript.bocka_av_i_filer([fil], ["T010"]) == {fil: ["T010"]}
    assert "- [X] T010 Bygg sidan" in fil.read_text()


def _filer_per_id(filer: list[Path]) -> dict[str, list[str]]:
    """Filen för varje uppgiftsrad, per id. Ett id som står två gånger har två filer."""
    filer_per_id: dict[str, list[str]] = {}
    for fil in filer:
        for id_ in skript.UPPGIFTSRAD.findall(fil.read_text()):
            filer_per_id.setdefault(id_, []).append(str(fil))
    return filer_per_id


def _kontrollera_unika_id(filer: list[Path]) -> None:
    """Varje id får stå på en enda uppgiftsrad, i alla `tasks.md` tillsammans (research R37)."""
    dubbletter = [
        f"{id_} i {' och '.join(platser)}"
        for id_, platser in sorted(_filer_per_id(filer).items())
        if len(platser) > 1
    ]
    assert dubbletter == [], f"Samma id på flera uppgifter: {dubbletter}. Ge den nyare ett nytt id."


def test_uppgifts_id_ar_unika_i_alla_specar() -> None:
    """Två sessioner kan lägga till samma id utan textkonflikt. Testet körs på merge-resultatet."""
    _kontrollera_unika_id(sorted((ROT / "specs").glob("*/tasks.md")))


@pytest.mark.scenario("002", "us3_s4")
def test_002_us3_s4_samma_id_i_tva_specar_namnger_id_och_bada_filerna(tmp_path: Path) -> None:
    forsta = tmp_path / "001-webbplats-pris-bokning" / "tasks.md"
    andra = tmp_path / "002-arbetssatt" / "tasks.md"
    for fil, text in ((forsta, "- [ ] T223 En uppgift\n"), (andra, "- [ ] T223 En annan\n")):
        fil.parent.mkdir()
        fil.write_text(text)
    with pytest.raises(AssertionError) as fel:
        _kontrollera_unika_id([forsta, andra])
    assert "T223" in str(fel.value)
    assert str(forsta) in str(fel.value)
    assert str(andra) in str(fel.value)


def test_samma_id_tva_ganger_i_en_spec_namnger_id_och_filen(tmp_path: Path) -> None:
    fil = tmp_path / "tasks.md"
    fil.write_text("- [ ] T223 En uppgift\n- [X] T223 En annan\n")
    with pytest.raises(AssertionError, match="T223") as fel:
        _kontrollera_unika_id([fil])
    assert str(fil) in str(fel.value)


TASKS_FIL = "specs/001-webbplats/tasks.md"

WORKTREE_LISTA = """worktree /Users/agare/dj-piggvar
HEAD b933bc68c6c77cb5f2b24844543ac0adada64d66
branch refs/heads/main

worktree /Users/agare/orca/dj piggvar/issue-94
HEAD f7630d168072e186a0c25754ce21601681f57dd8
branch refs/heads/issue-94

worktree /private/tmp/sandlada/t201
HEAD 9c671a71463924c29d72c17729de2c8d3a57223a
detached

"""


def _worktree_med_uppgifter(katalog: Path, text: str) -> Path:
    fil = katalog / TASKS_FIL
    fil.parent.mkdir(parents=True)
    fil.write_text(text)
    return katalog


def test_worktree_kataloger_tolkar_listan_fran_git() -> None:
    assert skript.worktree_kataloger(WORKTREE_LISTA) == [
        Path("/Users/agare/dj-piggvar"),
        Path("/Users/agare/orca/dj piggvar/issue-94"),
        Path("/private/tmp/sandlada/t201"),
    ]


def test_worktree_kataloger_utan_worktrees_ar_tom() -> None:
    assert skript.worktree_kataloger("") == []


def test_uppgifter_i_worktrees_laser_filen_i_varje_worktree(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    egen = _worktree_med_uppgifter(tmp_path / "egen", TASKS)
    annan = _worktree_med_uppgifter(tmp_path / "annan", "- [ ] T223 Inte committad\n")
    assert skript.uppgifter_i_worktrees([egen, annan], TASKS_FIL) == {
        "T001",
        "T002",
        "T010",
        "T223",
    }
    assert capsys.readouterr().err == ""


def test_nasta_id_raknar_med_id_som_en_annan_worktree_har_tagit(tmp_path: Path) -> None:
    annan = _worktree_med_uppgifter(tmp_path / "annan", "- [ ] T223 Inte pushad\n")
    i_worktrees = skript.uppgifter_i_worktrees([annan], TASKS_FIL)
    assert skript.nasta_id({"T222"}, i_worktrees) == "T224"


def test_worktree_utan_filen_hoppas_over_med_varning_pa_stderr(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    annan = _worktree_med_uppgifter(tmp_path / "annan", "- [ ] T223 Ny uppgift\n")
    utan_filen = tmp_path / "utan-filen"
    utan_filen.mkdir()
    assert skript.uppgifter_i_worktrees([utan_filen, annan], TASKS_FIL) == {"T223"}
    utskrift = capsys.readouterr()
    assert utskrift.err != ""
    assert utskrift.out == ""


def test_worktree_som_inte_gar_att_lasa_hoppas_over_med_varning_pa_stderr(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    annan = _worktree_med_uppgifter(tmp_path / "annan", "- [ ] T223 Ny uppgift\n")
    olaslig = tmp_path / "olaslig"
    (olaslig / TASKS_FIL).mkdir(parents=True)  # en katalog där filen ska ligga går inte att läsa
    assert skript.uppgifter_i_worktrees([olaslig, annan], TASKS_FIL) == {"T223"}
    utskrift = capsys.readouterr()
    assert utskrift.err != ""
    assert utskrift.out == ""


def test_absolut_sokvag_till_tasks_blir_relativ_fran_repots_rot() -> None:
    """Annars läser `nasta` samma absoluta fil i varje worktree och missar de andra (T230)."""
    rot = Path("/Users/agare/orca/dj piggvar/issue-94")
    assert skript.sokvag_fran_roten(str(rot / TASKS_FIL), rot) == TASKS_FIL


def test_relativ_sokvag_till_tasks_ar_oforandrad() -> None:
    assert skript.sokvag_fran_roten(TASKS_FIL, Path("/Users/agare/dj-piggvar")) == TASKS_FIL


def test_nasta_id_far_ett_id_aven_nar_ingen_worktree_gar_att_lasa(tmp_path: Path) -> None:
    i_worktrees = skript.uppgifter_i_worktrees([tmp_path / "finns-inte"], TASKS_FIL)
    assert skript.nasta_id({"T222"}, i_worktrees) == "T223"


FASER = """## Phase 3: User Story 1 - Pris (Priority: P1)

### Tests for User Story 1

- [X] T033 Test
- [ ] T034 Test

### Implementation for User Story 1

- [X] T040 Kod

## Phase 4: User Story 2 - Bokning

- [ ] T060 Kod
"""

ISSUE = """Spec 001.

**Uppgifter:** avsnittet "Phase 3: User Story 1" i [tasks.md](https://example.se). Mer text."""


def test_framdrift_for_avsnitt_raknar_till_nasta_fas() -> None:
    assert skript.framdrift_for_avsnitt(FASER, "Phase 3: User Story 1") == (2, 3)
    assert skript.framdrift_for_avsnitt(FASER, "Phase 4: User Story 2") == (0, 1)
    assert skript.framdrift_for_avsnitt(FASER, "Phase 9: Finns inte") is None


def test_avsnitt_i_issue_las_fran_texten() -> None:
    assert skript.avsnitt_i_issue(ISSUE) == "Phase 3: User Story 1"
    assert skript.avsnitt_i_issue("Ingen hänvisning") is None


def test_med_framdrift_lagger_till_och_ersatter_blocket() -> None:
    forsta = skript.med_framdrift(ISSUE, (2, 3))
    assert forsta.startswith(ISSUE)
    assert "**Framdrift:** 2/3 uppgifter klara" in forsta
    andra = skript.med_framdrift(forsta, (3, 3))
    assert "3/3" in andra
    assert "2/3" not in andra
    assert andra.count(skript.FRAMDRIFT_START) == 1
    assert skript.med_framdrift(andra, (3, 3)) == andra


def test_tasks_fil_for_issue_hittar_specen(tmp_path: Path) -> None:
    (tmp_path / "001-webbplats").mkdir()
    fil = tmp_path / "001-webbplats" / "tasks.md"
    fil.write_text("")
    assert skript.tasks_fil_for_issue("[001] US1: Pris", tmp_path) == fil
    assert skript.tasks_fil_for_issue("[002] US1: Annat", tmp_path) is None
    assert skript.tasks_fil_for_issue("Bugg utan spec", tmp_path) is None


def test_framdrift_for_avsnitt_skiljer_phase_1_fran_phase_10() -> None:
    text = "## Phase 10: Sist\n\n- [X] T100 A\n\n## Phase 1: Setup (Shared)\n\n- [ ] T001 B\n"
    assert skript.framdrift_for_avsnitt(text, "Phase 1") == (0, 1)
    assert skript.framdrift_for_avsnitt(text, "Phase 1: Setup") == (0, 1)
    assert skript.framdrift_for_avsnitt(text, "Phase 10") == (1, 1)


def test_med_framdrift_i_titel_lagger_till_och_ersatter_suffixet() -> None:
    titel = "[001] US1: Få ett prisförslag direkt (MVP)"
    forsta = skript.med_framdrift_i_titel(titel, (13, 25))
    assert forsta == "[001] US1: Få ett prisförslag direkt (MVP) · 13/25"
    andra = skript.med_framdrift_i_titel(forsta, (14, 25))
    assert andra == "[001] US1: Få ett prisförslag direkt (MVP) · 14/25"
    assert skript.med_framdrift_i_titel(andra, (14, 25)) == andra


def test_med_framdrift_i_titel_behaller_handskriven_titel() -> None:
    titel = "[001] Fas 8: Polish 2/3 och tvärgående · 4/12"
    ny = skript.med_framdrift_i_titel(titel, (5, 12))
    assert ny == "[001] Fas 8: Polish 2/3 och tvärgående · 5/12"


def test_uppdaterad_issue_andrar_titel_och_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "specs" / "001-webbplats").mkdir(parents=True)
    (tmp_path / "specs" / "001-webbplats" / "tasks.md").write_text(FASER)
    monkeypatch.chdir(tmp_path)
    issue = {"title": "[001] US1: Pris", "body": ISSUE}
    ny = skript.uppdaterad_issue(issue)
    assert ny is not None
    assert ny["title"] == "[001] US1: Pris · 2/3"
    assert "**Framdrift:** 2/3" in ny["body"]
    assert skript.uppdaterad_issue(ny) is None
    assert skript.uppdaterad_issue({"title": "Bugg utan spec", "body": ISSUE}) is None


def test_andringar_pa_boarden_bara_fas_kort_som_avviker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "specs" / "001-webbplats").mkdir(parents=True)
    (tmp_path / "specs" / "001-webbplats" / "tasks.md").write_text(FASER)
    monkeypatch.chdir(tmp_path)
    kort = [
        {"id": "inaktuellt", "titel": "[001] US1: Pris", "text": ISSUE, "framdrift": "1/3"},
        {"id": "aktuellt", "titel": "[001] US1: Pris", "text": ISSUE, "framdrift": "2/3"},
        {"id": "tomt", "titel": "[001] US1: Pris", "text": ISSUE, "framdrift": None},
        {"id": "bugg", "titel": "Bugg utan spec", "text": ISSUE, "framdrift": None},
    ]
    assert skript.andringar_pa_boarden(kort) == [("inaktuellt", "2/3"), ("tomt", "2/3")]


def test_kort_pa_boarden_tolkar_svaret_fran_github() -> None:
    svar = {
        "data": {
            "organization": {
                "projectV2": {
                    "id": "PVT_1",
                    "field": {"id": "FALT_1"},
                    "items": {
                        "nodes": [
                            {
                                "id": "KORT_1",
                                "content": {"title": "[001] US1: Pris", "body": "text"},
                                "framdrift": {"text": "1/3"},
                            },
                            {"id": "UTKAST", "content": {}, "framdrift": None},
                        ]
                    },
                }
            }
        }
    }
    projekt_id, falt_id, kort = skript.kort_pa_boarden(svar)
    assert (projekt_id, falt_id) == ("PVT_1", "FALT_1")
    assert kort == [
        {"id": "KORT_1", "titel": "[001] US1: Pris", "text": "text", "framdrift": "1/3"}
    ]


def test_kort_pa_boarden_utan_faltet_framdrift_ger_ett_tydligt_fel() -> None:
    svar = {"data": {"organization": {"projectV2": {"id": "PVT_1", "field": None}}}}
    with pytest.raises(skript.FaltetSaknas, match="Framdrift"):
        skript.kort_pa_boarden(svar)


# `nasta` med två specar (spec 002 US3, research R37 punkt 4). Testerna kör skriptet i ett
# riktigt git-repo under `tmp_path`, med en egen `origin` och ett falskt `gh` först i PATH.

SKRIPT = ROT / "scripts" / "uppgifter.py"
SPEC_001 = "specs/001-webbplats-pris-bokning/tasks.md"
SPEC_002 = "specs/002-arbetssatt/tasks.md"
TASKS_001 = "## Fas 1\n\n- [X] T239 Klar uppgift\n- [ ] T240 Den högsta i spec 001\n"
TASKS_002 = "## Fas 3\n\n- [X] T234 Klar uppgift\n- [ ] T236 Den högsta i spec 002\n"

FALSKT_GH = """#!/bin/sh
case "$1 $2" in
  "pr list") cat "$FALSKT_GH_KATALOG/pr-lista.json" ;;
  "pr diff") cat "$FALSKT_GH_KATALOG/pr-$3.diff" ;;
esac
"""


@dataclass(frozen=True)
class Repo:
    """En klon av `origin` med båda specarna på `main`, och miljön som skriptet körs med."""

    rot: Path
    origin: Path
    gh: Path
    miljo: dict[str, str]


def _miljo_med_falskt_gh(katalog: Path) -> dict[str, str]:
    """Miljön för git och skriptet: utan globala git-inställningar, med ett `gh` utan nät."""
    katalog.mkdir()
    gh = katalog / "gh"
    gh.write_text(FALSKT_GH)
    gh.chmod(0o755)
    (katalog / "pr-lista.json").write_text("[]")
    miljo = {namn: varde for namn, varde in os.environ.items() if not namn.startswith("GIT_")}
    return miljo | {
        "PATH": f"{katalog}{os.pathsep}{os.environ['PATH']}",
        "FALSKT_GH_KATALOG": str(katalog),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.se",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.se",
    }


def _git(katalog: Path, miljo: dict[str, str], *argument: str) -> None:
    subprocess.run(
        ("git", "-C", str(katalog), *argument), env=miljo, check=True, capture_output=True
    )


def _skriv(katalog: Path, fil: str, text: str) -> None:
    sokvag = katalog / fil
    sokvag.parent.mkdir(parents=True, exist_ok=True)
    sokvag.write_text(text)


def _committa_och_pusha(katalog: Path, miljo: dict[str, str], meddelande: str) -> None:
    _git(katalog, miljo, "add", "-A")
    _git(katalog, miljo, "commit", "--quiet", "-m", meddelande)
    _git(katalog, miljo, "push", "--quiet", "origin", "main")


@pytest.fixture
def repo(tmp_path: Path) -> Repo:
    miljo = _miljo_med_falskt_gh(tmp_path / "falskt-gh")
    origin, rot = tmp_path / "origin.git", tmp_path / "klon"
    _git(tmp_path, miljo, "init", "--quiet", "--bare", "-b", "main", str(origin))
    _git(tmp_path, miljo, "clone", "--quiet", str(origin), str(rot))
    _git(rot, miljo, "checkout", "--quiet", "-b", "main")
    _skriv(rot, SPEC_001, TASKS_001)
    _skriv(rot, SPEC_002, TASKS_002)
    _committa_och_pusha(rot, miljo, "Två specar")
    return Repo(rot=rot, origin=origin, gh=tmp_path / "falskt-gh", miljo=miljo)


def _nasta(repo: Repo, *argument: str) -> subprocess.CompletedProcess[str]:
    kommando = (sys.executable, str(SKRIPT), "nasta", *argument)
    return subprocess.run(
        kommando, cwd=repo.rot, env=repo.miljo, capture_output=True, text=True, check=False
    )


def _ny_uppgift_i_spec_001(id_: str) -> str:
    return f"{TASKS_001}- [ ] {id_} Ny uppgift i spec 001\n"


@pytest.mark.scenario("002", "us3_s1")
def test_002_us3_s1_nasta_med_sokvag_raknar_med_alla_specars_tasks(repo: Repo) -> None:
    svar = _nasta(repo, SPEC_002)
    assert (svar.stdout.strip(), svar.returncode) == ("T241", 0), svar.stderr


@pytest.mark.scenario("002", "us3_s2")
def test_002_us3_s2_nasta_utan_sokvag_raknar_med_alla_specars_tasks(repo: Repo) -> None:
    svar = _nasta(repo)
    assert (svar.stdout.strip(), svar.returncode) == ("T241", 0), svar.stderr


def _t250_i_en_oppen_pr(repo: Repo) -> None:
    diff = "\n".join(
        [
            f"diff --git a/{SPEC_001} b/{SPEC_001}",
            f"--- a/{SPEC_001}",
            f"+++ b/{SPEC_001}",
            "@@ -3,2 +3,3 @@",
            " - [X] T239 Klar uppgift",
            " - [ ] T240 Den högsta i spec 001",
            "+- [ ] T250 Ny uppgift i spec 001",
            "",
        ]
    )
    (repo.gh / "pr-lista.json").write_text('[{"number": 7}]')
    (repo.gh / "pr-7.diff").write_text(diff)


def _t250_pa_main(repo: Repo) -> None:
    """En annan session har pushat T250 till `main`. Klonen har inte hämtat den."""
    annan = repo.rot.parent / "annan-klon"
    _git(repo.rot.parent, repo.miljo, "clone", "--quiet", str(repo.origin), str(annan))
    _skriv(annan, SPEC_001, _ny_uppgift_i_spec_001("T250"))
    _committa_och_pusha(annan, repo.miljo, "T250")


def _t250_i_en_annan_worktree(repo: Repo) -> None:
    """En annan worktree har lagt till T250 utan att committa."""
    annan = repo.rot.parent / "annan-worktree"
    _git(repo.rot, repo.miljo, "worktree", "add", "--quiet", "-b", "annan", str(annan))
    _skriv(annan, SPEC_001, _ny_uppgift_i_spec_001("T250"))


def _t250_i_arbetskopian(repo: Repo) -> None:
    _skriv(repo.rot, SPEC_001, _ny_uppgift_i_spec_001("T250"))


@pytest.mark.parametrize(
    "lagg_till_t250",
    [_t250_i_en_oppen_pr, _t250_pa_main, _t250_i_en_annan_worktree, _t250_i_arbetskopian],
    ids=lambda kalla: kalla.__name__.removeprefix("_t250_"),
)
def test_nasta_raknar_med_id_i_en_annan_specs_tasks(
    repo: Repo, lagg_till_t250: Callable[[Repo], None]
) -> None:
    """`nasta` räknar med alla `specs/*/tasks.md` i varje källa (research R37 punkt 4, T237)."""
    lagg_till_t250(repo)
    svar = _nasta(repo, SPEC_002)
    assert (svar.stdout.strip(), svar.returncode) == ("T251", 0), svar.stderr


def test_worktree_som_saknar_en_specs_tasks_hoppas_over_med_varning(repo: Repo) -> None:
    """Spec 002, edge case: en `tasks.md` som saknas i en worktree hoppas över (T230)."""
    gammal = repo.rot.parent / "gammal-worktree"
    _git(repo.rot, repo.miljo, "worktree", "add", "--quiet", "-b", "gammal", str(gammal))
    (gammal / SPEC_002).unlink()
    svar = _nasta(repo, SPEC_002)
    assert (svar.stdout.strip(), svar.returncode) == ("T241", 0), svar.stderr
    assert svar.stderr != ""
