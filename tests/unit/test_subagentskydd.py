"""Hooken som håller förgranskaren och utforskaren till att läsa (research R35, R37 punkt 6).

Hooken prövas som helhet: anropet kommer som JSON på standard in, projektkatalogen står i
CLAUDE_PROJECT_DIR och svaret är 0 (tillåt) eller 2 (neka, med skälet på standard fel).
`Bash` har en spärrlista (T240): läsande kommandon tillåts, det som ändrar repot, GitHub
eller filer nekas. `Read`, `Grep` och `Glob` får läsa i repot och i sessionens
`tool-results/` och scratchpad, som hooken känner igen ur anropets `session_id` och
`transcript_path`.
"""

import io
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import subagentskydd as skript

PROJEKT = Path("/repo/dj-piggvar")
TILLAT = 0
NEKA = 2

# Sessionen som anropet kommer från, som Claude Code lägger dem: utskriften i
# `~/.claude/projects/<projektmapp>/<session>.jsonl`, stora utdata i
# `<projektmapp>/<session>/tool-results/` och scratchpad i
# `<tmp>/claude-<uid>/<projektmapp>/<session>/scratchpad`.
SESSION = "1a2b3c4d-0000-4000-8000-000000000001"
ANNAN_SESSION = "9f8e7d6c-0000-4000-8000-000000000002"
PROJEKTMAPP = Path("/Users/agaren/.claude/projects/-repo-dj-piggvar")
TRANSKRIPT = PROJEKTMAPP / f"{SESSION}.jsonl"
TOOL_RESULTS = PROJEKTMAPP / SESSION / "tool-results"
ANDRA_SESSIONENS_TOOL_RESULTS = PROJEKTMAPP / ANNAN_SESSION / "tool-results"
TMP = Path("/private/tmp/claude-501/-repo-dj-piggvar")
SCRATCHPAD = TMP / SESSION / "scratchpad"
ANDRA_SESSIONENS_SCRATCHPAD = TMP / ANNAN_SESSION / "scratchpad"


def i_sessionen(anrop: dict[str, object]) -> dict[str, object]:
    """Anropet med fälten som Claude Code skickar om sessionen."""
    return {
        "session_id": SESSION,
        "transcript_path": str(TRANSKRIPT),
        "cwd": str(PROJEKT),
        "hook_event_name": "PreToolUse",
        **anrop,
    }


def bash(kommando: str) -> dict[str, object]:
    return i_sessionen({"tool_name": "Bash", "tool_input": {"command": kommando}})


def verktyg(namn: str, indata: dict[str, str]) -> dict[str, object]:
    return i_sessionen({"tool_name": namn, "tool_input": indata})


def kor_hooken(monkeypatch: pytest.MonkeyPatch, anrop: object) -> int:
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(PROJEKT))
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(anrop)))
    return skript.main()


def namnges(namn: str, text: str) -> bool:
    """Sant om namnet står i texten som ett eget ord, inte som en del av ett längre ord."""
    return re.search(rf"(?<![\w-]){re.escape(namn)}(?![\w-])", text) is not None


# --- spec 002 US3 scenario 6: läsande kommandon tillåts, med pipes, citattecken och flaggor ---

LASANDE_KOMMANDON = [
    'grep -n "def \\|avsnittet" scripts/uppgifter.py | head',
    'grep -c -F -e "- [" specs/002-arbetssatt/tasks.md',
    "git grep -n T240 HEAD -- specs/002-arbetssatt/tasks.md",
    "git show HEAD:scripts/uppgifter.py | sed -n '1,40p'",
    "git show origin/main:CLAUDE.md; git log --oneline -5",
    "git log --oneline origin/main..HEAD && git diff --stat origin/main...HEAD",
    "git ls-tree -r --name-only HEAD specs",
    "git fetch origin main",
    "wc -l $(git ls-files scripts)",
    "rg -n 'T240' specs",
    "grep -P 'T24\\d' specs/002-arbetssatt/tasks.md",
    "grep -rnq --color=always TILLATNA scripts",
    "grep -f monster.txt scripts",
    "grep -E 'TILLATNA|NEKA' scripts",
    "grep -rn /api/prisforslag src",
    "grep -rn TILLATNA {scripts,tests}",
    "grep -rn T240 *",
    "grep -rn '[X]' specs",
    'grep -n "a > b" README.md',
    f"cat {TOOL_RESULTS}/b0bv3ssu3.txt | head -50",
    f"tail -n 20 {SCRATCHPAD}/utdata.txt",
    "find specs -name '*.md' | sort | uniq",
    "ls -la specs/002-arbetssatt",
    "jq '.tool_name' tests/unit/anrop.json",
    "gh pr view 107 --json title,body,files",
    "gh pr diff 107 --name-only; gh pr checks 107",
    "gh issue view 103",
    "gh issue list --state open --limit 5",
    "gh project item-list 1 --owner Zappiamo-AB --format json",
    "gh api repos/Zappiamo-AB/dj-piggvar/pulls/107/comments",
    "gh api -X GET search/issues -f q='repo:Zappiamo-AB/dj-piggvar konflikt'",
    "gh api -X GET search/issues --raw-field q=konflikt",
    "gh pr status",
    "gh search issues konflikt --repo Zappiamo-AB/dj-piggvar",
    "gh run list --workflow bocka-av.yml --limit 5",
    "gh run view 123456",
    "gh project field-list 1 --owner Zappiamo-AB --format json",
    'grep -n "git push" CLAUDE.md',
    "grep -rn 'rm -rf' docs",
    "git log --oneline 2>/dev/null | head",
    "gh pr checks 107 2>&1 | tail -5",
    "uv run pytest tests/unit/test_uppgifter.py",
    "make check",
    "python3 scripts/uppgifter.py nasta",
]


@pytest.mark.parametrize("kommando", LASANDE_KOMMANDON)
def test_002_us3_s6_lasande_kommandon_tillats(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, bash(kommando)) == TILLAT


# --- spec 002 US3 scenario 7: sessionens tool-results/ och scratchpad går att läsa ---


@pytest.mark.parametrize(
    ("namn", "indata"),
    [
        ("Read", {"file_path": f"{TOOL_RESULTS}/b0bv3ssu3.txt"}),
        ("Read", {"file_path": f"{SCRATCHPAD}/utdata.txt"}),
        ("Grep", {"pattern": "T240", "path": str(TOOL_RESULTS)}),
        ("Grep", {"pattern": "T240", "path": f"{SCRATCHPAD}/utdata.txt"}),
        ("Glob", {"pattern": "*.txt", "path": str(TOOL_RESULTS)}),
        ("Glob", {"pattern": f"{SCRATCHPAD}/**/*.txt"}),
    ],
)
def test_002_us3_s7_sessionens_tool_results_och_scratchpad_far_lasas(
    monkeypatch: pytest.MonkeyPatch, namn: str, indata: dict[str, str]
) -> None:
    assert kor_hooken(monkeypatch, verktyg(namn, indata)) == TILLAT


@pytest.mark.parametrize(
    ("namn", "indata"),
    [
        ("Read", {"file_path": f"{ANDRA_SESSIONENS_TOOL_RESULTS}/b0bv3ssu3.txt"}),
        ("Read", {"file_path": f"{ANDRA_SESSIONENS_SCRATCHPAD}/utdata.txt"}),
        ("Read", {"file_path": f"{TOOL_RESULTS}/../../../../../.aws/credentials"}),
        ("Read", {"file_path": f"{SCRATCHPAD}/../../../../hemligt.txt"}),
        ("Grep", {"pattern": "token", "path": str(ANDRA_SESSIONENS_TOOL_RESULTS)}),
        ("Glob", {"pattern": f"{ANDRA_SESSIONENS_SCRATCHPAD}/**/*"}),
    ],
)
def test_andra_sessioners_tool_results_och_scratchpad_far_inte_lasas(
    monkeypatch: pytest.MonkeyPatch, namn: str, indata: dict[str, str]
) -> None:
    assert kor_hooken(monkeypatch, verktyg(namn, indata)) == NEKA


def test_tool_results_far_inte_lasas_nar_anropet_saknar_sessionen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Utan `session_id` och `transcript_path` kan hooken inte avgöra vems utdata det är."""
    anrop = {"tool_name": "Read", "tool_input": {"file_path": f"{TOOL_RESULTS}/b0bv3ssu3.txt"}}
    assert kor_hooken(monkeypatch, anrop) == NEKA


@pytest.mark.parametrize(
    ("namn", "indata"),
    [
        ("Read", {"file_path": "/repo/dj-piggvar/CLAUDE.md"}),
        ("Read", {"file_path": "specs/001-webbplats-pris-bokning/spec.md"}),
        ("Grep", {"pattern": "/etc/passwd", "path": "src"}),
        ("Grep", {"pattern": "radtext"}),
        ("Glob", {"pattern": "src/**/*.py"}),
        ("Glob", {"pattern": "**/*.md", "path": "/repo/dj-piggvar/docs"}),
    ],
)
def test_lasning_inne_i_repot_tillats(
    monkeypatch: pytest.MonkeyPatch, namn: str, indata: dict[str, str]
) -> None:
    assert kor_hooken(monkeypatch, verktyg(namn, indata)) == TILLAT


@pytest.mark.parametrize(
    ("namn", "indata"),
    [
        ("Read", {"file_path": "/Users/agaren/.aws/credentials"}),
        ("Read", {"file_path": "~/.ssh/id_ed25519"}),
        ("Read", {"file_path": "../annat-repo/.env"}),
        ("Read", {"file_path": "/repo/dj-piggvar-kopia/hemligt.txt"}),
        ("Grep", {"pattern": "token", "path": "/Users/agaren/.claude"}),
        ("Glob", {"pattern": "/Users/agaren/**/*.pem"}),
        ("Glob", {"pattern": "../../**/*", "path": "src"}),
    ],
)
def test_lasning_utanfor_repot_och_sessionen_nekas(
    monkeypatch: pytest.MonkeyPatch, namn: str, indata: dict[str, str]
) -> None:
    assert kor_hooken(monkeypatch, verktyg(namn, indata)) == NEKA


# --- spec 002 US3 scenario 8: spärrlistan nekas, med ett skäl som namnger kommandot ---

SPARRLISTAN = [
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
    ("git ls-remote --upload-pack='touch x' origin", "--upload-pack"),
    ("gh pr merge 107 --squash", "gh pr merge"),
    ("gh pr close 107", "gh pr close"),
    ("gh pr ready 107", "gh pr ready"),
    ("gh pr edit 107 --add-label granska-igen", "gh pr edit"),
    ("gh pr comment 107 --body hej", "gh pr comment"),
    ("gh pr review 107 --approve", "gh pr review"),
    ("gh api -X POST repos/Zappiamo-AB/dj-piggvar/issues", "gh api"),
    ("gh api --method PATCH repos/Zappiamo-AB/dj-piggvar/issues/103", "gh api"),
    ("gh api repos/Zappiamo-AB/dj-piggvar/issues -f title=fynd", "gh api"),
    ("gh api graphql -F nummer=103 -f query=x", "gh api"),
    ("gh issue close 103", "gh issue close"),
    ("gh issue edit 103 --add-label konflikt", "gh issue edit"),
    ("gh issue comment 103 --body hej", "gh issue comment"),
    ("rm -rf src", "rm"),
    ("mv README.md LASMIG.md", "mv"),
    ("cp README.md kopia.md", "cp"),
    ("gh pr diff 107 > diff.txt", ">"),
    ("git log --oneline >> logg.txt", ">"),
    ("sed -i '' 's/a/b/' CLAUDE.md", "sed -i"),
    ("sed -i.bak 's/a/b/' CLAUDE.md", "sed -i"),
    ("find . -name '*.pyc' -exec rm {} +", "-exec"),
    ("find . -name '*.pyc' -delete", "-delete"),
    ("grep -r --filter='*:gh pr merge 90 --squash' T222 specs", "--filter"),
    ("grep -r '--filter=sh' T222 specs", "--filter"),
    ("grep --save-config=.ugrep T222 specs", "--save-config"),
    ("rg --pre sh T240 specs", "--pre"),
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
]

I_EN_KEDJA_ELLER_PIPE = [
    ("gh pr view 107; git push", "git push"),
    ("git log --oneline -5 && rm -rf src", "rm"),
    ("git status || git commit -am fel", "git commit"),
    ("gh pr diff 107 | tee diff.txt", "tee"),
    ("cat CLAUDE.md | sed -i 's/a/b/' CLAUDE.md", "sed -i"),
    ("grep -rn T240 specs | head\ngit push", "git push"),
    ("gh pr view $(gh pr merge 107)", "gh pr merge"),
    ("gh pr view `git push`", "git push"),
    ('grep -rn "$(git push)" specs', "git push"),
]


def nekas_med_namnet(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], kommando: str
) -> str:
    """Kör hooken, kontrollera att den nekar och ge skälet på standard fel."""
    assert kor_hooken(monkeypatch, bash(kommando)) == NEKA
    return capsys.readouterr().err


@pytest.mark.parametrize(("kommando", "namn"), SPARRLISTAN + I_EN_KEDJA_ELLER_PIPE)
def test_002_us3_s8_kommandon_pa_sparrlistan_nekas_och_namnges(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    kommando: str,
    namn: str,
) -> None:
    assert namnges(namn, nekas_med_namnet(monkeypatch, capsys, kommando))


@pytest.mark.parametrize(
    "kommando",
    [
        "gh issue create --title 'Fynd' --body 'Från PR 107'",
        "gh project item-edit --id PVTI_x --project-id PVT_y --field-id F --text Review",
    ],
)
def test_002_us3_s8_forgranskaren_och_utforskaren_skapar_inga_issues_och_flyttar_inga_kort(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    kommando: str,
) -> None:
    """Det gör efterarbetaren (research R37 punkt 6)."""
    namn = " ".join(kommando.split()[:3])
    assert namnges(namn, nekas_med_namnet(monkeypatch, capsys, kommando))


# --- det som hooken inte kan avgöra nekas ---


@pytest.mark.parametrize("kommando", ["   ", 'gh pr view "61', 'grep -rn "TILLATNA scripts'])
def test_tomt_eller_otolkbart_kommando_nekas(
    monkeypatch: pytest.MonkeyPatch, kommando: str
) -> None:
    assert kor_hooken(monkeypatch, bash(kommando)) == NEKA


def test_hooken_slapper_igenom_verktyget_som_lamnar_svaret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    anrop = verktyg("SubagentHandback", {"message": "Status: granskad"})
    assert kor_hooken(monkeypatch, anrop) == TILLAT


def test_hooken_svarar_2_och_forklarar_nar_den_nekar(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert kor_hooken(monkeypatch, bash("git push")) == NEKA
    assert "Subagenten" in capsys.readouterr().err


@pytest.mark.parametrize(
    "anrop",
    [
        {"tool_name": "Bash", "tool_input": {}},
        {"tool_name": "Bash", "tool_input": "gh pr diff 61"},
        {"tool_name": "Write", "tool_input": {"file_path": "CLAUDE.md"}},
        {"tool_name": "Edit", "tool_input": {"file_path": f"{SCRATCHPAD}/utdata.txt"}},
        {"tool_input": {"command": "gh pr diff 61"}},
        "inte ett anrop",
    ],
)
def test_hooken_nekar_nar_den_inte_kan_avgora(
    monkeypatch: pytest.MonkeyPatch, anrop: object
) -> None:
    assert kor_hooken(monkeypatch, anrop) == NEKA


def test_hooken_nekar_trasig_json(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO("inte json"))
    assert skript.main() == NEKA


def test_hooken_nekar_utan_projektkatalog(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(bash("gh pr diff 61"))))
    assert skript.main() == NEKA
