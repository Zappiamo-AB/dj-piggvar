"""Hooken som håller subagenterna i R36 till sina områden (research R36 punkt 3 och 6, T216).

Efterarbetarens `Bash` har en spärrlista i stället för en tillåtlista (research R37 punkt 6,
T240). Testskrivarens och implementerarens regler är oförändrade.

Sedan T246 räknas varje worktree som `git worktree list` visar som repot (research R36
punkt 13). De testerna skapar riktiga worktrees i `tmp_path`.

Hooken prövas som helhet: rollen är första argumentet, anropet kommer som JSON på standard in,
projektkatalogen står i CLAUDE_PROJECT_DIR och svaret är 0 (tillåt) eller 2 (neka).
"""

import io
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import omradesskydd as skript

PROJEKT = Path("/repo/dj-piggvar")
TILLAT = 0
NEKA = 2

TESTSKRIVARE = "testskrivare"
IMPLEMENTERARE = "implementerare"
EFTERARBETARE = "efterarbetare"
ALLA_ROLLER = [TESTSKRIVARE, IMPLEMENTERARE, EFTERARBETARE]
SKRIVANDE_ROLLER = [TESTSKRIVARE, IMPLEMENTERARE]
SKRIVVERKTYG = ["Edit", "Write"]
KODHALSA = "mcp__codescene__code_health_review"
# Alternativen i fältet Status på boarden (research R37 punkt 6, *Ändrat 2027-01-01*).
DONE = "079a49db"
REVIEW = "b982ade8"
SATT_FALT = "gh project item-edit --id PVTI_x --project-id PVT_y --field-id F"


def kor_hooken(
    monkeypatch: pytest.MonkeyPatch, roll: str, anrop: object, projekt: Path = PROJEKT
) -> int:
    monkeypatch.setattr(sys, "argv", ["omradesskydd.py", roll])
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(projekt))
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(anrop)))
    return skript.main()


def bash(kommando: str) -> dict[str, object]:
    return {"tool_name": "Bash", "tool_input": {"command": kommando}}


def skrivning(verktyg: str, sokvag: str) -> dict[str, object]:
    return {"tool_name": verktyg, "tool_input": {"file_path": sokvag}}


# --- testskrivare: Edit och Write bara under tests/ ---


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize(
    "sokvag",
    [
        "tests/unit/test_omradesskydd.py",
        "/repo/dj-piggvar/tests/unit/test_omradesskydd.py",
        "./tests/conftest.py",
        "tests/e2e/../unit/test_pris.py",
    ],
)
def test_testskrivaren_far_skriva_under_tests(
    monkeypatch: pytest.MonkeyPatch, verktyg: str, sokvag: str
) -> None:
    assert kor_hooken(monkeypatch, TESTSKRIVARE, skrivning(verktyg, sokvag)) == TILLAT


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize(
    "sokvag",
    [
        "src/djpiggvar/pris/doman/regler.py",
        "scripts/omradesskydd.py",
        "config/prisregler.toml",
        "content/sv/ui.toml",
        "docs/drift.md",
        "specs/001-webbplats-pris-bokning/spec.md",
        ".specify/memory/constitution.md",
        ".claude/agents/testskrivare.md",
        "CLAUDE.md",
        "/repo/dj-piggvar/src/djpiggvar/__init__.py",
        "tests/../src/djpiggvar/__init__.py",
        "tests-kopia/test_pris.py",
    ],
)
def test_testskrivaren_far_inte_skriva_utanfor_tests(
    monkeypatch: pytest.MonkeyPatch, verktyg: str, sokvag: str
) -> None:
    assert kor_hooken(monkeypatch, TESTSKRIVARE, skrivning(verktyg, sokvag)) == NEKA


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize(
    "sokvag",
    [
        "/Users/agaren/tests/test_pris.py",
        "~/tests/test_pris.py",
        "../annat-repo/tests/test_pris.py",
        "/repo/dj-piggvar-kopia/tests/test_pris.py",
    ],
)
def test_testskrivaren_far_inte_skriva_i_tests_utanfor_repot(
    monkeypatch: pytest.MonkeyPatch, verktyg: str, sokvag: str
) -> None:
    assert kor_hooken(monkeypatch, TESTSKRIVARE, skrivning(verktyg, sokvag)) == NEKA


def test_testskrivaren_nar_inte_ut_ur_tests_genom_en_symbolisk_lank(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    projekt = tmp_path / "repo"
    (projekt / "tests").mkdir(parents=True)
    (projekt / "src").mkdir()
    (projekt / "tests" / "lank").symlink_to(projekt / "src")
    anrop = skrivning("Write", "tests/lank/kod.py")
    assert kor_hooken(monkeypatch, TESTSKRIVARE, anrop, projekt) == NEKA


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize(
    "sokvag",
    [
        "Tests/unit/test_pris.py",
        "TESTS/conftest.py",
        "/repo/dj-piggvar/Tests/conftest.py",
        "tests/../Tests/unit/test_pris.py",
    ],
)
def test_testskrivaren_far_skriva_under_tests_oavsett_skiftlage(
    monkeypatch: pytest.MonkeyPatch, verktyg: str, sokvag: str
) -> None:
    """På ett filsystem som inte skiljer på stora och små bokstäver är `Tests/` `tests/`."""
    assert kor_hooken(monkeypatch, TESTSKRIVARE, skrivning(verktyg, sokvag)) == TILLAT


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize(
    "sokvag",
    [
        "Src/djpiggvar/__init__.py",
        "SPECS/001-webbplats-pris-bokning/spec.md",
        "claude.md",
        "Tests-kopia/test_pris.py",
        "Tests/../src/djpiggvar/__init__.py",
        "/Users/agaren/Tests/test_pris.py",
    ],
)
def test_testskrivaren_far_inte_skriva_utanfor_tests_med_annat_skiftlage(
    monkeypatch: pytest.MonkeyPatch, verktyg: str, sokvag: str
) -> None:
    assert kor_hooken(monkeypatch, TESTSKRIVARE, skrivning(verktyg, sokvag)) == NEKA


def test_testskrivaren_far_skriva_under_tests_nar_projektet_ar_en_symbolisk_lank(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    riktigt = tmp_path / "riktigt"
    (riktigt / "tests").mkdir(parents=True)
    lank = tmp_path / "lank"
    lank.symlink_to(riktigt)
    anrop = skrivning("Write", str(riktigt / "tests" / "test_ny.py"))
    assert kor_hooken(monkeypatch, TESTSKRIVARE, anrop, lank) == TILLAT


# --- implementerare: Edit och Write inte under tests/ eller i de styrande dokumenten ---


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize(
    "sokvag",
    [
        "src/djpiggvar/pris/doman/regler.py",
        "/repo/dj-piggvar/src/djpiggvar/pris/doman/regler.py",
        "scripts/omradesskydd.py",
        "config/prisregler.toml",
        "content/sv/ui.toml",
        "design-system/tokens.css",
        ".github/workflows/ci.yml",
        "Makefile",
        "docs/drift.md",
        "docs/doman/ordlista.md",
        "infra/app.py",
    ],
)
def test_implementeraren_far_skriva_i_resten_av_repot(
    monkeypatch: pytest.MonkeyPatch, verktyg: str, sokvag: str
) -> None:
    assert kor_hooken(monkeypatch, IMPLEMENTERARE, skrivning(verktyg, sokvag)) == TILLAT


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize(
    "sokvag",
    [
        "tests/unit/test_omradesskydd.py",
        "/repo/dj-piggvar/tests/conftest.py",
        "./tests/e2e/test_us1.py",
        "src/../tests/unit/test_pris.py",
    ],
)
def test_implementeraren_far_inte_skriva_under_tests(
    monkeypatch: pytest.MonkeyPatch, verktyg: str, sokvag: str
) -> None:
    assert kor_hooken(monkeypatch, IMPLEMENTERARE, skrivning(verktyg, sokvag)) == NEKA


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize(
    "sokvag",
    [
        "specs/001-webbplats-pris-bokning/spec.md",
        "specs/001-webbplats-pris-bokning/tasks.md",
        ".specify/memory/constitution.md",
        ".claude/agents/implementerare.md",
        ".claude/settings.json",
        "CLAUDE.md",
        "./CLAUDE.md",
        "/repo/dj-piggvar/CLAUDE.md",
        "src/../CLAUDE.md",
        "/repo/dj-piggvar/specs/001-webbplats-pris-bokning/research.md",
    ],
)
def test_implementeraren_far_inte_skriva_i_de_styrande_dokumenten(
    monkeypatch: pytest.MonkeyPatch, verktyg: str, sokvag: str
) -> None:
    assert kor_hooken(monkeypatch, IMPLEMENTERARE, skrivning(verktyg, sokvag)) == NEKA


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize(
    "sokvag",
    [
        "/Users/agaren/.zshrc",
        "~/.ssh/config",
        "../annat-repo/src/kod.py",
        "/repo/dj-piggvar-kopia/src/kod.py",
    ],
)
def test_implementeraren_far_inte_skriva_utanfor_repot(
    monkeypatch: pytest.MonkeyPatch, verktyg: str, sokvag: str
) -> None:
    assert kor_hooken(monkeypatch, IMPLEMENTERARE, skrivning(verktyg, sokvag)) == NEKA


def test_implementeraren_nar_inte_tests_genom_en_symbolisk_lank(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    projekt = tmp_path / "repo"
    (projekt / "tests").mkdir(parents=True)
    (projekt / "src").mkdir()
    (projekt / "src" / "lank").symlink_to(projekt / "tests")
    anrop = skrivning("Write", "src/lank/test_pris.py")
    assert kor_hooken(monkeypatch, IMPLEMENTERARE, anrop, projekt) == NEKA


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize(
    "sokvag",
    [
        "Tests/unit/test_pris.py",
        "TESTS/conftest.py",
        "/repo/dj-piggvar/Tests/conftest.py",
        "src/../Tests/unit/test_pris.py",
        "Specs/001-webbplats-pris-bokning/spec.md",
        "SPECS/001-webbplats-pris-bokning/tasks.md",
        ".Specify/memory/constitution.md",
        ".SPECIFY/memory/constitution.md",
        ".Claude/agents/implementerare.md",
        ".CLAUDE/settings.json",
        "claude.md",
        "Claude.md",
        "CLAUDE.MD",
        "/repo/dj-piggvar/claude.md",
    ],
)
def test_implementeraren_nar_inte_de_stangda_omradena_med_annat_skiftlage(
    monkeypatch: pytest.MonkeyPatch, verktyg: str, sokvag: str
) -> None:
    """På ett filsystem som inte skiljer på stora och små bokstäver är `claude.md` `CLAUDE.md`."""
    assert kor_hooken(monkeypatch, IMPLEMENTERARE, skrivning(verktyg, sokvag)) == NEKA


def test_implementeraren_nar_inte_ut_ur_repot_genom_en_symbolisk_lank(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    projekt = tmp_path / "repo"
    utanfor = tmp_path / "utanfor"
    (projekt / "src").mkdir(parents=True)
    utanfor.mkdir()
    (projekt / "src" / "lank").symlink_to(utanfor)
    anrop = skrivning("Write", "src/lank/kod.py")
    assert kor_hooken(monkeypatch, IMPLEMENTERARE, anrop, projekt) == NEKA


# --- repots alla worktrees (research R36 punkt 13, T246) ---


@dataclass(frozen=True)
class Worktrees:
    """Ett git-repo i `huvud` och en worktree till i `annan`, bredvid varandra."""

    huvud: Path
    annan: Path


def kor_git(katalog: Path, *argument: str) -> None:
    """Kör git i katalogen utan användarens egen git-konfiguration."""
    miljo = {
        **os.environ,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
    }
    subprocess.run(["git", *argument], cwd=katalog, env=miljo, check=True, capture_output=True)


def skapa_repo(huvud: Path) -> None:
    """Ett git-repo med en första commit, så att det går att lägga till en worktree."""
    huvud.mkdir(parents=True)
    kor_git(huvud, "init", "-q")
    kor_git(huvud, "commit", "-q", "--allow-empty", "-m", "start")


@pytest.fixture
def worktrees(tmp_path: Path) -> Worktrees:
    huvud = tmp_path / "huvud"
    annan = tmp_path / "annan"
    skapa_repo(huvud)
    kor_git(huvud, "worktree", "add", "-q", "-b", "annan", str(annan))
    return Worktrees(huvud=huvud, annan=annan)


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize("fil", ["tests/unit/test_pris.py", "Tests/conftest.py"])
def test_testskrivaren_far_skriva_under_tests_i_en_annan_worktree(
    monkeypatch: pytest.MonkeyPatch, worktrees: Worktrees, verktyg: str, fil: str
) -> None:
    anrop = skrivning(verktyg, str(worktrees.annan / fil))
    assert kor_hooken(monkeypatch, TESTSKRIVARE, anrop, worktrees.huvud) == TILLAT


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize(
    "fil",
    ["src/djpiggvar/__init__.py", "docs/drift.md", "CLAUDE.md", "tests-kopia/test_pris.py"],
)
def test_testskrivaren_far_inte_skriva_utanfor_tests_i_en_annan_worktree(
    monkeypatch: pytest.MonkeyPatch, worktrees: Worktrees, verktyg: str, fil: str
) -> None:
    anrop = skrivning(verktyg, str(worktrees.annan / fil))
    assert kor_hooken(monkeypatch, TESTSKRIVARE, anrop, worktrees.huvud) == NEKA


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize(
    "fil", ["src/djpiggvar/__init__.py", "scripts/omradesskydd.py", "docs/drift.md"]
)
def test_implementeraren_far_skriva_i_resten_av_en_annan_worktree(
    monkeypatch: pytest.MonkeyPatch, worktrees: Worktrees, verktyg: str, fil: str
) -> None:
    anrop = skrivning(verktyg, str(worktrees.annan / fil))
    assert kor_hooken(monkeypatch, IMPLEMENTERARE, anrop, worktrees.huvud) == TILLAT


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize(
    "fil",
    [
        "tests/unit/test_pris.py",
        "Tests/conftest.py",
        "specs/001-webbplats-pris-bokning/spec.md",
        ".specify/memory/constitution.md",
        ".claude/agents/implementerare.md",
        "CLAUDE.md",
        "claude.md",
    ],
)
def test_implementeraren_far_inte_skriva_under_tests_eller_i_styrande_dokument_i_en_annan_worktree(
    monkeypatch: pytest.MonkeyPatch, worktrees: Worktrees, verktyg: str, fil: str
) -> None:
    anrop = skrivning(verktyg, str(worktrees.annan / fil))
    assert kor_hooken(monkeypatch, IMPLEMENTERARE, anrop, worktrees.huvud) == NEKA


@pytest.mark.parametrize(
    ("roll", "fil"),
    [(TESTSKRIVARE, "tests/unit/test_pris.py"), (IMPLEMENTERARE, "src/djpiggvar/__init__.py")],
)
def test_rollerna_nar_huvudworktreen_fran_en_annan_worktree(
    monkeypatch: pytest.MonkeyPatch, worktrees: Worktrees, roll: str, fil: str
) -> None:
    anrop = skrivning("Write", str(worktrees.huvud / fil))
    assert kor_hooken(monkeypatch, roll, anrop, worktrees.annan) == TILLAT


@pytest.mark.parametrize(
    ("roll", "fil"),
    [(TESTSKRIVARE, "tests/unit/test_pris.py"), (IMPLEMENTERARE, "src/djpiggvar/__init__.py")],
)
def test_rollerna_far_skriva_i_sin_egen_worktree_nar_repot_har_flera(
    monkeypatch: pytest.MonkeyPatch, worktrees: Worktrees, roll: str, fil: str
) -> None:
    assert kor_hooken(monkeypatch, roll, skrivning("Write", fil), worktrees.huvud) == TILLAT


@pytest.mark.parametrize(
    ("roll", "fil"),
    [(TESTSKRIVARE, "tests/unit/test_pris.py"), (IMPLEMENTERARE, "src/djpiggvar/__init__.py")],
)
def test_en_sokvag_utanfor_alla_worktrees_nekas(
    monkeypatch: pytest.MonkeyPatch, worktrees: Worktrees, roll: str, fil: str
) -> None:
    utanfor = worktrees.huvud.parent / "utanfor"
    anrop = skrivning("Write", str(utanfor / fil))
    assert kor_hooken(monkeypatch, roll, anrop, worktrees.huvud) == NEKA


def test_en_worktree_som_ligger_i_en_annan_raknas_fran_sin_egen_rot(
    monkeypatch: pytest.MonkeyPatch, worktrees: Worktrees
) -> None:
    """Filen ligger i den inre worktreen, så `tests/` där är testskrivarens område."""
    inre = worktrees.huvud / ".claude" / "worktrees" / "inre"
    kor_git(worktrees.huvud, "worktree", "add", "-q", "-b", "inre", str(inre))
    anrop = skrivning("Write", str(inre / "tests" / "test_pris.py"))
    assert kor_hooken(monkeypatch, TESTSKRIVARE, anrop, worktrees.huvud) == TILLAT


def test_implementeraren_nar_inte_tests_i_en_worktree_som_ligger_i_en_annan(
    monkeypatch: pytest.MonkeyPatch, worktrees: Worktrees
) -> None:
    inre = worktrees.huvud / "worktrees" / "inre"
    kor_git(worktrees.huvud, "worktree", "add", "-q", "-b", "inre", str(inre))
    anrop = skrivning("Write", str(inre / "tests" / "test_pris.py"))
    assert kor_hooken(monkeypatch, IMPLEMENTERARE, anrop, worktrees.huvud) == NEKA


def test_testskrivaren_nar_inte_src_i_en_annan_worktree_genom_en_symbolisk_lank(
    monkeypatch: pytest.MonkeyPatch, worktrees: Worktrees
) -> None:
    (worktrees.annan / "tests").mkdir()
    (worktrees.annan / "src").mkdir()
    (worktrees.annan / "tests" / "lank").symlink_to(worktrees.annan / "src")
    anrop = skrivning("Write", str(worktrees.annan / "tests" / "lank" / "kod.py"))
    assert kor_hooken(monkeypatch, TESTSKRIVARE, anrop, worktrees.huvud) == NEKA


@pytest.mark.parametrize(
    ("roll", "fil"),
    [(TESTSKRIVARE, "tests/unit/test_pris.py"), (IMPLEMENTERARE, "src/djpiggvar/__init__.py")],
)
def test_en_projektkatalog_utan_git_ar_fortfarande_repot(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, roll: str, fil: str
) -> None:
    projekt = tmp_path / "projekt"
    projekt.mkdir()
    anrop = skrivning("Write", str(projekt / fil))
    assert kor_hooken(monkeypatch, roll, anrop, projekt) == TILLAT


@pytest.mark.parametrize(
    ("roll", "fil"),
    [(TESTSKRIVARE, "tests/unit/test_pris.py"), (IMPLEMENTERARE, "src/djpiggvar/__init__.py")],
)
def test_en_projektkatalog_utan_git_galler_bara_sig_sjalv(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, roll: str, fil: str
) -> None:
    projekt = tmp_path / "projekt"
    projekt.mkdir()
    anrop = skrivning("Write", str(tmp_path / "granne" / fil))
    assert kor_hooken(monkeypatch, roll, anrop, projekt) == NEKA


def test_bara_projektkatalogen_galler_nar_git_inte_gar_att_kora(
    monkeypatch: pytest.MonkeyPatch, worktrees: Worktrees, tmp_path: Path
) -> None:
    tom = tmp_path / "utan-git"
    tom.mkdir()
    monkeypatch.setenv("PATH", str(tom))
    anrop = skrivning("Write", str(worktrees.annan / "tests" / "test_pris.py"))
    assert kor_hooken(monkeypatch, TESTSKRIVARE, anrop, worktrees.huvud) == NEKA


# --- .git är stängd för implementeraren (research R36 punkt 13, T247) ---


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize(
    "fil", [".git/config", ".git/hooks/pre-commit", ".GIT/config", ".Git/hooks/pre-commit"]
)
def test_implementeraren_far_inte_skriva_i_huvudklonens_git_katalog(
    monkeypatch: pytest.MonkeyPatch, worktrees: Worktrees, verktyg: str, fil: str
) -> None:
    """Med små bokstäver som de andra leden: `.GIT/config` är `.git/config` på macOS."""
    anrop = skrivning(verktyg, str(worktrees.huvud / fil))
    assert kor_hooken(monkeypatch, IMPLEMENTERARE, anrop, worktrees.huvud) == NEKA


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize("fil", [".git/config", ".git/hooks/pre-commit", ".GIT/config"])
def test_implementeraren_far_inte_skriva_i_huvudklonens_git_katalog_fran_en_annan_worktree(
    monkeypatch: pytest.MonkeyPatch, worktrees: Worktrees, verktyg: str, fil: str
) -> None:
    anrop = skrivning(verktyg, str(worktrees.huvud / fil))
    assert kor_hooken(monkeypatch, IMPLEMENTERARE, anrop, worktrees.annan) == NEKA


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize("fil", [".git/config", ".GIT/config"])
def test_implementeraren_far_inte_skriva_i_git_katalogen_med_relativ_sokvag(
    monkeypatch: pytest.MonkeyPatch, worktrees: Worktrees, verktyg: str, fil: str
) -> None:
    anrop = skrivning(verktyg, fil)
    assert kor_hooken(monkeypatch, IMPLEMENTERARE, anrop, worktrees.huvud) == NEKA


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize("fil", [".git", ".GIT"])
def test_implementeraren_far_inte_skriva_filen_git_i_en_lankad_worktree(
    monkeypatch: pytest.MonkeyPatch, worktrees: Worktrees, verktyg: str, fil: str
) -> None:
    """I en länkad worktree är `.git` en fil som pekar på huvudklonen."""
    anrop = skrivning(verktyg, str(worktrees.annan / fil))
    assert kor_hooken(monkeypatch, IMPLEMENTERARE, anrop, worktrees.huvud) == NEKA


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize("fil", [".git", ".GIT"])
def test_implementeraren_far_inte_skriva_filen_git_i_sin_egen_lankade_worktree(
    monkeypatch: pytest.MonkeyPatch, worktrees: Worktrees, verktyg: str, fil: str
) -> None:
    anrop = skrivning(verktyg, fil)
    assert kor_hooken(monkeypatch, IMPLEMENTERARE, anrop, worktrees.annan) == NEKA


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize("fil", [".gitignore", ".gitattributes", ".github/workflows/ci.yml"])
def test_implementeraren_far_skriva_filer_som_borjar_med_git_i_namnet(
    monkeypatch: pytest.MonkeyPatch, worktrees: Worktrees, verktyg: str, fil: str
) -> None:
    """Bara ledet `.git` är stängt, inte led som börjar med samma bokstäver."""
    anrop = skrivning(verktyg, str(worktrees.annan / fil))
    assert kor_hooken(monkeypatch, IMPLEMENTERARE, anrop, worktrees.huvud) == TILLAT


# --- efterarbetare: ändrar inga filer ---


@pytest.mark.parametrize("verktyg", SKRIVVERKTYG)
@pytest.mark.parametrize(
    "sokvag",
    [
        "tests/unit/test_pris.py",
        "src/djpiggvar/pris/doman/regler.py",
        "docs/drift.md",
        "specs/001-webbplats-pris-bokning/tasks.md",
        "/Users/agaren/.zshrc",
    ],
)
def test_efterarbetaren_far_inte_skriva_filer(
    monkeypatch: pytest.MonkeyPatch, verktyg: str, sokvag: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, skrivning(verktyg, sokvag)) == NEKA


# --- testskrivare och implementerare: Bash utan git commit, git push och gh ---


@pytest.mark.parametrize("roll", SKRIVANDE_ROLLER)
@pytest.mark.parametrize(
    "kommando",
    [
        "git status",
        "git diff",
        "git log --oneline origin/main..HEAD",
        "make check",
        "uv run pytest tests/unit/test_omradesskydd.py",
        "uv run ruff check tests && uv run ruff format tests",
        "uv run pytest tests/unit | tail -n 5",
    ],
)
def test_skrivande_roller_far_kora_andra_kommandon(
    monkeypatch: pytest.MonkeyPatch, roll: str, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, roll, bash(kommando)) == TILLAT


@pytest.mark.parametrize("roll", SKRIVANDE_ROLLER)
@pytest.mark.parametrize(
    "kommando",
    [
        "git commit -m fel",
        "git commit --amend --no-edit",
        "git push",
        "git push origin HEAD",
        "gh pr view 79",
        "gh pr create --draft",
        "gh issue list",
        "gh project item-edit --id x",
        "gh api repos/Zappiamo-AB/dj-piggvar/pulls/79",
    ],
)
def test_skrivande_roller_far_inte_kora_git_commit_git_push_eller_gh(
    monkeypatch: pytest.MonkeyPatch, roll: str, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, roll, bash(kommando)) == NEKA


@pytest.mark.parametrize("roll", SKRIVANDE_ROLLER)
@pytest.mark.parametrize(
    "kommando",
    [
        "git status; git commit -m fel",
        "git add -A;git commit -m fel",
        "make check && git commit -m fel",
        "make check && git push",
        "uv run pytest || gh pr comment 79 --body rott",
        "git diff | gh gist create",
        "git commit -m fel && make check",
        "gh pr view 79 | cat",
    ],
)
def test_skrivande_roller_far_inte_gomma_kommandona_i_en_kedja(
    monkeypatch: pytest.MonkeyPatch, roll: str, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, roll, bash(kommando)) == NEKA


@pytest.mark.parametrize("roll", SKRIVANDE_ROLLER)
@pytest.mark.parametrize(
    "kommando",
    [
        "make check\ngit commit -m x",
        "make check\ngit push",
        "git status\ngh pr view 79",
        "make check\n\ngit commit -m x",
        "make check \n git push origin HEAD",
        "git status\nmake check\ngh pr create --draft",
        "python3 -c 'a = 1\nb = 2'\ngit commit -m x",
        'echo "rad ett\nrad två"\ngit push',
    ],
)
def test_skrivande_roller_far_inte_gomma_kommandona_efter_en_radbrytning(
    monkeypatch: pytest.MonkeyPatch, roll: str, kommando: str
) -> None:
    """En radbrytning utanför citattecken skiljer kommandon, precis som `;`."""
    assert kor_hooken(monkeypatch, roll, bash(kommando)) == NEKA


@pytest.mark.parametrize("roll", SKRIVANDE_ROLLER)
@pytest.mark.parametrize(
    "kommando",
    [
        "python3 -c 'import sys\nprint(sys.version)'",
        "python3 -c 'x = 1\ngh = 2\nprint(gh)'",
        "python3 -c 'rader = 1\ngit commit'",
        'echo "rad ett\ngit push gör huvudagenten"',
        "git status\nmake check",
        "make check\n",
    ],
)
def test_skrivande_roller_far_ha_radbrytning_inom_citattecken(
    monkeypatch: pytest.MonkeyPatch, roll: str, kommando: str
) -> None:
    """En radbrytning inom citattecken skiljer inte kommandon, till exempel i `python3 -c`."""
    assert kor_hooken(monkeypatch, roll, bash(kommando)) == TILLAT


@pytest.mark.parametrize("roll", SKRIVANDE_ROLLER)
@pytest.mark.parametrize(
    "kommando",
    [
        "make check  # kör testerna\ngit commit -m x",
        "make check # x\ngh pr view 1",
        "make check # x\ngit push",
        "git status # läget\nmake check # testerna\ngh pr create --draft",
        "make check #\ngit commit -m x",
        "echo a#b\ngit push",
    ],
)
def test_skrivande_roller_far_inte_gomma_kommandona_efter_en_kommentar(
    monkeypatch: pytest.MonkeyPatch, roll: str, kommando: str
) -> None:
    """En kommentar med `#` slutar vid radbrytningen, som fortfarande skiljer kommandon."""
    assert kor_hooken(monkeypatch, roll, bash(kommando)) == NEKA


@pytest.mark.parametrize("roll", SKRIVANDE_ROLLER)
@pytest.mark.parametrize(
    "kommando",
    [
        "make check # kör testerna",
        "make check  # kör testerna",
        "make check # kör testerna\n",
        "make check # kör testerna\ngit status",
        "make check  # kör testerna\nuv run pytest tests/unit",
        "git status # läget\nmake check # testerna",
        "python3 -c 'x = 1  # ett\nprint(x)'",
    ],
)
def test_skrivande_roller_far_ha_en_kommentar_utan_nekat_kommando_efter(
    monkeypatch: pytest.MonkeyPatch, roll: str, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, roll, bash(kommando)) == TILLAT


@pytest.mark.parametrize("roll", SKRIVANDE_ROLLER)
@pytest.mark.parametrize("kommando", ['git status "oavslutat', "echo 'oavslutat"])
def test_skrivande_roller_nekas_ett_kommando_som_inte_gar_att_tolka(
    monkeypatch: pytest.MonkeyPatch, roll: str, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, roll, bash(kommando)) == NEKA


# --- efterarbetare: Bash med spärrlistan (research R37 punkt 6, T240) ---


def namnges(namn: str, text: str) -> bool:
    """Sant om namnet står i texten som ett eget ord, inte som en del av ett längre ord."""
    return re.search(rf"(?<![\w-]){re.escape(namn)}(?![\w-])", text) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        'grep -n "def \\|avsnittet" scripts/uppgifter.py | head',
        'grep -c -F -e "- [" specs/002-arbetssatt/tasks.md',
        "git grep -n T240 HEAD -- specs/002-arbetssatt/tasks.md",
        "git show HEAD:scripts/uppgifter.py | sed -n '1,40p'",
        "git show origin/main:CLAUDE.md; git log --oneline -5",
        "git log --oneline origin/main..HEAD && git diff --stat origin/main...HEAD",
        "git ls-tree -r --name-only HEAD specs",
        "git status",
        "wc -l $(git ls-files scripts)",
        "rg -n 'T240' specs",
        "grep -P 'T24\\d' specs/002-arbetssatt/tasks.md",
        "grep -rnq --color=always T222 specs",
        "grep -f monster.txt specs",
        "grep -r -- T222 specs",
        'grep -c "^- \\[X\\]" specs/001-webbplats-pris-bokning/tasks.md',
        'grep -rn "hemma i $HOME" specs',
        'grep -n "a > b" README.md',
        "cat /Users/agaren/.claude/projects/-repo-dj-piggvar/s/tool-results/b0bv3ssu3.txt | head",
        "find specs -name '*.md' | sort | uniq",
        "ls -la specs/002-arbetssatt",
        "jq '.items[0].id' tests/unit/kort.json",
        "gh pr view 107 --json title,body | jq .title",
        "gh api repos/Zappiamo-AB/dj-piggvar/pulls/107",
        "gh api -X GET search/issues -f q='repo:Zappiamo-AB/dj-piggvar konflikt'",
        "gh api -X GET search/issues --raw-field q=konflikt",
        "gh pr status",
        "gh search issues konflikt --repo Zappiamo-AB/dj-piggvar",
        'grep -n "git push" CLAUDE.md',
        "grep -rn 'rm -rf' docs",
        "git log --oneline 2>/dev/null | head",
        "gh pr checks 107 2>&1 | tail -5",
        "uv run pytest tests/unit/test_uppgifter.py",
        "make check",
        "python3 scripts/uppgifter.py nasta",
    ],
)
@pytest.mark.scenario("002", "us3_s6")
def test_002_us3_s6_efterarbetaren_far_kora_lasande_kommandon(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == TILLAT


@pytest.mark.parametrize(
    "sokvag",
    [
        "/Users/agaren/.claude/projects/-repo-dj-piggvar/s/tool-results/b0bv3ssu3.txt",
        "/private/tmp/claude-501/-repo-dj-piggvar/s/scratchpad/utdata.txt",
        "/repo/annat-repo/README.md",
    ],
)
def test_efterarbetarens_read_provar_inga_sokvagar(
    monkeypatch: pytest.MonkeyPatch, sokvag: str
) -> None:
    """Som förut, till skillnad från förgranskaren och utforskaren (research R37 punkt 6)."""
    anrop = {"tool_name": "Read", "tool_input": {"file_path": sokvag}}
    assert kor_hooken(monkeypatch, EFTERARBETARE, anrop) == TILLAT


@pytest.mark.parametrize(
    ("kommando", "namn"),
    [
        ("git commit -m fel", "git commit"),
        ("git push origin HEAD", "git push"),
        ("git -C ../annat-repo push", "git push"),
        ("git merge origin/main", "git merge"),
        ("git rebase origin/main", "git rebase"),
        ("git reset --hard HEAD~1", "git reset"),
        ("git checkout main", "git checkout"),
        ("git switch -c ny-gren", "git switch"),
        ("git stash", "git stash"),
        ("git tag v1.0", "git tag"),
        ("git fetch origin main:main", "git fetch"),
        ("git fetch origin pull/107/head:pr-107", "git fetch"),
        ("git fetch --upload-pack=touch origin", "--upload-pack"),
        ("gh pr merge 107 --squash", "gh pr merge"),
        ("gh pr close 107", "gh pr close"),
        ("gh pr ready 107", "gh pr ready"),
        ("gh pr edit 107 --add-label granska-igen", "gh pr edit"),
        ("gh pr comment 107 --body hej", "gh pr comment"),
        ("gh pr review 107 --approve", "gh pr review"),
        ("gh api -X POST repos/Zappiamo-AB/dj-piggvar/issues", "gh api"),
        ("gh api --method PATCH repos/Zappiamo-AB/dj-piggvar/issues/103", "gh api"),
        ("gh api repos/Zappiamo-AB/dj-piggvar/issues -f title=fynd", "gh api"),
        ("gh issue close 103", "gh issue close"),
        ("gh issue edit 103 --add-label konflikt", "gh issue edit"),
        ("gh issue comment 103 --body hej", "gh issue comment"),
        ("rm -rf src", "rm"),
        ("mv README.md LASMIG.md", "mv"),
        ("cp README.md kopia.md", "cp"),
        ("gh pr diff 107 > diff.txt", ">"),
        ("git log --oneline >> logg.txt", ">"),
        ("sed -i '' 's/a/b/' CLAUDE.md", "sed -i"),
        ("find . -name '*.pyc' -exec rm {} +", "-exec"),
        ("find . -name '*.pyc' -delete", "-delete"),
        ("grep --save-config=.ugrep T222 specs", "--save-config"),
        ("rg --pre=sh T240 specs", "--pre"),
        ("git diff --output=diff.txt origin/main...HEAD", "--output"),
        ("sed --in-place 's/a/b/' CLAUDE.md", "--in-place"),
        ("find . -name '*.pyc' -execdir rm {} +", "-execdir"),
        ("find . -name '*.pyc' -ok rm {} \\;", "-ok"),
        ("gh pr create --draft --title x --body y", "gh pr create"),
        ("gh issue delete 103", "gh issue delete"),
        ("gh project item-delete 1 --id PVTI_x", "gh project item-delete"),
        ("gh run rerun 123456", "gh run rerun"),
        ("gh api repos/Zappiamo-AB/dj-piggvar/issues --field title=fynd", "gh api"),
        ("gh api repos/Zappiamo-AB/dj-piggvar/issues --raw-field title=fynd", "gh api"),
        ("gh pr view 107; git push", "git push"),
        ("git log --oneline -5 && rm -rf src", "rm"),
        ("gh pr diff 107 | tee diff.txt", "tee"),
        ("grep -rn T240 specs | head\ngh pr merge 107", "gh pr merge"),
        ("gh pr view $(gh pr merge 107)", "gh pr merge"),
    ],
)
@pytest.mark.scenario("002", "us3_s8")
def test_002_us3_s8_efterarbetaren_nekas_kommandon_pa_sparrlistan_med_namnet(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    kommando: str,
    namn: str,
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA
    assert namnges(namn, capsys.readouterr().err)


@pytest.mark.parametrize(
    "kommando",
    [
        f"{SATT_FALT} --single-select-option-id {DONE}",
        f"{SATT_FALT} --single-select-option-id={DONE}",
        f"{SATT_FALT} --single-select-option-id '{DONE}'",
        f'{SATT_FALT} --single-select-option-id "{DONE}"',
        f'{SATT_FALT} --single-select-option-id="{DONE}"',
        f"gh project item-edit --single-select-option-id {DONE} --id PVTI_x --field-id F",
        f"git status && {SATT_FALT} --single-select-option-id {DONE}",
        f"{SATT_FALT} --single-select-option-id={DONE}; git status",
        f"FOO=1 {SATT_FALT} --single-select-option-id {DONE}",
        f"/usr/bin/{SATT_FALT} --single-select-option-id {DONE}",
    ],
)
@pytest.mark.scenario("002", "us3_s8")
def test_002_us3_s8_efterarbetaren_nekas_satta_status_done(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], kommando: str
) -> None:
    """Done stänger issuen och sätts av boarden (T442, research R37 punkt 6)."""
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA
    skal = capsys.readouterr().err
    assert namnges("gh project item-edit", skal)
    assert "Done" in skal


@pytest.mark.parametrize(
    "kommando",
    [
        f"{SATT_FALT} --single-select-option-id {REVIEW}",
        f"{SATT_FALT} --single-select-option-id={REVIEW}",
        f"git status && {SATT_FALT} --single-select-option-id '{REVIEW}'",
        f"{SATT_FALT} --text 13/25",
        f"{SATT_FALT} --text Done",
    ],
)
def test_efterarbetaren_far_satta_andra_alternativ_och_textfalt(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == TILLAT


@pytest.mark.parametrize(
    "kommando",
    [
        "gh project field-list 1 --owner Zappiamo-AB --format json",
        "gh project item-list 1 --owner Zappiamo-AB --format json",
        "gh project item-edit --id PVTI_x --project-id PVT_y --field-id F --text Review",
        "gh pr view 79 --json title,body,state",
        'gh pr view 79 --json "title,body"',
        "gh pr diff 79",
        "gh pr checks 79",
        "gh run list --workflow bocka-av.yml --limit 5",
        "gh run view 123456",
        "gh issue view 73",
        "gh issue list --state open",
        'gh issue create --title "Uppskjutet fynd" --body "Fran PR 79"',
        "git log --oneline origin/main..HEAD",
        "git diff origin/main...HEAD -- src/",
        "git show origin/main:specs/001-webbplats-pris-bokning/tasks.md",
        "git fetch origin main",
    ],
)
def test_efterarbetaren_far_kora_sina_gh_och_git_kommandon(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == TILLAT


@pytest.mark.parametrize(
    "kommando",
    ["gh pr merge 79", "gh pr merge 79 --squash", "gh pr close 79", "gh issue close 73"],
)
def test_efterarbetaren_far_aldrig_merga_eller_stanga(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


@pytest.mark.parametrize(
    "kommando",
    [
        "gh pr comment 79 --body hej",
        "gh pr review 79 --approve",
        "gh pr edit 79 --add-label granska-igen",
        "gh pr ready 79",
        "gh issue edit 73 --add-label konflikt",
        "git push origin HEAD",
        "git commit -m fel",
        "git checkout main",
        "rm -rf src",
    ],
)
def test_efterarbetaren_far_inte_kora_kommandon_pa_sparrlistan(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


@pytest.mark.parametrize(
    "kommando",
    [
        "gh pr view 79; gh pr merge 79",
        "gh pr view 79 && gh pr merge 79",
        "gh pr view 79 || gh issue close 73",
        "gh pr diff 79 > fil.txt",
        "gh pr view $(gh pr merge 79)",
        "gh pr view `gh pr merge 79`",
        "gh pr view 79\ngh pr merge 79",
    ],
)
def test_efterarbetarens_kommando_kan_inte_bara_med_sig_ett_nekat(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


@pytest.mark.parametrize(
    "kommando",
    [
        "gh issue create --title 'Fynd' --body 'rad ett\nrad två'",
        "gh issue create --title 'Fynd' --body 'filen `scripts/omradesskydd.py` nekar'",
        "gh issue create --title 'Fynd' --body 'a | b'",
        "gh issue create --title 'Fynd' --body 'a & b'",
        "gh issue create --title 'Fynd' --body 'a > b'",
        "gh issue create --title 'Fynd' --body 'a; b'",
        "gh issue create --title 'Fynd' --body 'texten $(gh pr merge 79) körs inte här'",
        "gh issue create --title 'Fynd' --body 'säger \"hej\" och `gh pr merge 79`'",
        "gh project item-list 1 --owner Zappiamo-AB --format json"
        " --jq '.items[] | select(.content.number == 12) | .id'",
    ],
)
def test_efterarbetaren_far_ha_alla_tecken_inom_enkla_citattecken(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    """Inom enkla citattecken kör skalet ingenting."""
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == TILLAT


@pytest.mark.parametrize(
    "kommando",
    [
        'gh issue create --title "Fynd" --body "a | b"',
        'gh issue create --title "Fynd" --body "a & b"',
        'gh issue create --title "Fynd" --body "a > b"',
        'gh issue create --title "Fynd" --body "a; b"',
        'gh issue create --title "Fynd" --body "rad ett\nrad två"',
        'gh issue create --title "Fynd" --body "det är a | b"',
        'gh pr view 79 --json title --jq ".title | length"',
    ],
)
def test_efterarbetaren_far_ha_kedjetecken_och_radbrytning_inom_dubbla_citattecken(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == TILLAT


@pytest.mark.parametrize(
    "kommando",
    [
        'gh issue create --title "Fynd" --body "kör `gh pr merge 79`"',
        'gh issue create --title "Fynd" --body "kör $(gh pr merge 79)"',
        'gh issue create --title "Fynd" --body "det är `gh pr merge 79`"',
        'gh issue create --title "Fynd" --body "det är $(gh pr merge 79)"',
        "gh issue create --title 'Fynd' --body \"a | b `gh pr merge 79`\"",
    ],
)
def test_efterarbetaren_nekas_ett_nekat_kommando_i_backtick_eller_dollar_inom_dubbla_citattecken(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    """Inom dubbla citattecken kör skalet det som står efter backtick och `$`."""
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


@pytest.mark.parametrize(
    "kommando",
    [
        "gh issue create --title 'Fynd' --body 'a | b'; gh pr merge 79",
        "gh issue create --title 'Fynd' --body 'a | b' && gh pr merge 79",
        "gh issue create --title 'Fynd' --body 'a > b' > fil.txt",
        "gh issue create --title 'Fynd' --body 'a | b'\ngh pr merge 79",
        "gh issue create --title 'Fynd' --body 'a | b' $(gh pr merge 79)",
        "gh issue create --title 'Fynd' --body 'a | b' `gh pr merge 79`",
        'gh issue create --title "Fynd" --body "a | b"; gh pr merge 79',
        'gh issue create --title "Fynd" --body "rad ett\nrad två"\ngh pr merge 79',
        "gh issue create --title \"det är\" --body x; gh pr merge 79 'slut'",
        "gh issue create --title 'säger \"hej' --body x; gh pr merge 79 '\"'",
    ],
)
def test_efterarbetarens_citattecken_skyddar_inte_tecken_utanfor_dem(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


@pytest.mark.parametrize(
    "kommando",
    [
        "gh pr merge 79 --body 'a | b'",
        "gh issue close 73 --comment 'a | b'",
    ],
)
def test_efterarbetarens_citattecken_doljer_inte_ett_nekat_kommando(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


def test_efterarbetaren_nekas_trasiga_citattecken(monkeypatch: pytest.MonkeyPatch) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash('gh pr view "79')) == NEKA


# --- efterarbetare: läsande grep (research R36 punkt 6, T222) ---


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -rn T222 specs/001-webbplats-pris-bokning/tasks.md",
        "grep -c T222 specs/001-webbplats-pris-bokning/tasks.md",
        "grep -rn 'Klara uppgifter' docs",
        'grep -rn "Klara uppgifter" docs specs',
    ],
)
def test_efterarbetaren_far_kora_grep(monkeypatch: pytest.MonkeyPatch, kommando: str) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == TILLAT


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -E 'T221|T222' specs/001-webbplats-pris-bokning/tasks.md",
        "grep -c '^- \\[X\\]' specs/001-webbplats-pris-bokning/tasks.md",
        "grep -rn 'Refs #73' docs",
        "grep -rn 'kostar $5; eller `mer`' docs",
        'grep -rn "Refs #73" docs',
        'grep -E "T221|T222" specs/001-webbplats-pris-bokning/tasks.md',
    ],
)
def test_efterarbetarens_grep_far_ha_citattecken(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == TILLAT


@pytest.mark.parametrize(
    "kommando",
    [
        'grep -rn "$(gh pr merge 79)" specs',
        'grep -rn "`gh pr merge 79`" specs',
    ],
)
def test_efterarbetarens_grep_nekas_ett_nekat_kommando_inom_dubbla_citattecken(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    """Inom dubbla citattecken kör skalet det som står efter backtick och `$`."""
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -rn T222 specs; gh pr merge 79",
        "grep -rn T222 specs && gh pr merge 79",
        "grep -rn T222 specs || gh issue close 73",
        "grep -rn T222 specs > fil.txt",
        "grep -rn $(gh pr merge 79) specs",
        "grep -rn `gh pr merge 79` specs",
        "grep -rn T222 specs\ngh pr merge 79",
        "grep -E 'T221|T222' specs; gh pr merge 79",
        'grep -rn "T222 specs',
    ],
)
def test_efterarbetarens_grep_kan_inte_bara_med_sig_ett_nekat_kommando(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


def test_efterarbetaren_far_kora_rg(monkeypatch: pytest.MonkeyPatch) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash("rg -n T222 specs")) == TILLAT


@pytest.mark.parametrize("kommando", ["rg --pre sh T222 specs", "rg --pre=sh T222 specs"])
def test_efterarbetarens_rg_nekas_pre_eftersom_den_kor_ett_kommando(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


# --- efterarbetare: grep med valfria flaggor utom de som kör kommandon eller skriver filer
# (research R37 punkt 6) ---


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -r T222 specs",
        "grep -R T222 specs",
        "grep -rnciwxvohHsEF T222 specs",
        "grep -lL T222 specs",
        "grep -A3 T222 specs/001-webbplats-pris-bokning/tasks.md",
        "grep -B2 -C10 T222 specs/001-webbplats-pris-bokning/tasks.md",
        "grep -m1 T222 specs/001-webbplats-pris-bokning/tasks.md",
        "grep -rn -e T221 -e T222 specs",
        "grep -rn --include='*.md' T222 specs",
        "grep -rn --exclude='*.toml' T222 specs",
        "grep -rn --exclude-dir=node_modules T222 specs",
        "grep -rn --include=*.md --exclude-dir=.venv T222 specs docs",
        "grep -f monster.txt specs",
        "grep -rnf monster.txt specs",
        "grep --file=monster.txt specs",
        "grep -P T222 specs",
        "grep -q T222 specs",
        "grep -z T222 specs",
        "grep -rnq T222 specs",
        "grep -r --color=always T222 specs",
        "grep --recursive T222 specs",
        "grep --include-from=filer.txt T222 specs",
        "grep -r -- T222 specs",
    ],
)
def test_efterarbetarens_grep_far_ha_flaggor(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == TILLAT


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -r --filter='*:gh pr merge 90 --squash' T222 specs",
        "grep -r --filter=sh T222 specs",
        "grep -r '--filter=sh' T222 specs",
        'grep -r "--filter=sh" T222 specs',
        "grep -r T222 specs --filter=sh",
        "grep --save-config=.ugrep T222 specs",
        "grep --save-config T222 specs",
    ],
)
def test_efterarbetarens_grep_nekas_flaggor_som_kor_kommandon_eller_skriver_filer(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    """`grep` i `Bash` är ugrep: `--filter` kör ett kommando och `--save-config` skriver en fil."""
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


@pytest.mark.parametrize(
    "kommando",
    [
        "gh pr view 79 --json title,body --jq .title",
        "gh issue list --state open --limit 5",
        "git log --oneline -5 --format=%s",
        "git diff --stat origin/main...HEAD",
        "git fetch --prune origin",
    ],
)
def test_efterarbetarens_gh_och_git_far_ha_flaggor(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == TILLAT


# --- efterarbetare: klamrar och jokertecken (research R37 punkt 6) ---


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -rn T222 {'--filter=*:gh pr merge 90 --squash',specs}",
        "grep -rn T222 {specs,'--filter=sh'}",
    ],
)
def test_efterarbetaren_nekas_filter_ocksa_inom_klamrar(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    """Skalet gör `{'--filter=…',specs}` till en flagga och en sökväg när kommandot körs."""
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -rn T222 {specs,docs}",
        "grep -rn T222 specs/001-webbplats-pris-bokning/{spec,tasks}.md",
        "grep -rn a{2} specs",
        "grep -rn { specs",
        "grep -rn } specs",
        "git diff origin/main...HEAD -- {src,tests}",
        "gh pr view {79,80}",
        "grep -rn 'a{2}' specs",
        "grep -rn 'T22{1,2}' specs docs",
        'grep -rn "a{2}" specs',
        "gh pr view 79 --json title,state --jq '{titel: .title, lage: .state}'",
        "gh issue create --title 'Fynd' --body 'hooken nekar {a,b} utanför citattecken'",
        'gh issue create --title "Fynd" --body "hooken nekar {a,b}"',
    ],
)
def test_efterarbetaren_far_ha_klamrar(monkeypatch: pytest.MonkeyPatch, kommando: str) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == TILLAT


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -rn T222 *",
        "grep -rn T222 ?",
        "grep -rn T222 [a-z]*",
        "grep -rn T222 specs *",
        "git diff origin/main...HEAD -- *",
        "git show [a-z]*",
        "grep -rn T222 '*'",
        "grep -rn '[X]' specs",
        'git log -p -- "[a-z]*"',
        "grep -rn T222 src/*",
        "grep -rn T222 specs/*/tasks.md",
        "grep -rn T222 scripts/[a-z]*.py",
        "grep -rn T22? specs",
        "grep -rn 'T22[12]' specs",
        "grep -rn --include=*.md T222 specs",
        "git diff origin/main...HEAD -- src/*",
        "git log --oneline -- 'tests/unit/*.py'",
        "gh issue create --title '[001] Uppskjutet fynd' --body 'Från PR 90'",
        'gh issue create --title "[001] Uppskjutet fynd" --body "Från PR 90"',
        "gh issue list --search '[001]'",
    ],
)
def test_efterarbetaren_far_ha_jokertecken(monkeypatch: pytest.MonkeyPatch, kommando: str) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == TILLAT


# --- alla roller ---


@pytest.mark.parametrize("roll", ALLA_ROLLER)
@pytest.mark.parametrize("kommando", ["", "   "])
def test_tomt_kommando_nekas(monkeypatch: pytest.MonkeyPatch, roll: str, kommando: str) -> None:
    assert kor_hooken(monkeypatch, roll, bash(kommando)) == NEKA


@pytest.mark.parametrize("roll", ALLA_ROLLER)
@pytest.mark.parametrize(
    "anrop",
    [
        {"tool_name": "Read", "tool_input": {"file_path": "CLAUDE.md"}},
        {"tool_name": "Read", "tool_input": {"file_path": "/repo/dj-piggvar/tests/conftest.py"}},
        {"tool_name": "Grep", "tool_input": {"pattern": "radtext", "path": "src"}},
        {"tool_name": "Grep", "tool_input": {"pattern": "radtext"}},
        {"tool_name": "Glob", "tool_input": {"pattern": "specs/**/*.md"}},
        {"tool_name": "SubagentHandback", "tool_input": {"message": "Status: klar"}},
    ],
)
def test_alla_roller_far_lasa_och_lamna_sitt_svar(
    monkeypatch: pytest.MonkeyPatch, roll: str, anrop: dict[str, object]
) -> None:
    assert kor_hooken(monkeypatch, roll, anrop) == TILLAT


@pytest.mark.parametrize(
    ("roll", "fil"),
    [
        (TESTSKRIVARE, "tests/unit/test_omradesskydd.py"),
        (IMPLEMENTERARE, "scripts/omradesskydd.py"),
    ],
)
def test_testskrivaren_och_implementeraren_far_kora_kodhalsogranskningen(
    monkeypatch: pytest.MonkeyPatch, roll: str, fil: str
) -> None:
    """De två som skriver filer granskar dem själva (T224, research R36 punkt 3)."""
    anrop = {"tool_name": KODHALSA, "tool_input": {"file_path": fil}}
    assert kor_hooken(monkeypatch, roll, anrop) == TILLAT


def test_efterarbetaren_far_inte_kora_kodhalsogranskningen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Efterarbetaren skriver inga filer och har inget att granska."""
    anrop = {"tool_name": KODHALSA, "tool_input": {"file_path": "scripts/omradesskydd.py"}}
    assert kor_hooken(monkeypatch, EFTERARBETARE, anrop) == NEKA


@pytest.mark.parametrize("roll", ALLA_ROLLER)
@pytest.mark.parametrize(
    "anrop",
    [
        {"tool_name": "WebFetch", "tool_input": {"url": "https://example.com"}},
        {"tool_name": "NotebookEdit", "tool_input": {"notebook_path": "tests/bok.ipynb"}},
        {"tool_name": "Agent", "tool_input": {"prompt": "gör det åt mig"}},
        {"tool_name": "mcp__codescene__set_config", "tool_input": {}},
        {"tool_input": {"command": "git status"}},
    ],
)
def test_okant_verktyg_nekas(
    monkeypatch: pytest.MonkeyPatch, roll: str, anrop: dict[str, object]
) -> None:
    assert kor_hooken(monkeypatch, roll, anrop) == NEKA


@pytest.mark.parametrize("roll", ALLA_ROLLER)
@pytest.mark.parametrize(
    "anrop",
    [
        {"tool_name": "Bash", "tool_input": {}},
        {"tool_name": "Bash", "tool_input": "git status"},
        {"tool_name": "Write", "tool_input": {}},
        {"tool_name": "Edit", "tool_input": "tests/unit/test_pris.py"},
        "inte ett anrop",
    ],
)
def test_hooken_nekar_nar_den_inte_kan_avgora(
    monkeypatch: pytest.MonkeyPatch, roll: str, anrop: object
) -> None:
    assert kor_hooken(monkeypatch, roll, anrop) == NEKA


@pytest.mark.parametrize("roll", ["forgranskare", "huvudagent", "Testskrivare", ""])
@pytest.mark.parametrize(
    "anrop",
    [
        {"tool_name": "Read", "tool_input": {"file_path": "CLAUDE.md"}},
        {"tool_name": "Bash", "tool_input": {"command": "git status"}},
        {"tool_name": "Write", "tool_input": {"file_path": "tests/unit/test_pris.py"}},
    ],
)
def test_okand_roll_nekas(
    monkeypatch: pytest.MonkeyPatch, roll: str, anrop: dict[str, object]
) -> None:
    assert kor_hooken(monkeypatch, roll, anrop) == NEKA


def test_saknad_roll_nekas(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["omradesskydd.py"])
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(PROJEKT))
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(bash("git status"))))
    assert skript.main() == NEKA


@pytest.mark.parametrize("roll", ALLA_ROLLER)
def test_hooken_nekar_trasig_json(monkeypatch: pytest.MonkeyPatch, roll: str) -> None:
    monkeypatch.setattr(sys, "argv", ["omradesskydd.py", roll])
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(PROJEKT))
    monkeypatch.setattr(sys, "stdin", io.StringIO("inte json"))
    assert skript.main() == NEKA


@pytest.mark.parametrize("roll", ALLA_ROLLER)
def test_hooken_nekar_utan_projektkatalog(monkeypatch: pytest.MonkeyPatch, roll: str) -> None:
    anrop = {"tool_name": "Read", "tool_input": {"file_path": "CLAUDE.md"}}
    monkeypatch.setattr(sys, "argv", ["omradesskydd.py", roll])
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(anrop)))
    assert skript.main() == NEKA


@pytest.mark.parametrize(
    ("roll", "anrop"),
    [
        (TESTSKRIVARE, skrivning("Write", "src/djpiggvar/__init__.py")),
        (IMPLEMENTERARE, skrivning("Edit", "tests/unit/test_pris.py")),
        (IMPLEMENTERARE, bash("git commit -m fel")),
        (EFTERARBETARE, bash("gh pr merge 79")),
    ],
)
def test_hooken_forklarar_pa_standard_fel_nar_den_nekar(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    roll: str,
    anrop: dict[str, object],
) -> None:
    assert kor_hooken(monkeypatch, roll, anrop) == NEKA
    assert capsys.readouterr().err.strip() != ""
