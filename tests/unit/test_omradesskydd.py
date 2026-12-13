"""Hooken som håller subagenterna i R36 till sina områden (research R36 punkt 3 och 6, T216).

Hooken prövas som helhet: rollen är första argumentet, anropet kommer som JSON på standard in,
projektkatalogen står i CLAUDE_PROJECT_DIR och svaret är 0 (tillåt) eller 2 (neka).
"""

import io
import json
import sys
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


# --- efterarbetare: Bash bara med tillåtlistan, ett kommando i taget ---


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
def test_efterarbetaren_far_kora_kommandona_pa_tillatlistan(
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
        "gh pr create --draft",
        "gh issue edit 73 --add-label konflikt",
        "gh issue delete 73",
        "gh project item-delete 1 --id PVTI_x",
        "gh run rerun 123456",
        "gh api repos/Zappiamo-AB/dj-piggvar/pulls/79",
        "gh",
        "git push origin HEAD",
        "git commit -m fel",
        "git checkout main",
        "git status",
        "rm -rf src",
        "uv run pytest",
        "make check",
        "python3 scripts/uppgifter.py nasta",
    ],
)
def test_efterarbetaren_far_inte_kora_kommandon_utanfor_tillatlistan(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


@pytest.mark.parametrize(
    "kommando",
    [
        "gh pr view 79; gh pr merge 79",
        "gh pr view 79 && gh pr merge 79",
        "gh pr view 79 || gh issue close 73",
        "gh pr diff 79 | sh",
        "gh pr diff 79 > fil.txt",
        "gh pr view $(gh pr merge 79)",
        "gh pr view `gh pr merge 79`",
        "gh pr view 79\ngh pr merge 79",
    ],
)
def test_efterarbetarens_tillatna_kommando_kan_inte_bara_med_sig_ett_annat(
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
        'gh issue create --title "Fynd" --body "hemma i $HOME"',
        'gh issue create --title "Fynd" --body "det är `gh pr merge 79`"',
        'gh issue create --title "Fynd" --body "det är $(gh pr merge 79)"',
        "gh issue create --title 'Fynd' --body \"a | b `gh pr merge 79`\"",
    ],
)
def test_efterarbetaren_nekas_backtick_och_dollar_inom_dubbla_citattecken(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    """Inom dubbla citattecken kör skalet det som står efter backtick och `$`."""
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


@pytest.mark.parametrize(
    "kommando",
    [
        "gh issue create --title 'Fynd' --body 'a | b'; gh pr merge 79",
        "gh issue create --title 'Fynd' --body 'a | b' && gh pr merge 79",
        "gh pr view 79 --json title --jq '.title | length' | sh",
        "gh issue create --title 'Fynd' --body 'a > b' > fil.txt",
        "gh issue create --title 'Fynd' --body 'a | b'\ngh pr merge 79",
        "gh issue create --title 'Fynd' --body 'a | b' $(gh pr merge 79)",
        "gh issue create --title 'Fynd' --body 'a | b' `gh pr merge 79`",
        'gh issue create --title "Fynd" --body "a | b"; gh pr merge 79',
        'gh issue create --title "Fynd" --body "a | b" | sh',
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
        "git diff '--output=fil.txt'",
        "'gh pr view 79 | cat'",
    ],
)
def test_efterarbetarens_citattecken_oppnar_inte_tillatlistan(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


def test_efterarbetaren_nekas_flaggor_fore_underkommandot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash("git -c core.pager=sh log")) == NEKA


@pytest.mark.parametrize(
    "kommando",
    [
        "git diff --output=fil.txt",
        "git diff --output fil.txt",
        "git diff origin/main...HEAD --output=fil.txt -- src/",
        "git log --output=fil.txt",
        "git show --output=fil.txt HEAD",
    ],
)
def test_efterarbetarens_git_kommandon_far_inte_skriva_till_en_fil(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


@pytest.mark.parametrize(
    "kommando",
    [
        "git diff --no-index /etc/passwd /dev/null",
        "git diff --no-index src/a.py src/b.py",
        "git diff --stat --no-index /Users/agaren/.aws/config /dev/null",
    ],
)
def test_efterarbetarens_git_diff_far_inte_lasa_med_no_index(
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
def test_efterarbetarens_grep_foljer_reglerna_for_citattecken(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    """Inom enkla citattecken tillåts allt, inom dubbla allt utom backtick, `$` och `\\`."""
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == TILLAT


@pytest.mark.parametrize(
    "kommando",
    [
        'grep -rn "$(gh pr merge 79)" specs',
        'grep -rn "`gh pr merge 79`" specs',
        'grep -rn "hemma i $HOME" specs',
        'grep -c "^- \\[X\\]" specs/001-webbplats-pris-bokning/tasks.md',
    ],
)
def test_efterarbetarens_grep_nekas_backtick_dollar_och_snedstreck_inom_dubbla_citattecken(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -rn T222 specs; gh pr merge 79",
        "grep -rn T222 specs && gh pr merge 79",
        "grep -rn T222 specs || gh issue close 73",
        "grep -rn T222 specs | sh",
        "grep -rn T222 specs > fil.txt",
        "grep -rn $(gh pr merge 79) specs",
        "grep -rn `gh pr merge 79` specs",
        "grep -rn T222 specs\ngh pr merge 79",
        "grep -rn T222 specs # 'gh pr merge 79'",
        "grep -E 'T221|T222' specs | sh",
        "grep -E 'T221|T222' specs; gh pr merge 79",
        'grep -rn "T222 specs',
        "'grep -rn T222 specs'",
    ],
)
def test_efterarbetarens_grep_kan_inte_bara_med_sig_ett_annat_kommando(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


@pytest.mark.parametrize(
    "kommando",
    [
        "rg T222 specs",
        "rg --pre sh T222 specs",
        "rg --pre=sh T222 specs",
    ],
)
def test_efterarbetaren_far_inte_kora_rg_eftersom_pre_kor_ett_kommando(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


# --- efterarbetare: grep bara med flaggor på tillåtlistan (research R36 punkt 6 och R35
# punkt 2, förgranskningen av #90) ---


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
    ],
)
def test_efterarbetarens_grep_far_ha_flaggorna_pa_tillatlistan(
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
        "grep -f monster.txt specs",
        "grep -rnf monster.txt specs",
        "grep --file=monster.txt specs",
    ],
)
def test_efterarbetarens_grep_far_inte_lasa_monster_ur_en_fil(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -P T222 specs",
        "grep -q T222 specs",
        "grep -z T222 specs",
        "grep -rnq T222 specs",
        "grep -r --color=always T222 specs",
        "grep --recursive T222 specs",
        "grep --config=.ugrep T222 specs",
        "grep --include-from=filer.txt T222 specs",
        "grep --exclude-from=filer.txt T222 specs",
        "grep -r -- T222 specs",
    ],
)
def test_efterarbetarens_grep_nekas_flaggor_utanfor_tillatlistan(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    """Alla ord som börjar med `-` och inte står på tillåtlistan nekas."""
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
def test_efterarbetarens_tillatlista_over_flaggor_galler_bara_grep(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == TILLAT


# --- efterarbetare: klamrar nekas utanför citattecken (research R36 punkt 6,
# agentgranskningen av #90) ---


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -rn T222 {'--filter=*:gh pr merge 90 --squash',specs}",
        "grep -rn T222 {specs,'--filter=sh'}",
        "grep -rn T222 {specs,docs}",
        "grep -rn T222 specs/001-webbplats-pris-bokning/{spec,tasks}.md",
        "grep -rn a{2} specs",
        "grep -rn { specs",
        "grep -rn } specs",
        "git diff origin/main...HEAD -- {src,tests}",
        "git diff {'--output=fil.txt',HEAD}",
        "gh pr view {79,80}",
    ],
)
def test_efterarbetaren_nekas_klamrar_utanfor_citattecken(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    """Skalet gör `{'--filter=…',specs}` till en flagga och en sökväg efter hookens prövning."""
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -rn 'a{2}' specs",
        "grep -rn 'T22{1,2}' specs docs",
        'grep -rn "a{2}" specs',
        "gh pr view 79 --json title,state --jq '{titel: .title, lage: .state}'",
        "gh issue create --title 'Fynd' --body 'hooken nekar {a,b} utanför citattecken'",
        'gh issue create --title "Fynd" --body "hooken nekar {a,b}"',
    ],
)
def test_efterarbetaren_far_ha_klamrar_inom_citattecken(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    """Inom citattecken expanderar skalet inte klamrar, till exempel i `--jq`."""
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == TILLAT


# --- efterarbetare: ett ord får inte börja med ett jokertecken (research R36 punkt 6 och
# R35 punkt 2, agentgranskningen av #90) ---


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -rn T222 *",
        "grep -rn T222 ?",
        "grep -rn T222 [a-z]*",
        "grep -rn T222 *.md",
        "grep -rn T222 specs *",
        "grep -rn * specs",
        "git diff *",
        "git diff origin/main...HEAD -- *",
        "git log -p -- ?",
        "git show [a-z]*",
    ],
)
def test_efterarbetaren_nekas_ett_ord_som_borjar_med_ett_jokertecken_i_grep_och_git(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    """Skalet byter ut `*` mot filnamnen efter att hooken har prövat kommandot.

    En fil i repots rot med ett namn som börjar med `--filter=` blir då en flagga.
    """
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -rn T222 '*'",
        'grep -rn T222 "*"',
        "grep -rn T222 '?'",
        "grep -rn '[X]' specs",
        'grep -rn "[X]" specs',
        "git diff origin/main...HEAD -- '*.py'",
        'git log -p -- "[a-z]*"',
    ],
)
def test_efterarbetaren_nekas_ett_ord_som_borjar_med_ett_jokertecken_ocksa_inom_citattecken(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == NEKA


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -rn T222 src/*",
        "grep -rn T222 specs/*/tasks.md",
        "grep -rn T222 scripts/[a-z]*.py",
        "grep -rn T22? specs",
        "grep -rn 'T22[12]' specs",
        "grep -rn --include=*.md T222 specs",
        "git diff origin/main...HEAD -- src/*",
        "git log --oneline -- 'tests/unit/*.py'",
    ],
)
def test_efterarbetaren_far_ha_ett_jokertecken_langre_in_i_ordet(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    """`src/*` expanderar till sökvägar som börjar med `src/`, aldrig till en flagga."""
    assert kor_hooken(monkeypatch, EFTERARBETARE, bash(kommando)) == TILLAT


@pytest.mark.parametrize(
    "kommando",
    [
        "gh issue create --title '[001] Uppskjutet fynd' --body 'Från PR 90'",
        'gh issue create --title "[001] Uppskjutet fynd" --body "Från PR 90"',
        "gh issue list --search '[001]'",
    ],
)
def test_efterarbetarens_regel_om_jokertecken_galler_bara_grep_och_git(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    """Kortens titlar börjar med `[NNN]`, så `gh` får ha sådana ord."""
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
