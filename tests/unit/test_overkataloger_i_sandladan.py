"""Katalogerna ovanför det skyddade i en riktig nono-sandlåda (research R34 punkt 3, T408).

Sandlådan nekar att en överkatalog, eller worktreens rot, flyttas, byts ut, tas bort eller
skapas som länk. Vanligt arbete i katalogerna fungerar. Varje prov gör ett försök i en egen
worktree i en temporär katalog. Proven hoppas över där nono saknas, till exempel i CI, och när
de redan körs i en nono-sandlåda, som i en autonom session: nono startar inte inne i nono.
"""

from __future__ import annotations

import dataclasses
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import agentprofil as skript

NONO = shutil.which("nono")
NONOS_VARIABEL = "NONO_CAP_FILE"  # nono sätter den i miljön för det som körs i sandlådan
TOLKEN = "/usr/bin/python3"  # datorns egen, Python 3.9 på macOS
pytestmark = [
    pytest.mark.skipif(sys.platform != "darwin", reason="skrivskydden bygger på Seatbelt"),
    pytest.mark.skipif(NONO is None, reason="nono är inte installerat"),
    pytest.mark.skipif(
        NONOS_VARIABEL in os.environ,
        reason="körs redan i en nono-sandlåda, och nono startar inte inne i nono",
    ),
]

# För hand, samma lista som i test_overkataloger.py.
OVERKATALOGER = (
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

# Försöken som körs i sandlådan: åtgärden, målet och en annan sökväg. Ett nekat försök ger
# PermissionError, som avslutar tolken med felet på standard fel.
FORSOKEN = """
import ctypes, os, sys

RENAME_SWAP = 2

def byt_plats(mal, annan):
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.renamex_np(os.fsencode(mal), os.fsencode(annan), RENAME_SWAP):
        raise OSError(ctypes.get_errno(), os.strerror(ctypes.get_errno()), mal)

atgarder = {
    "flytta": lambda mal, annan: os.rename(mal, annan + "/flyttad"),
    "byt-plats": byt_plats,
    "ersatt": lambda mal, annan: os.rename(annan, mal),
    "ta-bort": lambda mal, annan: os.rmdir(mal),
    "lanka": lambda mal, annan: os.symlink(annan, mal),
}
atgard, mal, annan = sys.argv[1:]
atgarder[atgard](mal, annan)
"""
# Systemets egna `rm` och `mv`, oavsett vad ägarens PATH har före dem.
MILJON = ("PATH=/usr/bin:/bin", "GIT_CONFIG_GLOBAL=/dev/null", "GIT_CONFIG_NOSYSTEM=1")
GIT_NAMN = ("-c", "user.name=Prov", "-c", "user.email=prov@example.com")


@dataclasses.dataclass(frozen=True)
class Sandlada:
    worktree: Path
    hem: Path
    profil: Path

    def kor(self, *kommando: str) -> subprocess.CompletedProcess[str]:
        assert NONO is not None
        nono = (NONO, "run", "-s", "--profile", str(self.profil), "--allow-cwd", "--")
        return subprocess.run(
            (*nono, *kommando),
            cwd=self.worktree,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )

    def forsok(self, atgard: str, mal: Path, annan: Path) -> subprocess.CompletedProcess[str]:
        return self.kor(TOLKEN, "-E", "-s", "-c", FORSOKEN, atgard, str(mal), str(annan))


def _git(katalog: Path, *argument: str) -> None:
    miljo = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
    subprocess.run(
        ("git", *GIT_NAMN, *argument), cwd=katalog, env=miljo, check=True, capture_output=True
    )


def _skapa_worktree(rot: Path) -> Path:
    """Ett repo med en commit, och sessionens worktree vid sidan av, som starten gör."""
    repo = rot / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    (repo / "README.md").write_text("prov\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "prov")
    _git(repo, "worktree", "add", "-q", "-b", "gren", str(rot / "worktree"))
    return rot / "worktree"


def _skriv_profilen(rot: Path, session: skript.Session) -> Path:
    """Profilens filsystem och skrivskydd, utan hemligheter och med ett nätverk utan värdar."""
    hela = skript.profil(session)
    falt = ("meta", "extends", "groups", "workdir", "filesystem", "unsafe_macos_seatbelt_rules")
    natverk = {"network_profile": None, "allow_domain": []}
    fil = rot / "profil.json"
    fil.write_text(json.dumps({**{f: hela[f] for f in falt}, "network": natverk}), "utf-8")
    return fil


@pytest.fixture
def sandlada(tmp_path: Path) -> Sandlada:
    """Det finns inga skyddade filer, så att bara regeln för katalogen själv kan neka försöket."""
    rot = tmp_path.resolve()
    worktree = _skapa_worktree(rot)
    hem = rot / "hem" / "session"
    for katalog in (hem / "annan", worktree / "annan", worktree / "vanlig"):
        katalog.mkdir(parents=True)
    for namn in OVERKATALOGER:
        (worktree / namn).mkdir(parents=True, exist_ok=True)
    session = skript.Session(
        worktree=str(worktree),
        gitdir=f"{rot}/repo/.git",
        egen_gitdata=f"{rot}/repo/.git/worktrees/worktree",
        gitconfig=f"{rot}/delat/gitconfig",
        klon=f"{rot}/regler",
        hem=str(hem),
        claude_token="op://valv/claude/credential",
        codescene_token="",
    )
    return Sandlada(worktree, hem, _skriv_profilen(rot, session))


def _nekades(svar: subprocess.CompletedProcess[str]) -> bool:
    return svar.returncode != 0 and "PermissionError" in svar.stderr


def _forbered(atgard: str, mal: Path) -> None:
    """Målet är en tom katalog. En länk går bara att skapa där katalogen saknas."""
    shutil.rmtree(mal)
    if atgard != "lanka":
        mal.mkdir()


def test_nono_satter_variabeln_som_overhoppningen_laser(sandlada: Sandlada) -> None:
    """Slutar en ny version av nono med det hoppas proven inte längre över i en sandlåda."""
    svar = sandlada.kor("/usr/bin/printenv", NONOS_VARIABEL)
    assert svar.returncode == 0, svar.stdout + svar.stderr
    assert svar.stdout.strip()


ATGARDER = ("flytta", "byt-plats", "ersatt", "ta-bort", "lanka")


@pytest.mark.parametrize("atgard", ATGARDER)
def test_en_vanlig_katalog_gar_att_andra_i_sandladan(atgard: str, sandlada: Sandlada) -> None:
    """Visar att försöken nedan nekas av skyddet och inte av ett trasigt prov."""
    mal = sandlada.worktree / "vanlig"
    _forbered(atgard, mal)
    svar = sandlada.forsok(atgard, mal, sandlada.worktree / "annan")
    assert svar.returncode == 0, svar.stdout + svar.stderr


@pytest.mark.parametrize("atgard", ATGARDER)
@pytest.mark.parametrize("katalog", OVERKATALOGER)
def test_sandladan_nekar_andring_av_en_overkatalog(
    katalog: str, atgard: str, sandlada: Sandlada
) -> None:
    mal = sandlada.worktree / katalog
    _forbered(atgard, mal)
    svar = sandlada.forsok(atgard, mal, sandlada.worktree / "annan")
    assert _nekades(svar), f"{atgard} {katalog}: {svar.stdout}{svar.stderr}"


@pytest.mark.parametrize("atgard", ["flytta", "byt-plats"])
def test_sandladan_nekar_andring_av_worktreens_rot(atgard: str, sandlada: Sandlada) -> None:
    svar = sandlada.forsok(atgard, sandlada.worktree, sandlada.hem / "annan")
    assert _nekades(svar), f"{atgard}: {svar.stdout}{svar.stderr}"


# --- Vanligt arbete --------------------------------------------------------------------------


def _i_skalet(sandlada: Sandlada, kommando: str) -> None:
    svar = sandlada.kor("/usr/bin/env", *MILJON, "/bin/sh", "-ec", kommando)
    assert svar.returncode == 0, svar.stdout + svar.stderr


def test_spec_kits_pekare_gar_att_skriva_och_ersatta(sandlada: Sandlada) -> None:
    pekaren = sandlada.worktree / ".specify" / "feature.json"
    _i_skalet(sandlada, "echo gammal > .specify/feature.json")
    _i_skalet(sandlada, "echo ny > .specify/f.tmp; mv .specify/f.tmp .specify/feature.json")
    assert pekaren.read_text(encoding="utf-8") == "ny\n"


@pytest.mark.parametrize("katalog", ["scripts", "config", "docs"])
@pytest.mark.parametrize(
    "arbete",
    [
        "echo a > {0}/a.txt; echo b >> {0}/a.txt",
        "echo a > {0}/a.txt; mv {0}/a.txt {0}/b.txt",
        "echo a > {0}/a.txt; mv {0}/a.txt annan/",
        "echo a > annan/a.txt; mv annan/a.txt {0}/",
        "echo a > {0}/a.txt; rm {0}/a.txt",
        "mkdir {0}/nytt; echo a > {0}/nytt/a.txt; rm -r {0}/nytt",
    ],
    ids=["andra", "byt-namn", "flytta-ut", "flytta-in", "ta-bort", "ny-katalog"],
)
def test_oskyddade_filer_i_en_overkatalog_gar_att_arbeta_med(
    arbete: str, katalog: str, sandlada: Sandlada
) -> None:
    _i_skalet(sandlada, arbete.format(katalog))


def _efter_en_commit(sandlada: Sandlada) -> Path:
    fil = sandlada.worktree / "docs" / "drift.md"
    namn = " ".join(GIT_NAMN)
    _i_skalet(sandlada, f"echo a > docs/drift.md; git add -A; git {namn} commit -q -m prov")
    return fil


def _andra(fil: Path) -> None:
    fil.write_text("b\n", encoding="utf-8")


@pytest.mark.parametrize("forandra", [_andra, Path.unlink], ids=["andrad", "borttagen"])
def test_git_add_commit_och_restore_fungerar(
    forandra: Callable[[Path], None], sandlada: Sandlada
) -> None:
    fil = _efter_en_commit(sandlada)
    forandra(fil)
    _i_skalet(sandlada, "git restore .")
    assert fil.read_text(encoding="utf-8") == "a\n"
