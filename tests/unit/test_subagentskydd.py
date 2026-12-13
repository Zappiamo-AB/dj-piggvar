"""Hooken som håller subagenterna till att läsa repot och PR:en (research R35, T201, T206, T212)."""

import io
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import subagentskydd as skript


@pytest.mark.parametrize(
    "kommando",
    [
        "gh pr view 61 --json title,body,files",
        "gh pr diff 61",
        "gh pr checks 61",
        "git log --oneline origin/main..HEAD",
        "git diff origin/main...HEAD -- src/",
        "git show HEAD:specs/001-webbplats-pris-bokning/tasks.md",
        'gh pr view 61 --json "title,body"',
    ],
)
def test_kommandon_som_bara_laser_pr_en_tillats(kommando: str) -> None:
    assert skript.skal_att_neka(kommando) is None


@pytest.mark.parametrize(
    "kommando",
    [
        "gh pr comment 61 --body hej",
        "gh pr merge 61",
        "gh pr review 61 --approve",
        "gh api repos/Zappiamo-AB/dj-piggvar/pulls/61",
        "git push origin HEAD",
        "git commit -m fel",
        "rm -rf src",
        "uv run pytest",
        "python3 scripts/uppgifter.py nasta",
    ],
)
def test_kommandon_som_andrar_eller_kor_kod_nekas(kommando: str) -> None:
    assert skript.skal_att_neka(kommando) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "gh pr view 61; rm -rf src",
        "gh pr view 61 && git push",
        "gh pr diff 61 | sh",
        "gh pr diff 61 > fil.txt",
        "gh pr view $(git push)",
        "gh pr view `git push`",
        "gh pr view 61\ngit push",
    ],
)
def test_ett_tillatet_kommando_kan_inte_bara_med_sig_ett_annat(kommando: str) -> None:
    assert skript.skal_att_neka(kommando) is not None


def test_git_diff_far_inte_skriva_till_en_fil() -> None:
    assert skript.skal_att_neka("git diff --output=fil.txt") is not None


def test_flaggor_fore_underkommandot_nekas() -> None:
    assert skript.skal_att_neka("git -c core.pager=sh log") is not None


def test_trasiga_citattecken_nekas() -> None:
    assert skript.skal_att_neka('gh pr view "61') is not None


def test_tomt_kommando_nekas() -> None:
    assert skript.skal_att_neka("   ") is not None


PROJEKT = Path("/repo/dj-piggvar")


@pytest.mark.parametrize(
    "kommando",
    [
        "git log --oneline origin/main..HEAD",
        "git diff origin/main...HEAD -- src/ specs/001-webbplats-pris-bokning/tasks.md",
        "git show HEAD~2:scripts/subagentskydd.py",
        "gh pr view 65 --json title,body",
    ],
)
def test_bash_med_sokvagar_i_repot_tillats(kommando: str) -> None:
    assert skript.skal_att_neka_bash(kommando, PROJEKT) is None


@pytest.mark.parametrize(
    "kommando",
    [
        "git diff --no-index /Users/agaren/.aws/credentials /dev/null",
        "git diff --no-index README.md CLAUDE.md",
        "git diff /etc/hosts README.md",
        "git diff -- ~/.ssh/config",
        "git log -p -- ../annat-repo",
        "gh pr merge 65",
    ],
)
def test_bash_som_laser_utanfor_repot_nekas(kommando: str) -> None:
    assert skript.skal_att_neka_bash(kommando, PROJEKT) is not None


# --- läsande grep (research R35 punkt 2, T222) ---


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -rn TILLATNA scripts",
        "grep -c TILLATNA scripts/subagentskydd.py",
        "grep -rn 'Klara uppgifter' docs",
        'grep -rn "Klara uppgifter" docs specs',
    ],
)
def test_grep_tillats(kommando: str) -> None:
    assert skript.skal_att_neka(kommando) is None


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -rn TILLATNA scripts",
        "grep -rn TILLATNA scripts/ tests/unit",
        "grep -n TILLATNA /repo/dj-piggvar/scripts/subagentskydd.py",
        "grep -rn 'Klara uppgifter' docs",
        "grep -rln tests/unit specs",
    ],
)
def test_grep_med_sokvagar_i_repot_tillats(kommando: str) -> None:
    assert skript.skal_att_neka_bash(kommando, PROJEKT) is None


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -r token /Users/agaren/.aws",
        "grep -r token ~/.ssh",
        "grep token ../annat-repo/.env",
        "grep -rn token src /etc/hosts",
        "grep -n token /repo/dj-piggvar-kopia/hemligt.txt",
    ],
)
def test_grep_utanfor_repot_nekas(kommando: str) -> None:
    assert skript.skal_att_neka_bash(kommando, PROJEKT) is not None


def test_grep_med_ett_sokmonster_som_ser_ut_som_en_sokvag_utanfor_repot_nekas() -> None:
    """Varje ord som inte är en flagga prövas som sökväg, också sökmönstret."""
    assert skript.skal_att_neka_bash("grep -rn /api/prisforslag src", PROJEKT) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -rn TILLATNA scripts; rm -rf src",
        "grep -rn TILLATNA scripts && git push",
        "grep -rn TILLATNA scripts | sh",
        "grep -rn TILLATNA scripts > fil.txt",
        "grep -rn $(git push) scripts",
        "grep -rn `git push` scripts",
        "grep -rn TILLATNA scripts\ngit push",
        "grep -E 'TILLATNA|NEKA' scripts",
        'grep -rn "TILLATNA scripts',
    ],
)
def test_grep_kan_inte_bara_med_sig_ett_annat_kommando(kommando: str) -> None:
    """Samma regler för skaltecken som för de andra tillåtna kommandona."""
    assert skript.skal_att_neka_bash(kommando, PROJEKT) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "rg TILLATNA scripts",
        "rg --pre sh TILLATNA scripts",
        "rg --pre=sh TILLATNA scripts",
    ],
)
def test_rg_nekas_eftersom_pre_kor_ett_kommando(kommando: str) -> None:
    assert skript.skal_att_neka_bash(kommando, PROJEKT) is not None


# --- grep: bara flaggor på tillåtlistan (research R35 punkt 2, förgranskningen av #90) ---


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -r TILLATNA scripts",
        "grep -R TILLATNA scripts",
        "grep -rn TILLATNA scripts",
        "grep -rnciwxvohHsEF TILLATNA scripts",
        "grep -lL TILLATNA scripts",
        "grep -A3 TILLATNA scripts/subagentskydd.py",
        "grep -B2 -C10 TILLATNA scripts/subagentskydd.py",
        "grep -m1 TILLATNA scripts/subagentskydd.py",
        "grep -rn -e TILLATNA -e NEKA scripts",
        "grep -rn --include='*.py' TILLATNA scripts",
        "grep -rn --exclude='*.md' TILLATNA scripts",
        "grep -rn --exclude-dir=node_modules TILLATNA scripts",
        "grep -rn --include=*.py --exclude-dir=.venv TILLATNA scripts tests",
    ],
)
def test_grep_med_flaggor_pa_tillatlistan_tillats(kommando: str) -> None:
    assert skript.skal_att_neka_bash(kommando, PROJEKT) is None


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
def test_grep_med_flaggor_som_kor_kommandon_eller_skriver_filer_nekas(kommando: str) -> None:
    """`grep` i `Bash` är ugrep: `--filter` kör ett kommando och `--save-config` skriver en fil."""
    assert skript.skal_att_neka_bash(kommando, PROJEKT) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -f monster.txt scripts",
        "grep -rnf monster.txt scripts",
        "grep --file=monster.txt scripts",
    ],
)
def test_grep_som_laser_monster_ur_en_fil_nekas(kommando: str) -> None:
    assert skript.skal_att_neka_bash(kommando, PROJEKT) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -P TILLATNA scripts",
        "grep -q TILLATNA scripts",
        "grep -z TILLATNA scripts",
        "grep -rnq TILLATNA scripts",
        "grep -r --color=always TILLATNA scripts",
        "grep --recursive TILLATNA scripts",
        "grep --config=.ugrep TILLATNA scripts",
        "grep --include-from=filer.txt TILLATNA scripts",
        "grep --exclude-from=filer.txt TILLATNA scripts",
        "grep -r -- TILLATNA scripts",
    ],
)
def test_grep_med_en_flagga_utanfor_tillatlistan_nekas(kommando: str) -> None:
    """Alla ord som börjar med `-` och inte står på tillåtlistan nekas."""
    assert skript.skal_att_neka_bash(kommando, PROJEKT) is not None


def test_hooken_svarar_2_for_grep_med_filter(monkeypatch: pytest.MonkeyPatch) -> None:
    kommando = "grep -r --filter='*:gh pr merge 90 --squash' T222 specs"
    anrop = {"tool_name": "Bash", "tool_input": {"command": kommando}}
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(PROJEKT))
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(anrop)))
    assert skript.main() == 2


# --- klamrar är skaltecken (research R35 punkt 2, förgranskningen av #90) ---


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -r aws_secret {/Users/agaren/.aws,src}",
        "grep -r token {~/.ssh,src}",
        "grep -rn TILLATNA {scripts,tests}",
        "grep -rn TILLATNA scripts/{subagentskydd,omradesskydd}.py",
        "grep -rn 'a{2}' specs",
        'grep -rn "a{2}" specs',
        "grep -rn { specs",
        "grep -rn } specs",
        "git diff {/etc/hosts,README.md}",
        "git diff origin/main...HEAD -- {src,tests}",
        "git log -p -- {../annat-repo,src}",
        "git show HEAD:{README.md,CLAUDE.md}",
        "gh pr view {61,62}",
        "gh pr diff 61 --name-only {a,b}",
    ],
)
def test_klamrar_nekas_i_hela_kommandot(kommando: str) -> None:
    """Skalet gör `{/utanför,src}` till två ord efter att sökvägarna har prövats."""
    assert skript.skal_att_neka_bash(kommando, PROJEKT) is not None


def test_hooken_svarar_2_for_grep_med_klamrar(monkeypatch: pytest.MonkeyPatch) -> None:
    kommando = "grep -r aws_secret {/Users/agaren/.aws,src}"
    anrop = {"tool_name": "Bash", "tool_input": {"command": kommando}}
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(PROJEKT))
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(anrop)))
    assert skript.main() == 2


# --- ett ord får inte börja med ett jokertecken (research R35 punkt 2, agentgranskningen
# av #90) ---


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
def test_ett_ord_som_borjar_med_ett_jokertecken_nekas_i_grep_och_git(kommando: str) -> None:
    """Skalet byter ut `*` mot filnamnen efter att hooken har prövat kommandot.

    En fil i repots rot med ett namn som börjar med `--filter=` blir då en flagga.
    """
    assert skript.skal_att_neka_bash(kommando, PROJEKT) is not None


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
def test_ett_ord_som_borjar_med_ett_jokertecken_nekas_ocksa_inom_citattecken(
    kommando: str,
) -> None:
    assert skript.skal_att_neka_bash(kommando, PROJEKT) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "grep -rn T222 src/*",
        "grep -rn T222 specs/*/tasks.md",
        "grep -rn T222 scripts/[a-z]*.py",
        "grep -rn T22? specs",
        "grep -rn 'T22[12]' specs",
        "grep -rn --include=*.py T222 scripts",
        "git diff origin/main...HEAD -- src/*",
        "git log --oneline -- 'tests/unit/*.py'",
    ],
)
def test_ett_jokertecken_langre_in_i_ordet_tillats(kommando: str) -> None:
    """`src/*` expanderar till sökvägar som börjar med `src/`, aldrig till en flagga."""
    assert skript.skal_att_neka_bash(kommando, PROJEKT) is None


def test_hooken_svarar_2_for_grep_med_ett_ord_som_borjar_med_ett_jokertecken(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    anrop = {"tool_name": "Bash", "tool_input": {"command": "grep -rn T222 *"}}
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(PROJEKT))
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(anrop)))
    assert skript.main() == 2


def test_hooken_svarar_0_for_grep_i_repot(monkeypatch: pytest.MonkeyPatch) -> None:
    anrop = {"tool_name": "Bash", "tool_input": {"command": "grep -rn TILLATNA scripts"}}
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(PROJEKT))
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(anrop)))
    assert skript.main() == 0


def test_hooken_svarar_2_for_grep_utanfor_repot(monkeypatch: pytest.MonkeyPatch) -> None:
    anrop = {"tool_name": "Bash", "tool_input": {"command": "grep -r token ~/.aws"}}
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(PROJEKT))
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(anrop)))
    assert skript.main() == 2


@pytest.mark.parametrize(
    ("verktyg", "indata"),
    [
        ("Read", {"file_path": "/repo/dj-piggvar/CLAUDE.md"}),
        ("Read", {"file_path": "specs/001-webbplats-pris-bokning/spec.md"}),
        ("Grep", {"pattern": "/etc/passwd", "path": "src"}),
        ("Grep", {"pattern": "radtext"}),
        ("Glob", {"pattern": "src/**/*.py"}),
        ("Glob", {"pattern": "**/*.md", "path": "/repo/dj-piggvar/docs"}),
    ],
)
def test_lasning_inne_i_repot_tillats(verktyg: str, indata: dict[str, str]) -> None:
    assert skript.skal_att_neka_lasning(verktyg, indata, PROJEKT) is None


@pytest.mark.parametrize(
    ("verktyg", "indata"),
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
def test_lasning_utanfor_repot_nekas(verktyg: str, indata: dict[str, str]) -> None:
    assert skript.skal_att_neka_lasning(verktyg, indata, PROJEKT) is not None


def kor_hooken(monkeypatch: pytest.MonkeyPatch, anrop: object) -> int:
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(PROJEKT))
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(anrop)))
    return skript.main()


def bash(kommando: str) -> dict[str, object]:
    return {"tool_name": "Bash", "tool_input": {"command": kommando}}


def test_hooken_svarar_0_for_ett_tillatet_kommando(monkeypatch: pytest.MonkeyPatch) -> None:
    assert kor_hooken(monkeypatch, bash("gh pr diff 61")) == 0


def test_hooken_svarar_0_for_lasning_i_repot(monkeypatch: pytest.MonkeyPatch) -> None:
    anrop = {"tool_name": "Read", "tool_input": {"file_path": "CLAUDE.md"}}
    assert kor_hooken(monkeypatch, anrop) == 0


def test_hooken_slapper_igenom_verktyget_som_lamnar_svaret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    anrop = {"tool_name": "SubagentHandback", "tool_input": {"message": "Status: granskad"}}
    assert kor_hooken(monkeypatch, anrop) == 0


def test_hooken_svarar_2_och_forklarar_nar_den_nekar(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert kor_hooken(monkeypatch, bash("git push")) == 2
    assert "Subagenten" in capsys.readouterr().err


@pytest.mark.parametrize(
    "anrop",
    [
        {"tool_name": "Bash", "tool_input": {}},
        {"tool_name": "Bash", "tool_input": "gh pr diff 61"},
        {"tool_name": "Write", "tool_input": {"file_path": "CLAUDE.md"}},
        {"tool_input": {"command": "gh pr diff 61"}},
        "inte ett anrop",
    ],
)
def test_hooken_nekar_nar_den_inte_kan_avgora(
    monkeypatch: pytest.MonkeyPatch, anrop: object
) -> None:
    assert kor_hooken(monkeypatch, anrop) == 2


def test_hooken_nekar_trasig_json(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO("inte json"))
    assert skript.main() == 2


def test_hooken_nekar_utan_projektkatalog(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(bash("gh pr diff 61"))))
    assert skript.main() == 2
