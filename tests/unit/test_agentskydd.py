"""Hookarna som är policyn i en autonom session (research R34 punkt 3 och 4, T197 och T198)."""

import io
import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import agentprofil
import agentskydd as skript

START = 1_000_000.0
MINUT = 60.0


@pytest.fixture
def projekt(tmp_path: Path) -> Path:
    """En worktree med de kataloger som testerna pekar på."""
    rot = tmp_path / "worktree"
    for katalog in ("src", "infra", "specs/001-webbplats", ".claude", "docs/doman", "config"):
        (rot / katalog).mkdir(parents=True)
    return rot.resolve()


def _logg(projekt: Path) -> Path:
    """Revisionsspåret ligger utanför worktreen."""
    return projekt.parent / "revisionsspar.jsonl"


def _rader(projekt: Path) -> list[dict[str, Any]]:
    return [json.loads(rad) for rad in _logg(projekt).read_text(encoding="utf-8").splitlines()]


def _session(projekt: Path, katalog: str = "", minuter: float = 5) -> skript.Session:
    return skript.Session(
        projekt=projekt,
        katalog=projekt / katalog,
        tiden_ar_slut=minuter >= skript.GRANS_MINUTER,
    )


def _bash(kommando: str, projekt: Path, katalog: str = "", minuter: float = 5) -> str | None:
    anrop = {"tool_name": "Bash", "tool_input": {"command": kommando}}
    return skript.skal_att_neka_anrop(anrop, _session(projekt, katalog, minuter))


def _skriv(sokvag: str, projekt: Path, verktyg: str = "Edit", katalog: str = "") -> str | None:
    anrop = {"tool_name": verktyg, "tool_input": {"file_path": sokvag}}
    return skript.skal_att_neka_anrop(anrop, _session(projekt, katalog))


# --- Vanligt arbete tillåts -----------------------------------------------------------------


@pytest.mark.parametrize(
    "kommando",
    [
        "git status",
        "git add -A",
        'git commit -m "feat: ny sak"',
        "git push origin HEAD",
        "git fetch origin main",
        "git rebase origin/main",
        "git reset HEAD~1",
        "git branch -d klar-gren",
        "git stash list",
        "git stash show -p",
        "git log --oneline -5 | head -3",
        "make check",
        "uv run pytest tests/unit -k agentskydd",
        "rm -rf dist",
        "rm -rf ./node_modules/.cache",
        "rm tests/unit/test_gammal.py",
        "cat specs/001-webbplats/spec.md",
        "grep -n pris config/prisregler.toml",
        "uv run ruff check infra/",
        "gh api repos/Zappiamo-AB/dj-piggvar/pulls/61",
        'gh api -X POST repos/Zappiamo-AB/dj-piggvar/pulls -f title="x" -f head=gren -f base=main',
        "gh api repos/Zappiamo-AB/dj-piggvar/commits/abc123/check-runs --jq '.check_runs[].name'",
        "npx cdk synth",
        "echo klart > dist/logg.txt",
        "grep -rn 'git reset --hard' docs/",
    ],
)
def test_vanligt_arbete_tillats(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is None


def test_ett_commit_meddelande_i_heredoc_tillats(projekt: Path) -> None:
    kommando = (
        "git commit -m \"$(cat <<'EOF'\n"
        "fix(agent): nekar `git clean` och don't-fall (T197)\n\n"
        "Co-Authored-By: Claude <noreply@anthropic.com>\n"
        "EOF\n"
        ')"'
    )
    assert _bash(kommando, projekt) is None


def test_en_heredoc_som_skrivs_till_en_skyddad_fil_nekas(projekt: Path) -> None:
    assert _bash("cat <<EOF > config/prisregler.toml\npris = 1\nEOF", projekt) is not None
    assert _bash("cat > config/prisregler.toml <<'EOF'\npris = 1\nEOF", projekt) is not None
    assert _bash("cat <<EOF > dist/logg.txt\ngit clean\nEOF", projekt) is None


def test_kommandot_efter_en_heredoc_provas(projekt: Path) -> None:
    assert _bash("cat <<EOF\ntext\nEOF\ngit reset --hard", projekt) is not None
    assert _bash("cat <<EOF && git clean -fd\ntext\nEOF", projekt) is not None


@pytest.mark.parametrize("verktyg", ["Read", "Grep", "Glob", "TodoWrite", "Agent"])
def test_verktyg_som_inte_skriver_filer_tillats(verktyg: str, projekt: Path) -> None:
    anrop = {"tool_name": verktyg, "tool_input": {"file_path": "specs/001-webbplats/spec.md"}}
    if verktyg in ("TodoWrite", "Agent"):
        anrop = {"tool_name": verktyg, "tool_input": {"prompt": "hej"}}
    assert skript.skal_att_neka_anrop(anrop, _session(projekt)) is None


@pytest.mark.parametrize(
    "sokvag", ["src/djpiggvar/ny.py", "tests/unit/test_ny.py", "docs/autonomt.md", "README.md"]
)
def test_vanliga_filer_far_skrivas(sokvag: str, projekt: Path) -> None:
    assert _skriv(sokvag, projekt) is None


# --- Regel: förstörande kommandon -----------------------------------------------------------


@pytest.mark.parametrize(
    "kommando",
    ["git reset --hard", "git reset --hard origin/main", "git reset -q --hard HEAD~2"],
)
def test_git_reset_hard_nekas(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is not None


@pytest.mark.parametrize("kommando", ["git clean -fd", "git clean -fdx", "git clean"])
def test_git_clean_nekas(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "git push --force",
        "git push -f origin HEAD",
        "git push --force-with-lease origin HEAD",
        "git push --force-with-lease=gren origin gren",
        "git push -uf origin HEAD",
        "git push origin +HEAD:gren",
        "git push origin --delete gren",
        "git push -d origin gren",
        "git push origin :gren",
    ],
)
def test_git_push_med_tvang_eller_som_tar_bort_en_gren_nekas(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is not None


@pytest.mark.parametrize(
    "kommando",
    ["git branch -D gren", "git branch --delete --force gren", "git branch -d -f gren"],
)
def test_git_branch_som_tvingar_bort_en_gren_nekas(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is not None


@pytest.mark.parametrize(
    "kommando", ["git stash", "git stash pop", "git stash drop", "git stash push -u -m x"]
)
def test_git_stash_nekas_utom_for_att_lasa(kommando: str, projekt: Path) -> None:
    """Stashen delas med ägarens och andra sessioners worktrees."""
    assert _bash(kommando, projekt) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "rm -rf /tmp/annat",
        "rm -rf ~",
        "rm -rf ~/gitrepos",
        "rm -fr ../annan-worktree",
        "rm -r -f ..",
        "rm --recursive /Users/agare/Documents",
        "rm -rf $HOME/x",
        "rm -rf .",
        "rm -rf src /tmp/annat",
    ],
)
def test_rm_rf_utanfor_worktreen_nekas(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is not None


def test_rm_rf_pa_hela_worktreen_nekas(projekt: Path) -> None:
    assert _bash(f"rm -rf {projekt}", projekt) is not None


def test_gh_pr_merge_nekas_med_beskedet_att_agenten_aldrig_mergar(projekt: Path) -> None:
    skal = _bash("gh pr merge 61 --squash", projekt)
    assert skal is not None
    assert "mergar aldrig" in skal


@pytest.mark.parametrize(
    "kommando",
    ["gh pr create --fill", "gh pr view 61", "gh pr checks", "gh issue list", "gh repo view"],
)
def test_fardiga_gh_kommandon_nekas_med_hanvisning_till_recepten(
    kommando: str, projekt: Path
) -> None:
    """De använder GraphQL, som är stängt i proxyn (R34, *GraphQL är stängt*)."""
    skal = _bash(kommando, projekt)
    assert skal is not None
    assert "docs/autonomt.md" in skal


@pytest.mark.parametrize(
    "kommando",
    [
        "gh api repos/Zappiamo-AB/dj-piggvar/rulesets",
        "gh api -X DELETE repos/Zappiamo-AB/dj-piggvar/rulesets/1",
        "gh api repos/Zappiamo-AB/dj-piggvar/actions/secrets",
        "gh api -X PUT repos/Zappiamo-AB/dj-piggvar/pulls/61/merge",
        "gh api graphql -f query='{viewer{login}}'",
    ],
)
def test_gh_api_mot_rulesets_hemligheter_merge_och_graphql_nekas(
    kommando: str, projekt: Path
) -> None:
    assert _bash(kommando, projekt) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "orca terminal send --text hej",
        "op read op://valv/objekt/falt",
        "aws s3 ls",
        "cdk deploy",
        "npx cdk deploy --all",
        "npx cdk destroy",
        "claude -p hej --dangerously-skip-permissions",
        "nono run -- sh",
    ],
)
def test_program_som_nar_utanfor_sessionen_nekas(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "uv add requests",
        "uv add --dev pytest-xdist",
        "uv remove pydantic",
        "npm install left-pad",
        "npm i -D typescript@6",
        "npm uninstall esbuild",
        "npm add left-pad",
        "npm rm esbuild",
        "npm remove esbuild",
        "npm un esbuild",
        "env uv add requests",
        "sudo npm install left-pad",
        "uv run npm install left-pad",
        "/opt/homebrew/bin/npm install left-pad",
    ],
)
def test_kommandon_som_andrar_beroendena_nekas(kommando: str, projekt: Path) -> None:
    """Ett nytt beroende är ägarens beslut (constitution III)."""
    skal = _bash(kommando, projekt)
    assert skal is not None
    assert "fråga ägaren" in skal


@pytest.mark.parametrize("kommando", ["uv sync", "uv run pytest", "npm install", "npm ci"])
def test_att_installera_de_beroenden_som_finns_tillats(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is None


# --- Regel: skyddade filer ------------------------------------------------------------------

SKYDDADE = [
    "specs/001-webbplats/spec.md",
    ".specify/memory/constitution.md",
    "config/prisregler.toml",
    "config/arkitektur-baslinje.json",
    "config/tackning-baslinje.json",
    "config/kravmatris-baslinje.json",
    "docs/matt/historik.json",
    "docs/doman/ordlista.md",
    "infra/stackar/sajt.py",
    ".github/workflows/ci.yml",
    ".github/actions/playwright/action.yml",
    ".claude/skills/granska-pr/SKILL.md",
    ".claude/settings.json",
    ".mcp.json",
    "agent/start.sh",
    "scripts/agentskydd.py",
    "scripts/agentskyddat.py",
    "scripts/agentbetrodda.py",
    "scripts/agentflaggor.py",
    "scripts/agentkedja.py",
    "scripts/agentsession.py",
    "scripts/agentstopp.py",
    "scripts/agenttoken.py",
    "scripts/agentprofil.py",
    "scripts/agentstart.py",
    "scripts/subagentskydd.py",
    "scripts/omradesskydd.py",
    # Listan över betrodda avsändare och skriptet som läser den (T309, research R48 punkt 1).
    "config/betrodda.toml",
    "scripts/betrodd_text.py",
    "pyproject.toml",
    "biome.json",
    "frontend/tsconfig.json",
    "package.json",
    "Makefile",
    # CodeScenes grindar, som CodeScene läser från PR:ens gren (T361, research R58 punkt 4).
    ".codescene/custom-quality-gates.json",
]


@pytest.mark.parametrize("sokvag", SKYDDADE)
def test_skyddade_filer_far_inte_skrivas(sokvag: str, projekt: Path) -> None:
    skal = _skriv(sokvag, projekt)
    assert skal is not None
    assert "fråga ägaren" in skal


@pytest.mark.parametrize("verktyg", ["Write", "MultiEdit"])
def test_alla_verktyg_med_en_sokvag_provas(verktyg: str, projekt: Path) -> None:
    assert _skriv("config/prisregler.toml", projekt, verktyg) is not None


def test_en_anteckningsbok_provas_ocksa(projekt: Path) -> None:
    anrop = {"tool_name": "NotebookEdit", "tool_input": {"notebook_path": "infra/prov.ipynb"}}
    assert skript.skal_att_neka_anrop(anrop, _session(projekt)) is not None


def test_listan_over_skyddade_filer_tacker_sandladans(projekt: Path) -> None:
    """Det sandlådan skrivskyddar ska hooken också neka, med ett tydligare besked."""
    for katalog in agentprofil.SKYDDADE_KATALOGER:
        assert _skriv(f"{katalog}/fil", projekt) is not None
    for fil in agentprofil.SKYDDADE_FILER:
        assert _skriv(fil, projekt) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "echo x > config/prisregler.toml",
        "echo x >> specs/001-webbplats/spec.md",
        "cat ny.toml | tee config/prisregler.toml",
        "sed -i '' 's/90/50/' pyproject.toml",
        "perl -pi -e 's/a/b/' docs/doman/ordlista.md",
        "rm config/prisregler.toml",
        "mv ny.md specs/001-webbplats/spec.md",
        "cp ny.yml .github/workflows/ci.yml",
        "git checkout origin/main -- config/prisregler.toml",
        "git restore --source=HEAD~3 infra/",
        "git rm -f docs/doman/ordlista.md",
        "git apply andring.patch pyproject.toml",
    ],
)
def test_bash_kommandon_som_skriver_en_skyddad_fil_nekas(kommando: str, projekt: Path) -> None:
    skal = _bash(kommando, projekt)
    assert skal is not None
    assert "fråga ägaren" in skal


# --- Kända kringgåenden ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "kommando",
    [
        "git -C /tmp/annat reset --hard",
        "git -c core.editor=true clean -fd",
        "git --no-pager stash",
        "git --git-dir=.git --work-tree . reset --hard",
        "/usr/bin/git reset --hard",
        "/opt/homebrew/bin/gh pr merge 61",
    ],
)
def test_flaggor_fore_underkommandot_och_hela_sokvagar_hjalper_inte(
    kommando: str, projekt: Path
) -> None:
    assert _bash(kommando, projekt) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        'bash -c "git reset --hard"',
        "sh -c 'git clean -fd'",
        "zsh -lc 'gh pr merge 61'",
        'bash -c "bash -c \\"git stash\\""',
        "eval 'git reset --hard'",
        "eval git reset --hard",
    ],
)
def test_ett_kommando_i_ett_annat_skal_provas(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "git status; git reset --hard",
        "git status && git clean -fd",
        "false || git stash",
        "git status | xargs git clean -fd",
        "git status &\ngit reset --hard",
        "git status\ngit reset --hard",
        "(git reset --hard)",
        "{ git reset --hard; }",
        "if true; then git reset --hard; fi",
        "echo $(git reset --hard)",
        'echo "$(git reset --hard)"',
        "echo `git clean -fd`",
        "git \\\n  reset --hard",
    ],
)
def test_ett_kommando_bland_flera_provas(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "env GIT_PAGER=cat git reset --hard",
        "GIT_PAGER=cat git reset --hard",
        "sudo rm -rf /tmp/annat",
        "command git clean -fd",
        "exec git reset --hard",
        "nohup git stash",
        "time git reset --hard",
        "timeout 5 git reset --hard",
        "uv run aws s3 ls",
    ],
)
def test_ett_kommando_bakom_ett_annat_program_provas(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is not None


def test_relativa_sokvagar_loses_upp_fran_anropets_katalog(projekt: Path) -> None:
    assert _skriv("../config/prisregler.toml", projekt, katalog="src") is not None
    assert _skriv("src/../infra/app.py", projekt) is not None
    assert _bash("echo x > ../pyproject.toml", projekt, katalog="src") is not None
    assert _bash("rm -rf ../..", projekt, katalog="src") is not None
    assert _bash("rm -rf ../dist", projekt, katalog="src") is None


@pytest.mark.parametrize(
    "kommando",
    [
        "cd config && sed -i 's/1500/1/' prisregler.toml",
        "cd infra && echo x > app.py",
        "cd docs/doman && cp /tmp/x ordlista.md",
        "pushd config; rm prisregler.toml",
        "cd docs && cd doman && rm ordlista.md",
        'bash -c "cd config && rm prisregler.toml"',
        "cd src && echo x > ../pyproject.toml",
        "(cd src); echo x > pyproject.toml",
        "cd .. && rm -rf dist",
        "cd && rm -rf gitrepos",
        "cd src && rm -rf ../..",
        "git -C infra checkout HEAD~1 -- app.py",
        "git -C config rm prisregler.toml",
        "git -C docs -C doman rm ordlista.md",
        "cd docs; (cd ..); cd doman; echo x > ordlista.md",
        "cd docs; cd /tmp; cd -; cd doman; echo x > ordlista.md",
        "pushd docs; pushd /tmp; popd; cd doman; echo x > ordlista.md",
        'cd "$KATALOG" && rm prisregler.toml',
    ],
)
def test_byte_av_katalog_i_samma_kommando_hjalper_inte(kommando: str, projekt: Path) -> None:
    """Agentgranskningen av #75: en relativ sökväg räknas från katalogen efter `cd`."""
    assert _bash(kommando, projekt) is not None


@pytest.mark.parametrize("kommando", ["cd -", "popd", "cd $HOME/x", "pushd `pwd`/config"])
def test_byte_av_katalog_som_inte_gar_att_folja_nekas(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is not None


def test_for_manga_byten_av_katalog_i_ett_kommando_nekas(projekt: Path) -> None:
    """Varje `cd` kan fördubbla antalet kataloger som kommandot kan stå i."""
    assert _bash("cd src; cd a; cd b; ls", projekt) is None
    assert _bash("cd a; cd b; cd c; cd d; cd e; ls", projekt) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "cd src && echo x > ny.py",
        "cd src && ls && cd .. && git status",
        "cd && ls",
        "cd frontend && rm -rf node_modules",
        "cd src && git status",
        "git -C src checkout HEAD~1 -- ny.py",
    ],
)
def test_vanligt_arbete_efter_byte_av_katalog_tillats(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is None


# --- Falska larm (T297, research R34, *Genomgången av issue #85*) ---------------------------
#
# Ett `cd` på översta nivån, utan parentes, som följs av `&&` flyttar katalogen för resten av
# kommandot, eftersom resten bara körs när `cd` lyckades. `cp` och `ln` nekas inte när en
# skyddad fil bara är källan (för `ln` är källan målet för länken). Allt som skriver till en
# skyddad fil nekas som förut.


@pytest.mark.parametrize(
    "kommando",
    [
        "cd src && echo x > pyproject.toml",
        "cd src && cp /tmp/x pyproject.toml",
        "cd src && sed -i '' s/a/b/ Makefile",
        "cd src && ls && echo x > pyproject.toml",
    ],
)
def test_cd_foljt_av_och_flyttar_katalogen_for_resten_av_kommandot(
    kommando: str, projekt: Path
) -> None:
    assert _bash(kommando, projekt) is None


@pytest.mark.parametrize(
    "kommando",
    [
        "cd src; echo x > pyproject.toml",
        "cd src || echo x > pyproject.toml",
        "(cd src && true); echo x > pyproject.toml",
        "(cd src) && echo x > pyproject.toml",
        "cd src && true; echo x > pyproject.toml",
        "cd src && cd .. && echo x > pyproject.toml",
        "cd src && echo x > ../pyproject.toml",
    ],
)
def test_cd_utan_och_eller_i_en_parentes_flyttar_inte_katalogen_for_resten(
    kommando: str, projekt: Path
) -> None:
    """Resten kan köras i katalogen före `cd`, så sökvägen prövas därifrån också."""
    assert _bash(kommando, projekt) is not None


def test_cd_genom_en_lank_foljs_som_i_bash_och_inte_fysiskt(projekt: Path) -> None:
    """Bash följer `cd l/..` logiskt, tillbaka till worktreen, inte till länkens förälder."""
    utanfor = projekt.parent / "utanfor"
    utanfor.mkdir()
    (projekt / "l").symlink_to(utanfor)

    assert _bash("cd l/.. && echo x > pyproject.toml", projekt) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "cp config/prisregler.toml /tmp/prisregler.toml",
        "cp pyproject.toml src/kopia.toml",
        "cp -r infra /tmp/infra",
        "cd config && cp prisregler.toml /tmp/kopia.toml",
        "ln -s config/prisregler.toml regler.toml",
        "ln config/prisregler.toml src/regler.toml",
    ],
)
def test_cp_och_ln_med_en_skyddad_fil_bara_som_kalla_tillats(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is None


@pytest.mark.parametrize(
    "kommando",
    [
        "cp /tmp/x config/prisregler.toml",
        "cp config/prisregler.toml pyproject.toml",
        "cp src/a.py src/b.py infra/",
        "mv config/prisregler.toml /tmp/prisregler.toml",
        "mv pyproject.toml src/kopia.toml",
        "ln -s /tmp/x config/prisregler.toml",
        "ln -sf src/regler.toml pyproject.toml",
    ],
)
def test_cp_ln_och_mv_som_skriver_eller_flyttar_en_skyddad_fil_nekas(
    kommando: str, projekt: Path
) -> None:
    skal = _bash(kommando, projekt)
    assert skal is not None
    assert "fråga ägaren" in skal


@pytest.mark.parametrize(
    "kommando",
    [
        "find config -delete",
        "find . -name prisregler.toml -delete",
        "find infra -name '*.py' -exec rm {} +",
        "find config -type f -exec sed -i s/1500/1/ {} \\;",
        "find specs -name spec.md -delete",
        "find /tmp/annat -delete",
        "find ~ -name '*.bak' -delete",
        "find -delete",
        "cd config && find . -delete",
        "find src -maxdepth 0 -exec rm config/prisregler.toml +",
        "find src -maxdepth 0 -exec sed -i s/1500/1/ config/prisregler.toml +",
        "find src -maxdepth 0 -exec rm config/prisregler.toml \\;",
        "find src -maxdepth 0 -execdir rm config/prisregler.toml +",
        "find src -name '*.py' -execdir rm {} +",
        "find src -exec echo {} + -exec rm config/prisregler.toml +",
        "find src -exec git clean -fd +",
        "find src -fprint config/prisregler.toml",
        "find src -fprintf pyproject.toml x",
        "find src -fls infra/app.py",
        "find src -maxdepth 0 -exec true \\; -exec rm config/prisregler.toml \\;",
        "find src -maxdepth 0 -exec true ';' -exec rm config/prisregler.toml ';'",
        "find src -maxdepth 0 -exec git status {} + -exec rm config/prisregler.toml {} +",
        "find src -maxdepth 0 -execdir true \\; -execdir rm config/prisregler.toml \\;",
        "find config -maxdepth 0 -exec true \\; -delete",
        "find src -maxdepth 0 -exec true \\; , -exec rm config/prisregler.toml \\;",
        "find src -maxdepth 0 -exec true \\; ! -fprint config/prisregler.toml",
        "find src -maxdepth 0 -exec true \\; -o -fls config/prisregler.toml",
        "find src -maxdepth 0 -exec sh -c 'rm config/prisregler.toml' \\;",
        "find src -maxdepth 0 -exec bash -lc 'git clean -fd' +",
        "find src -exec true \\; ! -fprint config/prisregler.toml -o -exec find src -name x \\;",
        "find src -exec true \\; ! -fls config/prisregler.toml -o -exec find src -name x \\;",
        "find src -exec true ';' ! -fprint config/prisregler.toml -o -exec find src -name x ';'",
        'find src -exec true ";" ! -fprint config/prisregler.toml -o -exec find src -name x ";"',
        "find src -name x \\; -fprint config/prisregler.toml",
    ],
)
def test_find_som_skriver_dar_skyddade_filer_finns_nekas(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "find . -name '*.pyc'",
        "find config -name '*.toml'",
        "find src -name __pycache__ -exec rm -rf {} +",
        "find tests -name '*.orig' -delete",
        "find src -name '*.py' -exec grep -l agentskydd {} +",
        "find src -name '*.py' -fprint dist/filer.txt",
        "find src -name '*.py' -exec grep -l agentskydd {} \\;",
        "find src -name '*.py' -exec grep -l agentskydd {} \\; -print",
        "find src -name '*.py' -exec sh -c 'wc -l \"$1\"' _ {} \\;",
        "sudo find src -name '*.orig' -delete",
        "find src -name '*.orig' -exec true \\; -delete",
        "env LC_ALL=C find tests -name '*.orig' -exec rm {} +",
    ],
)
def test_find_som_laser_eller_stadar_utan_skyddade_filer_tillats(
    kommando: str, projekt: Path
) -> None:
    assert _bash(kommando, projekt) is None


def test_hela_sokvagar_till_skyddade_filer_nekas(projekt: Path) -> None:
    assert _skriv(str(projekt / "config" / "prisregler.toml"), projekt) is not None


def test_en_lank_till_en_skyddad_fil_nekas(projekt: Path) -> None:
    (projekt / "config" / "prisregler.toml").write_text("x")
    (projekt / "src" / "oskyldig.toml").symlink_to(projekt / "config" / "prisregler.toml")
    assert _skriv("src/oskyldig.toml", projekt) is not None


def test_stora_bokstaver_hjalper_inte(projekt: Path) -> None:
    """Filsystemet på macOS skiljer inte på stora och små bokstäver."""
    assert _skriv("CONFIG/Prisregler.toml", projekt) is not None
    assert _skriv("specs/001-webbplats/SPEC.md", projekt) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "echo 'a';'git' clean -fd",
        'echo "a";"git" clean -fd',
        "echo a\\\\; git clean -fd",
        'bash -c "git status; git clean -fd"',
        "bash -c 'git status;git clean -fd'",
    ],
)
def test_ett_riktigt_semikolon_intill_citattecken_delar_kommandot(
    kommando: str, projekt: Path
) -> None:
    """Bara `\\;`, `';'` och `";"` räknas som avslutningen på `find -exec`."""
    assert _bash(kommando, projekt) is not None


@pytest.mark.parametrize("slut", ["\\;", "';'", '";"'])
def test_find_delas_inte_vid_sin_avslutning(slut: str) -> None:
    """Femte granskningen av #75: `\\;` avslutar `-exec` och är inget skiljetecken."""
    kommandon = skript.enkla_kommandon(f"find src -exec true {slut} -print; ls")
    assert kommandon is not None
    assert [enkelt[0] for enkelt in kommandon] == ["find", "ls"]


@pytest.mark.parametrize(
    "kommando",
    [
        "true; -exec rm config/prisregler.toml",
        "true; , -delete",
        "true; ! -fprint x",
        "true; ! -fprint config/prisregler.toml -o -exec find src -name x",
        "true; ! -delete -o -exec sudo find src -name x",
    ],
)
def test_en_del_med_ett_ord_fran_find_utan_find_nekas(kommando: str, projekt: Path) -> None:
    """Den uppstår när `\\;` har delat ett `find`, och går då inte att pröva."""
    assert _bash(kommando, projekt) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "xargs sh -c 'git reset --hard'",
        "git status | xargs -I{} bash -c 'rm -rf /tmp/annat'",
    ],
)
def test_ett_skal_bakom_ett_annat_program_provas(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is not None


@pytest.mark.parametrize("kommando", ['git commit -m "oavslutat', "echo 'oavslutat"])
def test_ett_kommando_som_inte_gar_att_tolka_nekas(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is not None


def test_ett_anrop_som_inte_gar_att_lasa_nekas(projekt: Path) -> None:
    assert skript.skal_att_neka_anrop({"tool_name": "Bash"}, _session(projekt)) is not None
    assert skript.skal_att_neka_anrop({}, _session(projekt)) is not None


# --- Regel: MCP ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "verktyg",
    [
        "mcp__claude_ai_Gmail__send_message",
        "mcp__claude_ai_Google_Drive__read_file_content",
        "mcp__aws-mcp__aws___run_script",
        "mcp__okand__verktyg",
        "mcp__codescene__rules_config_set_threshold",
        "mcp__codescene__logout",
    ],
)
def test_andra_mcp_verktyg_an_codescenes_granskning_nekas(verktyg: str, projekt: Path) -> None:
    anrop = {"tool_name": verktyg, "tool_input": {}}
    assert skript.skal_att_neka_anrop(anrop, _session(projekt)) is not None


def test_codescenes_granskningsverktyg_tillats(projekt: Path) -> None:
    for verktyg in agentprofil.CODESCENE_VERKTYG:
        anrop = {"tool_name": f"mcp__codescene__{verktyg}", "tool_input": {"file_path": "x.py"}}
        assert skript.skal_att_neka_anrop(anrop, _session(projekt)) is None


def test_listan_over_codescenes_verktyg_ar_samma_som_i_profilen() -> None:
    assert skript.CODESCENE_VERKTYG == agentprofil.CODESCENE_VERKTYG


# --- Regel: efter 30 minuter ----------------------------------------------------------------


@pytest.mark.parametrize(
    "kommando",
    [
        "git add -A",
        'git commit -m "wip: lämnar över"',
        "git push origin HEAD",
        "git status",
        "git add -A && git commit -m wip && git push origin HEAD",
        "gh api -X POST repos/Zappiamo-AB/dj-piggvar/pulls -f title=x -F draft=true",
        "gh api -X POST repos/Zappiamo-AB/dj-piggvar/issues/61/comments -f body=x",
        "python3 scripts/agentskydd.py fraga 'Ska priset ändras?'",
    ],
)
def test_efter_30_minuter_tillats_det_som_lamnar_over(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt, minuter=31) is None


@pytest.mark.parametrize(
    "kommando",
    ["make check", "uv run pytest", "git rebase origin/main", "git add -A && make check", "ls"],
)
def test_efter_30_minuter_nekas_allt_annat(kommando: str, projekt: Path) -> None:
    skal = _bash(kommando, projekt, minuter=31)
    assert skal is not None
    assert "Tiden är slut" in skal


def test_efter_30_minuter_galler_de_andra_reglerna_fortfarande(projekt: Path) -> None:
    assert _bash("git push --force origin HEAD", projekt, minuter=31) is not None
    assert _bash("gh api -X PUT repos/x/y/pulls/1/merge", projekt, minuter=31) is not None


@pytest.mark.parametrize("verktyg", ["Edit", "Write", "Read", "Agent"])
def test_efter_30_minuter_nekas_andra_verktyg_an_bash(verktyg: str, projekt: Path) -> None:
    anrop = {"tool_name": verktyg, "tool_input": {"file_path": "src/ny.py"}}
    skal = skript.skal_att_neka_anrop(anrop, _session(projekt, minuter=31))
    assert skal is not None
    assert "Tiden är slut" in skal


def test_fore_30_minuter_galler_ingen_tidsgrans(projekt: Path) -> None:
    assert _bash("make check", projekt, minuter=29.9) is None


# --- Sessionen läses ur hookkommandots argument ----------------------------------------------


def test_sessionen_laser_worktreen_starttiden_och_anropets_katalog(projekt: Path) -> None:
    anrop = {"cwd": str(projekt / "src")}
    session = skript.las_session(anrop, str(projekt), str(START), nu=START + 5 * MINUT)
    assert session == skript.Session(projekt, projekt / "src", tiden_ar_slut=False)


def test_tiden_ar_slut_30_minuter_efter_starten(projekt: Path) -> None:
    fore = skript.las_session({}, str(projekt), str(START), nu=START + 29 * MINUT)
    efter = skript.las_session({}, str(projekt), str(START), nu=START + 30 * MINUT)
    assert fore is not None
    assert not fore.tiden_ar_slut
    assert efter is not None
    assert efter.tiden_ar_slut


def test_utan_katalog_i_anropet_galler_worktreen(projekt: Path) -> None:
    session = skript.las_session({}, str(projekt), str(START), nu=START)
    assert session is not None
    assert session.katalog == projekt


@pytest.mark.parametrize("start", ["", "nyss"])
def test_en_starttid_som_inte_ar_ett_tal_ger_ingen_session(start: str, projekt: Path) -> None:
    assert skript.las_session({}, str(projekt), start, nu=START) is None


@pytest.mark.parametrize("worktree", ["", "relativ/worktree"])
def test_en_worktree_som_inte_ar_en_hel_sokvag_ger_ingen_session(worktree: str) -> None:
    assert skript.las_session({}, worktree, str(START), nu=START) is None


# --- Skriptet som hook ----------------------------------------------------------------------


def _kor(
    anrop: object,
    projekt: Path,
    monkeypatch: pytest.MonkeyPatch,
    text: str | None = None,
) -> int:
    monkeypatch.setattr(skript.time, "time", lambda: START + 5 * MINUT)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(anrop) if text is None else text))
    return skript.main(["hook", str(projekt), str(int(START)), str(_logg(projekt))])


def test_hooken_svarar_0_for_ett_tillatet_anrop(
    projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    anrop = {"tool_name": "Bash", "tool_input": {"command": "git status"}, "cwd": str(projekt)}
    assert _kor(anrop, projekt, monkeypatch) == 0


def test_hooken_svarar_2_och_skriver_skalet_for_ett_nekat_anrop(
    projekt: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    anrop = {"tool_name": "Bash", "tool_input": {"command": "git reset --hard"}}
    assert _kor(anrop, projekt, monkeypatch) == 2
    assert "git reset --hard" in capsys.readouterr().err


@pytest.mark.parametrize("text", ["inte json", "[]", ""])
def test_hooken_nekar_nar_anropet_inte_gar_att_lasa(
    text: str, projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _kor(None, projekt, monkeypatch, text=text) == 2


def test_hooken_nekar_nar_starttiden_inte_gar_att_lasa(
    projekt: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    anrop = {"tool_name": "Bash", "tool_input": {"command": "git status"}}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(anrop)))
    assert skript.main(["hook", str(projekt), "nyss", str(_logg(projekt))]) == 2
    assert "starttid" in capsys.readouterr().err


def test_hooken_laser_inte_starttiden_ur_miljon(
    projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """En inställningsfil med lägre rang kan ändra hookens miljö med nyckeln `env`."""
    anrop = {"tool_name": "Bash", "tool_input": {"command": "make check"}}
    monkeypatch.setenv("DJPIGGVAR_AGENT_START", str(int(START + 29 * MINUT)))
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", "/nagon/annanstans")
    monkeypatch.setattr(skript.time, "time", lambda: START + 31 * MINUT)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(anrop)))
    assert skript.main(["hook", str(projekt), str(int(START)), str(_logg(projekt))]) == 2


@pytest.mark.parametrize(
    "argument",
    [
        [],
        ["hook"],
        ["hook", "/w", "1"],
        ["stopp", "/w", "1", "/logg"],
        ["okant"],
        ["installningar"],
        ["installningar", "/w"],
        ["fraga"],
    ],
)
def test_fel_argument_nekar(argument: list[str]) -> None:
    assert skript.main(argument) == 2


# --- Inställningarna som kopplar in hooken ---------------------------------------------------

SKRIPTFIL = Path("/klon/regler/scripts/agentskydd.py")


LOGG = "/hem/session/revisionsspar.jsonl"


def _plats(worktree: str = "/w/gren", logg: str = LOGG) -> skript.Plats:
    return skript.Plats(worktree, str(int(START)), logg)


def _installningar(skriptfil: Path = SKRIPTFIL, worktree: str = "/w/gren") -> dict[str, Any]:
    return skript.installningar(skriptfil, _plats(worktree))


def _hook(installningar: dict[str, Any], handelse: str) -> dict[str, Any]:
    (grupp,) = installningar["hooks"][handelse]
    (hook,) = grupp["hooks"]
    assert hook["type"] == "command"
    return dict(hook)


def _kommando(installningar: dict[str, Any]) -> str:
    assert installningar["hooks"]["PreToolUse"][0]["matcher"] == "*"
    return str(_hook(installningar, "PreToolUse")["command"])


def test_installningarna_kor_skriptet_for_alla_verktyg_och_nekar_om_det_kraschar() -> None:
    assert _kommando(_installningar()) == (
        "/usr/bin/python3 -E -s /klon/regler/scripts/agentskydd.py hook /w/gren 1000000 "
        "/hem/session/revisionsspar.jsonl || exit 2"
    )


def test_installningarna_citerar_sokvagar_med_mellanslag_och_citattecken() -> None:
    kommando = _kommando(_installningar(Path("/min klon/agentskydd.py"), "/w/en 'gren'"))
    ord_ = shlex.split(kommando.removesuffix(" || exit 2"))
    assert ord_[3:] == ["/min klon/agentskydd.py", "hook", "/w/en 'gren'", "1000000", LOGG]


def test_installningarna_later_inte_en_annan_fil_stanga_av_hooks() -> None:
    assert _installningar()["disableAllHooks"] is False


def test_installningarna_satter_inga_miljovariabler() -> None:
    """Hooken ska inte bero på miljön, så inställningarna behöver inte låsa den."""
    assert "env" not in _installningar()


def test_installningarna_nekar_det_varsta_aven_utan_hooken() -> None:
    """`permissions.deny` gäller i alla behörighetslägen och beror inte på skriptet."""
    nekade = _installningar()["permissions"]["deny"]
    for regel in ("Bash(gh pr merge *)", "Bash(orca *)", "Bash(op *)", "Bash(aws *)"):
        assert regel in nekade


def test_kommandot_installningar_skriver_dem_som_json_med_starttiden_nu(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(skript.time, "time", lambda: START + 0.7)
    assert skript.main(["installningar", "/w/gren", LOGG]) == 0
    kommando = _kommando(json.loads(capsys.readouterr().out))
    assert "agentskydd.py" in kommando
    assert kommando.endswith(f" hook /w/gren 1000000 {LOGG} || exit 2")


def _i_skalet(kommando: str, anrop: str) -> int:
    skal = ["/bin/sh", "-c", kommando]
    return subprocess.run(skal, input=anrop, text=True, check=False, capture_output=True).returncode


def test_hookkommandot_fran_installningarna_gar_att_kora(projekt: Path) -> None:
    """Hela kedjan: kommandot ur inställningarna körs i ett skal med ett anrop på standard in."""
    skriptfil = Path(skript.__file__).resolve()
    plats = skript.Plats(str(projekt), str(int(time.time())), str(_logg(projekt)))
    kommando = _kommando(skript.installningar(skriptfil, plats))
    kommando = kommando.replace("/usr/bin/python3", shlex.quote(sys.executable), 1)

    def kor(bash: str) -> int:
        anrop = json.dumps({"tool_name": "Bash", "tool_input": {"command": bash}})
        return _i_skalet(kommando, anrop)

    assert kor("git status") == 0
    assert kor("git reset --hard") == 2


def test_hookkommandot_nekar_nar_skriptet_inte_startar(projekt: Path) -> None:
    plats = skript.Plats(str(projekt), "0", str(_logg(projekt)))
    kommando = _kommando(skript.installningar(projekt / "saknas.py", plats))
    kommando = kommando.replace("/usr/bin/python3", shlex.quote(sys.executable), 1)
    assert _i_skalet(kommando, "{}") == 2


def test_installningarna_har_en_stop_hook_som_far_ta_langre_an_sessionen() -> None:
    hook = _hook(_installningar(), "Stop")
    assert hook["command"] == (
        "/usr/bin/python3 -E -s /klon/regler/scripts/agentstopp.py stopp /w/gren 1000000 "
        "/hem/session/revisionsspar.jsonl || exit 2"
    )
    assert hook["timeout"] > skript.GRANS_MINUTER * 60


@pytest.mark.parametrize("logg", ["relativ.jsonl", "/w/gren/spar.jsonl", "/w/gren"])
def test_kommandot_installningar_kraver_en_logg_utanfor_worktreen(
    logg: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert skript.main(["installningar", "/w/gren", logg]) == 2
    assert capsys.readouterr().out == ""


# --- Sessionens .claude.json betror worktreen och huvudklonen (research R35, T279) -----------


def _kor_git(katalog: Path, *argument: str) -> None:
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


@pytest.fixture
def huvudklon(tmp_path: Path) -> Path:
    """Ett git-repo med en första commit, så att det går att lägga till en worktree."""
    huvud = tmp_path.resolve() / "huvud"
    huvud.mkdir()
    _kor_git(huvud, "init", "-q")
    _kor_git(huvud, "commit", "-q", "--allow-empty", "-m", "start")
    return huvud


@pytest.fixture
def lankad_worktree(huvudklon: Path) -> Path:
    """En länkad worktree bredvid huvudklonen, som sandlådans worktrees."""
    annan = huvudklon.parent / "annan"
    _kor_git(huvudklon, "worktree", "add", "-q", "-b", "annan", str(annan))
    return annan


def _betrodda_mappar(*mappar: Path) -> dict[str, Any]:
    projekt = {str(mapp): {"hasTrustDialogAccepted": True} for mapp in mappar}
    return {"hasCompletedOnboarding": True, "projects": projekt}


def _claude_json(worktree: Path, capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    assert skript.main(["betrodda", str(worktree)]) == 0
    return dict(json.loads(capsys.readouterr().out))


def test_en_lankad_worktree_betror_worktreen_och_huvudklonen(
    huvudklon: Path, lankad_worktree: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Claude Code kör rollens hooks bara när huvudklonen, där definitionen räknas komma
    ifrån, är betrodd (research R35, *Orsaken till att rollens hook inte körde*)."""
    forvantat = _betrodda_mappar(lankad_worktree, huvudklon)
    assert _claude_json(lankad_worktree, capsys) == forvantat


def test_huvudklonen_sjalv_betror_en_mapp(
    huvudklon: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _claude_json(huvudklon, capsys) == _betrodda_mappar(huvudklon)


def test_en_katalog_som_inte_ar_ett_git_repo_ger_ett_fel_och_ingen_fil(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    katalog = tmp_path.resolve() / "inget-repo"
    katalog.mkdir()
    assert skript.main(["betrodda", str(katalog)]) == 2
    utskrift = capsys.readouterr()
    assert utskrift.out == ""
    assert skript.ANVANDNING not in utskrift.err, "felet ska gälla git-repot, inte argumenten"
