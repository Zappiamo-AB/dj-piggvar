"""Olika sätt att skriva sökvägar i ett kommando: gits egna mönster, parenteser, `<` och
målkatalogen i en flagga (research R34 punkt 3, T408). Hooken prövar det skyddade hur sökvägen
än skrivs. Jokertecken och klamrar i skalet står i test_jokertecken.py.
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


def _bash(kommando: str, projekt: Path) -> str | None:
    session = skript.Session(projekt=projekt, katalog=projekt, tiden_ar_slut=False)
    anrop = {"tool_name": "Bash", "tool_input": {"command": kommando}}
    return skript.skal_att_neka_anrop(anrop, session)


def _nekas_med_fraga(kommando: str, projekt: Path) -> None:
    skal = _bash(kommando, projekt)
    assert skal is not None
    assert "fråga ägaren" in skal


# --- Gits egna mönster -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "kommando",
    [
        "git rm -r ':/config'",
        "git rm -r ':(top)config'",
        "git rm -r ':!src'",
        r"git rm 'config/\prisregler.toml'",
        "git mv ':/config' dist/",
        r"git mv 'config/\prisregler.toml' dist/",
        "git checkout -- ':/config'",
        r"git checkout -- 'config/\prisregler.toml'",
        "git restore ':(top)config'",
        r"git restore 'config/\prisregler.toml'",
    ],
)
def test_kolon_forst_och_bakstreck_i_en_sokvag_till_git_nekas(kommando: str, projekt: Path) -> None:
    _nekas_med_fraga(kommando, projekt)


@pytest.mark.parametrize(
    "kommando",
    [
        "git rm 'config/[p/]risregler.toml'",
        "git rm 'config[/x]prisregler.toml'",
        "git mv 'config/[p/]risregler.toml' dist/",
        "git checkout -- 'config/[p/]risregler.toml'",
        "git restore 'config/[p/]risregler.toml'",
    ],
)
def test_en_teckenklass_i_git_kan_traffa_ett_snedstreck(kommando: str, projekt: Path) -> None:
    _nekas_med_fraga(kommando, projekt)


@pytest.mark.parametrize(
    "kommando",
    ["git add ':!src'", "git commit -m ':a'", r"git commit -m 'a\b'", "git rm 'src/[ab].py'"],
)
def test_git_som_inte_skriver_det_skyddade_gar(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is None


def test_git_push_med_kolon_har_kvar_sin_egen_regel(projekt: Path) -> None:
    skal = _bash("git push origin :gren", projekt)
    assert skal is not None
    assert "tar bort en gren" in skal


# --- Parenteser ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "kommando",
    [
        "rm -r (config|x)",
        "rm -r src/a (config|x)",
        "rm -r src/(a|b)",
        "mv src/a (config|x)",
        "cp src/a (config|x)",
        "touch (config|x)",
        "git rm -r (config|x)",
    ],
)
def test_ett_ord_foljt_av_en_parentes_nekas(kommando: str, projekt: Path) -> None:
    _nekas_med_fraga(kommando, projekt)


@pytest.mark.parametrize(
    "kommando",
    [
        "(cd src && rm a.md)",
        "rm src/a.md; (ls)",
        "rm src/a.md && (ls)",
        "rm src/a.md\n(ls)",
    ],
)
def test_en_parentes_runt_ett_eget_kommando_gar(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is None


# --- Omdirigering in -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "kommando",
    [
        "rm -r </dev/null config",
        "rm -r src/a < x config",
        "rm -r src/a 0< x config",
        "touch < x config/prisregler.toml",
        "git rm -r < x config",
    ],
)
def test_orden_efter_filen_som_lases_hor_till_kommandot(kommando: str, projekt: Path) -> None:
    _nekas_med_fraga(kommando, projekt)


@pytest.mark.parametrize(
    "kommando",
    [
        "rm src/a.md </dev/null",
        "cat < config/prisregler.toml",
        "touch src/a.md < config/prisregler.toml",
        "python3 - <<'E'\nprint(1)\nE",
        "tee dist/a.txt <<'E'\nrm -r config\nE",
    ],
)
def test_en_fil_som_bara_lases_gar(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is None


# --- Målkatalogen i en flagga ----------------------------------------------------------------


@pytest.mark.parametrize(
    "kommando",
    [
        "mv --target-directory=config src/prisregler.toml",
        "mv -tconfig src/prisregler.toml",
        "cp --target-directory=.claude src/a",
        "cp --target=.claude src/a",
        "cp -rt.claude src/a",
        "ln --target-directory=config src/prisregler.toml",
    ],
)
def test_malkatalogen_i_en_flagga_provas(kommando: str, projekt: Path) -> None:
    _nekas_med_fraga(kommando, projekt)


@pytest.mark.parametrize("kommando", ["cp --target-directory=dist src/a", "cp -tdist src/a"])
def test_en_oskyddad_malkatalog_i_en_flagga_gar(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is None
