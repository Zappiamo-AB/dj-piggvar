"""Katalogerna ovanför det skyddade: listan, hooken och profilen (research R34 punkt 3, T408).

En överkatalog har en skyddad fil eller katalog under sig, till exempel `config` när
`config/prisregler.toml` är skyddad. Själva katalogen ska stå kvar, men oskyddade filer i den går
att skapa, ändra, flytta och ta bort. Proven i en riktig sandlåda står i
test_overkataloger_i_sandladan.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import agentprofil
import agentskydd as skript
import agentskyddat

# För hand, oberoende av hur listan räknas fram. En ny skyddad post i en ny katalog förs in här.
ALLA_OVERKATALOGER = (
    ".codescene",
    ".specify",
    ".specify/memory",
    "config",
    "docs",
    "docs/doman",
    "docs/matt",
    "frontend",
    "scripts",
)
HOOKENS_POSTER = (*agentskyddat.SKYDDADE_FILER, *agentskyddat.SKYDDADE_KATALOGER)
POSTER_I_EN_KATALOG = tuple(post for post in HOOKENS_POSTER if "/" in post)

WORKTREE = "/Users/agare/orca/dj-piggvar/gren"
GITDIR = "/Users/agare/repon/dj-piggvar/.git"


@pytest.fixture
def projekt(tmp_path: Path) -> Path:
    """En worktree med överkatalogerna och några oskyddade kataloger."""
    rot = tmp_path.resolve() / "worktree"
    for katalog in (*ALLA_OVERKATALOGER, "specs/001-webbplats", ".github/workflows", "src", "dist"):
        (rot / katalog).mkdir(parents=True, exist_ok=True)
    return rot


def _bash(kommando: str, projekt: Path) -> str | None:
    session = skript.Session(projekt=projekt, katalog=projekt, tiden_ar_slut=False)
    anrop = {"tool_name": "Bash", "tool_input": {"command": kommando}}
    return skript.skal_att_neka_anrop(anrop, session)


def _regler() -> list[str]:
    return agentprofil.skrivskydd(
        agentprofil.Session(
            worktree=WORKTREE,
            gitdir=GITDIR,
            egen_gitdata=f"{GITDIR}/worktrees/gren",
            gitconfig="/Users/agare/delat/gitconfig",
            klon="/Users/agare/regler",
            hem="/Users/agare/hem/session",
            claude_token="op://valv/claude/credential",
            codescene_token="",
        )
    )


def _forbud(sokvag: str) -> str:
    return f'(deny file-write* (literal "{sokvag}"))'


# --- Listan ----------------------------------------------------------------------------------


def test_overkatalogerna_ar_de_i_handlistan() -> None:
    assert agentskyddat.OVERKATALOGER == ALLA_OVERKATALOGER


def test_overkatalogerna_raknas_fram_ur_hookens_listor() -> None:
    over = agentskyddat.overkataloger(agentskyddat.SKYDDADE_FILER, agentskyddat.SKYDDADE_KATALOGER)
    assert over == ALLA_OVERKATALOGER


@pytest.mark.parametrize("post", POSTER_I_EN_KATALOG)
def test_varje_skyddad_post_har_sin_katalog_bland_overkatalogerna(post: str) -> None:
    assert post.rpartition("/")[0] in agentskyddat.OVERKATALOGER


def test_filer_och_kataloger_ger_bada_overkataloger_i_bokstavsordning() -> None:
    over = agentskyddat.overkataloger(("moln/regler.toml", "Makefile"), ("infra/stackar", "agent"))
    assert over == ("infra", "moln")


def test_alla_nivaer_ovanfor_en_skyddad_katalog_raknas() -> None:
    assert agentskyddat.overkataloger((), ("moln/miljo/prod",)) == ("moln", "moln/miljo")


def test_overkatalogerna_har_skiftlaget_som_i_listorna() -> None:
    over = agentskyddat.overkataloger(("Sources/App/Regler.swift",), ())
    assert over == ("Sources", "Sources/App")


@pytest.mark.parametrize("katalog", [".", "", "specs"])
def test_roten_och_specs_star_inte_i_listan(katalog: str) -> None:
    assert katalog not in agentskyddat.OVERKATALOGER


def test_specs_star_i_listan_nar_nagot_dar_ar_skyddat() -> None:
    over = agentskyddat.overkataloger(("specs/001-x/contracts/api.yaml",), ())
    assert over == ("specs", "specs/001-x", "specs/001-x/contracts")


# --- Mönstren --------------------------------------------------------------------------------


def test_hookens_monster_kommer_ur_hookens_listor() -> None:
    monstren = agentskyddat.skyddade_monster(
        agentskyddat.SKYDDADE_FILER, agentskyddat.SKYDDADE_KATALOGER
    )
    assert monstren == (skript.SKYDDAT, skript.HAR_SKYDDAT)


@pytest.mark.parametrize("katalog", [*ALLA_OVERKATALOGER, "specs", "specs/001-webbplats"])
def test_hookens_monster_tacker_overkatalogerna(katalog: str) -> None:
    assert skript.HAR_SKYDDAT.fullmatch(katalog)


def test_monstren_skiljer_en_skyddad_katalog_fran_katalogen_ovanfor() -> None:
    skyddat, har_skyddat = agentskyddat.skyddade_monster((), ("infra/stackar",))
    assert skyddat.fullmatch("infra/stackar/sajt.py")
    assert not skyddat.fullmatch("infra")
    assert har_skyddat.fullmatch("infra")


@pytest.mark.parametrize(
    ("katalog", "gruppen"),
    [("specs/001-webbplats", "specs/001-webbplats"), ("specs", None), ("config", None)],
)
def test_gruppen_spec_ar_ett_namn_direkt_i_specs(katalog: str, gruppen: str | None) -> None:
    traff = skript.HAR_SKYDDAT.fullmatch(katalog)
    assert traff is not None
    assert traff["spec"] == gruppen


# --- Profilen --------------------------------------------------------------------------------


@pytest.mark.parametrize("katalog", ALLA_OVERKATALOGER)
def test_profilen_nekar_skrivning_av_overkatalogen_sjalv(katalog: str) -> None:
    assert _forbud(f"{WORKTREE}/{katalog}") in _regler()


def test_profilen_nekar_skrivning_av_worktreens_rot() -> None:
    assert _forbud(WORKTREE) in _regler()


def test_sandladans_listor_ar_profilens() -> None:
    assert agentprofil.SKYDDADE_FILER == agentskyddat.SANDLADANS_FILER
    assert agentprofil.SKYDDADE_KATALOGER == agentskyddat.SANDLADANS_KATALOGER


@pytest.mark.parametrize("sokvag", [WORKTREE, *(f"{WORKTREE}/{k}" for k in ALLA_OVERKATALOGER)])
def test_profilen_nekar_inte_allt_under_en_overkatalog(sokvag: str) -> None:
    assert f'(deny file-write* (subpath "{sokvag}"))' not in _regler()


# --- Hooken nekar ----------------------------------------------------------------------------

FLYTTAR_ELLER_TAR_BORT = (
    "mv {} dist/flyttad",
    "rm -rf {}",
    "git mv {} dist/flyttad",
    "git rm -r {}",
)


@pytest.mark.parametrize("mall", FLYTTAR_ELLER_TAR_BORT)
@pytest.mark.parametrize("katalog", [*ALLA_OVERKATALOGER, "specs", "specs/001-webbplats"])
def test_hooken_nekar_att_en_overkatalog_flyttas_eller_tas_bort(
    katalog: str, mall: str, projekt: Path
) -> None:
    assert _bash(mall.format(katalog), projekt) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "mv config dist/config",
        "mv config/ dist/config",
        "mv ./config dist/config",
        "mv CONFIG dist/config",
        "mv src/a.py config dist/",
        "mv -t dist config",
        "mv -S .bak config dist/config",
        "cd docs && rm -r matt",
        "cd docs && mv matt ../dist/matt",
        "git -C docs rm -r matt",
        "git -C docs mv matt doman/matt",
        "git rm -r .",
        "mv . ../x",
    ],
)
def test_hooken_nekar_overkatalogen_hur_den_an_skrivs(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "mv src/Makefile .",
        "mv src/prisregler.toml config/",
        "mv src/config .",
        "mv src/memory .specify/",
        "mv src/a.py src/config .",
        "mv src/specs .",
        "mv src/001-webbplats specs/",
        "cp src/Makefile .",
        "cp -r src/config .",
        "cp -r src/. .",
        "cp -r src/matt docs/",
        "cp -r src/001-webbplats specs",
        "ln -s ../src/Makefile .",
        "ln -s src/config .",
        "ln -s src/config",
        "ln -s ../src/matt docs/",
        "mv src/config . 2>/dev/null",
        "git mv src/config .",
        "cp -t . src/config",
        "mv -t . src/config",
    ],
)
def test_hooken_nekar_nar_kallans_namn_i_malkatalogen_ar_skyddat(
    kommando: str, projekt: Path
) -> None:
    skal = _bash(kommando, projekt)
    assert skal is not None
    assert "fråga ägaren" in skal


@pytest.mark.parametrize(
    "kommando",
    [
        "mv config dist/config",
        "rm -rf config",
        "git mv config dist/config",
        "git rm -r config",
        "cp -r src/config .",
    ],
)
def test_skalet_sager_varfor_och_vad_agenten_ska_gora(kommando: str, projekt: Path) -> None:
    skal = _bash(kommando, projekt)
    assert skal is not None
    assert "config" in skal
    assert "skyddade filer under sig" in skal
    assert "enskilda filer" in skal
    assert "fråga ägaren" in skal


@pytest.mark.parametrize(
    "kommando",
    [
        "rm config/prisregler.toml",
        "cp src/x .claude/a 2>&1",
        "find src -name x -exec cp {} .claude/ \\;",
        "find src -name x -exec cp {} .claude/ \\; 2>/dev/null",
        "find src -name x -exec cp {} .claude/ \\; -print",
        "find src -name x -exec cp {} .claude/ + 2>/dev/null",
        "find src -exec cp + .claude/ \\;",
        "find src -exec cp + -f .claude/ \\;",
        "find src -exec cp {} dist/ \\; -fprint .claude/x",
    ],
)
def test_det_skyddade_har_kvar_sitt_eget_skal(kommando: str, projekt: Path) -> None:
    skal = _bash(kommando, projekt)
    assert skal is not None
    assert "fråga ägaren" in skal
    assert "under sig" not in skal


# --- Hooken tillåter -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "kommando",
    [
        "echo '{}' > .specify/feature.json",
        "mv .specify/feature.json.tmp .specify/feature.json",
        "touch scripts/nytt.py",
        "sed -i '' 's/a/b/' docs/drift.md",
        "mv scripts/a.py scripts/b.py",
        "mv config/egen.toml src/egen.toml",
        "rm docs/drift.md",
        "rm -r scripts/nytt",
        "mkdir -p docs/nytt scripts/nytt",
        "mv src/a.py scripts/",
        "mv src/a.py scripts",
        "cp src/a.toml config/",
        "ln -s ../src/a.md docs/",
        "cp -r config dist/config",
        "git mv src/a.py scripts/",
        "git mv docs/a.md docs/b.md",
        "git rm docs/drift.md",
        "mv src/plan.md specs/001-webbplats/",
        "rm -r specs/001-webbplats/checklists",
        "git add -A",
        "git add scripts config docs",
        'git commit -m "docs: ny text"',
        "git restore .",
        "mv src/a config/ 2>/dev/null",
        "cp src/a config/ 2>&1",
        "find src -name x -exec mv {} config/ \\;",
        "find src -name x -exec mv {} config/ \\; 2>/dev/null",
        "find src -name x -exec mv {} config/ \\; -print",
        "find src -name x -exec mv {} config/ + 2>/dev/null",
    ],
)
def test_hooken_tillater_arbete_i_en_overkatalog(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is None


# --- En annan version i git ------------------------------------------------------------------


@pytest.mark.parametrize(
    "kommando",
    [
        "git checkout main -- config",
        "git checkout HEAD~5 -- .",
        "git checkout main config",
        "git checkout abc123 -- src docs/",
        "git checkout main -- specs/001-webbplats",
        "git restore --source=HEAD~5 .specify",
        "git restore --source HEAD~5 config",
        "git restore -s main .",
        "git restore -smain config",
        "git restore --staged --source=main config",
        "git -C docs checkout main -- matt",
        "git reset main -- config",
        "git reset HEAD~1 config",
        "git reset main -- config/prisregler.toml",
    ],
)
def test_en_overkatalog_hamtas_inte_fran_en_annan_version(kommando: str, projekt: Path) -> None:
    skal = _bash(kommando, projekt)
    assert skal is not None
    assert "fråga ägaren" in skal


@pytest.mark.parametrize(
    "kommando",
    [
        "git restore .",
        "git restore config",
        "git restore --staged config",
        "git restore --source=HEAD config",
        "git checkout -- config",
        "git checkout HEAD -- config",
        "git checkout main",
        "git checkout -b docs",
        "git checkout -b docs origin/main",
        "git checkout main -- src/a.py",
        "git checkout main -- docs/drift.md",
        "git restore --source=main src",
        "git reset",
        "git reset HEAD -- config",
        "git reset -- config",
        "git reset --soft HEAD~1",
        "git reset main -- src",
    ],
)
def test_head_och_oskyddade_sokvagar_i_git_gar(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is None


# --- Filer och kataloger direkt i specs ------------------------------------------------------


@pytest.fixture
def med_filer_i_specs(projekt: Path) -> Path:
    """Vanliga filer i `specs/` och `src/`, och kataloger och en länk som kan bli en spec.

    Målet för en länk räknas från katalogen där länken ligger. `../a` i `specs/` är därför
    katalogen `a` i worktreen, och `../b` saknas, fast båda är filer räknat från worktreen.
    """
    for fil in ("specs/README.md", "specs/anteckning.md", "src/oversikt.md"):
        (projekt / fil).write_text("text\n", encoding="utf-8")
    for katalog in ("src/002-ny", "a"):
        (projekt / katalog).mkdir()
    (projekt / "src/lank").symlink_to("002-ny")
    for fil in ("a", "b"):
        (projekt.parent / fil).write_text("text\n", encoding="utf-8")
    return projekt


@pytest.mark.parametrize(
    "kommando",
    [
        "rm specs/README.md",
        "mv specs/anteckning.md docs/",
        "cp src/oversikt.md specs/",
        "mv src/oversikt.md specs/",
    ],
)
def test_en_vanlig_fil_direkt_i_specs_ar_ingen_overkatalog(
    kommando: str, med_filer_i_specs: Path
) -> None:
    assert _bash(kommando, med_filer_i_specs) is None


@pytest.mark.parametrize(
    "kommando",
    [
        "rm -r specs/001-webbplats",
        "cp -r src/002-ny specs",
        "mv src/002-ny specs/",
        "mv src/lank specs/",
        "ln -s ../a specs/",
        "ln -s ../b specs/",
        "cp -r src/001-webbplats specs",
        "mv src/001-webbplats specs/",
        "mv src/finns-inte specs/",
        "rm -r specs/finns-inte",
    ],
)
def test_en_katalog_eller_en_okand_sokvag_direkt_i_specs_nekas(
    kommando: str, med_filer_i_specs: Path
) -> None:
    skal = _bash(kommando, med_filer_i_specs)
    assert skal is not None
    assert "skyddade filer under sig" in skal
