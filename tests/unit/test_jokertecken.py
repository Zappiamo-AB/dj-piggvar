"""Sökvägar med jokertecken och klamrar i hooken (research R34 punkt 3, T408).

Hooken prövar mönstret mot allt som det kan träffa, utan att läsa disken. Därför är worktreen
tom i alla prov. Proven för sökvägar utan jokertecken står i test_overkataloger.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import agentskydd as skript


@pytest.fixture
def projekt(tmp_path: Path) -> Path:
    """En tom worktree."""
    rot = tmp_path.resolve() / "worktree"
    rot.mkdir()
    return rot


def _skalet(verktyg: str, indata: dict[str, str], projekt: Path) -> str | None:
    session = skript.Session(projekt=projekt, katalog=projekt, tiden_ar_slut=False)
    return skript.skal_att_neka_anrop({"tool_name": verktyg, "tool_input": indata}, session)


def _bash(kommando: str, projekt: Path) -> str | None:
    return _skalet("Bash", {"command": kommando}, projekt)


def _nekas_med_fraga(kommando: str, projekt: Path) -> None:
    skal = _bash(kommando, projekt)
    assert skal is not None
    assert "fråga ägaren" in skal


# --- Mönstren --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "monster",
    [
        "config/*",
        "config/*.toml",
        "config/pris*",
        "config/prisregler.tom?",
        "config/prisregler.tom[l]",
        "config/[a-p]risregler.toml",
        "config/[!x]risregler.toml",
        "config/[[:lower:]]risregler.toml",
        "conf*/prisregler.toml",
        "*/prisregler.toml",
        "./config/*.toml",
        "src/../config/*.toml",
        "CONFIG/PRIS*",
        "*.toml",
        "docs/*/ordlista.md",
        "**/prisregler.toml",
        "docs/**/ordlista.md",
        "specs/*/spec.md",
        "specs/001-webbplats/*.md",
        "infra/*.py",
        "inf*/app.py",
        ".github/**/*.yml",
    ],
)
def test_ett_monster_som_kan_traffa_nagot_skyddat_nekas(monster: str, projekt: Path) -> None:
    _nekas_med_fraga(f"rm {monster}", projekt)


@pytest.mark.parametrize(
    "monster",
    [
        "config/{prisregler,egen}.toml",
        "{src,config}/prisregler.toml",
        "{src/a,config/prisregler}.toml",
        "{src/a,{docs/a,config/prisregler}}.toml",
        "config/{egen,pris{lista,regler}}.toml",
        "config/{egen,pris*}.toml",
        "CONFIG/{Egen,Prisregler}.toml",
    ],
)
def test_klamrar_provas_mot_varje_alternativ(monster: str, projekt: Path) -> None:
    _nekas_med_fraga(f"touch {monster}", projekt)


def test_ett_monster_med_hel_sokvag_provas_fran_worktreen(projekt: Path) -> None:
    _nekas_med_fraga(f"rm {projekt}/config/*.toml", projekt)


@pytest.mark.parametrize("kommando", ["rm -r *hub", "rm -r ?claude", "cp x *mcp.json"])
def test_jokertecken_traffar_namn_som_borjar_med_punkt(kommando: str, projekt: Path) -> None:
    _nekas_med_fraga(kommando, projekt)


@pytest.mark.parametrize(
    "kommando",
    [
        "rm -r confi{a..z}",
        "rm -r confi{a..z..2}",
        "rm config/{a..z}risregler.toml",
        "rm -r {src,confi{a..z}}",
        "touch config/prisregler{1..9}",
    ],
)
def test_ett_intervall_i_klamrar_raknas_som_en_stjarna(kommando: str, projekt: Path) -> None:
    _nekas_med_fraga(kommando, projekt)


@pytest.mark.parametrize(
    "kommando",
    [
        "rm src/**/../a.md",
        "rm src/.*/../a.md",
        "rm src/?/../a.md",
        "rm src/[ab]/../a.md",
        "rm src/{a,*}/../b.md",
        "touch src/*/../b.py",
        "mv src/*/../a.md dist/",
        "cp x src/*/../a.md",
        "echo x > src/*/../a.md",
        "git rm 'src/*/../a.md'",
    ],
)
def test_tva_punkter_efter_ett_led_med_jokertecken_nekas(kommando: str, projekt: Path) -> None:
    _nekas_med_fraga(kommando, projekt)


@pytest.mark.parametrize(
    "kommando",
    ["cd src/**", "cd src/* && rm a.md", "cd src/** && rm ../a.md", "pushd src/a*"],
)
def test_cd_till_ett_mal_med_jokertecken_nekas(kommando: str, projekt: Path) -> None:
    _nekas_med_fraga(kommando, projekt)


# --- Kommandona som skriver ------------------------------------------------------------------


@pytest.mark.parametrize(
    "kommando",
    [
        "mv config/*.toml dist/",
        "cp src/a.toml config/pris*",
        "cp src/prisregler.toml conf*",
        "ln -s ../src/a.toml config/pris*",
        "git rm '*.toml'",
        "git rm 'docs/*.md'",
        "git mv 'config/*.toml' dist/",
        "git checkout -- 'config/*'",
        "git checkout main -- '*.toml'",
        "git restore '*.toml'",
        "git -C docs restore '*.md'",
        "sed -i '' 's/a/b/' config/*.toml",
        "sed -i '' 's/.*/x/' {src,config}/prisregler.toml",
        "echo x | tee config/pris*",
        "touch scripts/agent*.py",
        "echo x > config/pris*",
        "echo x >> conf*/prisregler.toml",
        "bash -c 'rm config/*.toml'",
        "cd config && rm *.toml",
        "cd conf* && rm prisregler.toml",
    ],
)
def test_varje_kommando_som_skriver_provar_monstret(kommando: str, projekt: Path) -> None:
    _nekas_med_fraga(kommando, projekt)


@pytest.mark.parametrize(
    "kommando",
    [
        "rm -r *",
        "rm -r conf*",
        "rm -r ?onfig",
        "rm -r [c]onfig",
        "rm -r {src,config}",
        "rm -r docs/*",
        "rm -r docs/{nytt,matt}",
        "rm -r specs/001-*",
        "cd docs && rm -r *",
        "mv conf* dist/",
        "mv docs/m* dist/",
        "mv ../work* dist/",
        "git rm -r 'conf*'",
        "git mv 'conf*' dist/",
    ],
)
def test_en_overkatalog_som_monstret_kan_traffa_star_kvar(kommando: str, projekt: Path) -> None:
    _nekas_med_fraga(kommando, projekt)


@pytest.mark.parametrize("start", ["*", "s*", "conf*", "docs/*", "{src,config}", "src/*/.."])
def test_find_som_tar_bort_borjar_inte_i_nagot_skyddat(start: str, projekt: Path) -> None:
    assert _bash(f"find {start} -name '*.pyc' -delete", projekt) is not None


# --- Källans namn i målet --------------------------------------------------------------------


@pytest.mark.parametrize(
    "kommando",
    [
        "cp -r src/* .",
        "cp src/*.py scripts/",
        "cp src/*.toml config/",
        "cp -r src/{config,nytt} .",
        "cp -r src/m* docs/",
        "cp src/*.md specs/001-webbplats/",
        "mv src/* .",
        "mv src/*.py scripts/",
        "git mv 'src/*.py' scripts/",
        "ln -s ../src/*.py scripts/",
    ],
)
def test_kallans_sista_led_ar_namnet_i_malet(kommando: str, projekt: Path) -> None:
    _nekas_med_fraga(kommando, projekt)


@pytest.mark.parametrize("kallan", ["src/.", "src/..", "src/"])
@pytest.mark.parametrize(
    "malet", [".", "config", "docs/", "scripts", ".specify", "specs", "specs/001-webbplats"]
)
def test_innehallet_i_en_katalog_kopieras_inte_till_en_overkatalog(
    kallan: str, malet: str, projekt: Path
) -> None:
    _nekas_med_fraga(f"cp -r {kallan} {malet}", projekt)


# --- Hooken tillåter -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "kommando",
    [
        "rm src/*.pyc",
        "rm docs/*.tmp",
        "rm -rf dist/*",
        "rm *.log",
        "rm -r src/**/*.pyc",
        "rm config/egen*.toml",
        "rm specs/*/plan.md",
        "rm src/[ab].py",
        "rm src/../src/*.pyc",
        "rm src/a..b*",
        "rm src/a*/..b.md",
        "ls src/*/..",
        "cd src && rm ../dist/*",
        "cd src && rm *.pyc",
        "cd src/a && ls ../*",
        "rm -r docs/{nytt,gammalt}",
        "cd src && rm -r *",
        "touch src/{a,b}.py",
        "rm src/a{1..9}.py",
        "rm src/a{1..9..2}.py",
        "rm dist/{a..c}.txt",
        "touch {config,docs}/egen.toml",
        "echo x > src/a*.txt",
        "sed -i '' 's/.*/x/' docs/drift.md",
        "sed -i '' 's/a*b/c/' src/a.py",
        "git add '*.py'",
        "git commit -m 'docs: a*'",
        "git rm 'src/*.py'",
        "git restore 'src/*'",
        "find src -name '*.pyc' -delete",
        "find src -name x -exec rm {} +",
        "find src/* -name '*.pyc' -delete",
        "find * -name '*.toml'",
        "ls config/*",
        "cat docs/*",
        "echo {} > .specify/feature.json",
    ],
)
def test_ett_monster_som_inte_kan_traffa_nagot_skyddat_gar(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is None


@pytest.mark.parametrize(
    "kommando",
    [
        "cp config/* dist/",
        "cp config/*.toml dist/",
        "cp src/*.md docs/",
        "cp src/* dist/",
        "cp src/{a,b}.py scripts/",
        "mv src/*.md docs/",
        "cp -r src/. dist/",
        "cp -r src/.. dist/",
        "cp -r src/ dist/",
        "cp -r src/. docs/nytt",
    ],
)
def test_kallan_far_ha_jokertecken_nar_malet_ar_oskyddat(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is None


@pytest.mark.parametrize("verktyg", ["Edit", "Write"])
def test_filverktygen_far_skriva_en_fil_med_klammer_i_namnet(verktyg: str, projekt: Path) -> None:
    assert _skalet(verktyg, {"file_path": "src/[id].tsx"}, projekt) is None
