"""Starten av en autonom session: versionen av nono och utloggningen ur 1Password (T287, T296,
research R44 punkt 3 och R34, *Genomgången av issue #85*).

`agent/start.sh` körs här utanför sandlådan i en temporär hemkatalog, med en klon som bara
har det starten läser (`agent/` och `scripts/agentprofil.py`), en worktree till ett litet
repo och falska `nono` och `op` först i PATH. De falska programmen skriver sina argument i en
logg, och `nono --version` svarar med versionen i `FALSK_NONO_VERSION`, i samma form som nono
själv (`nono 0.84.0`). Med `DJPIGGVAR_AGENT_FRAN_KLONEN=1` hämtar starten inte `main`.

Den lägsta och den prövade versionen av nono är 0.84.0 (research R44 punkt 2 och 3): en äldre
nono stoppar starten med ett fel innan sessionen startar, och en nyare ger en varning.
"""

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
STARTEN = ROT / "agent" / "start.sh"
LAGSTA = "0.84.0"

FALSK_NONO = """#!/bin/sh
if [ "$1" = "--version" ]; then
  echo "nono ${FALSK_NONO_VERSION}"
  exit 0
fi
echo "nono $*" >>"${FALSK_LOGG}"
"""

FALSK_OP = """#!/bin/sh
echo "op $*" >>"${FALSK_LOGG}"
"""

INSTALLNINGAR = (
    "DJPIGGVAR_AGENT_NYCKEL=op://agent/nyckel\nDJPIGGVAR_CLAUDE_TOKEN=op://agent/claude\n"
)

GIT_MILJO = {
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
}


@dataclass(frozen=True)
class Starten:
    """Hemkatalogen, worktreen och loggen för en start."""

    hem: Path
    worktree: Path
    bin: Path
    logg: Path


def _skriv_programmet(fil: Path, text: str) -> None:
    fil.parent.mkdir(parents=True, exist_ok=True)
    fil.write_text(text, encoding="utf-8")
    fil.chmod(0o755)


def _git(katalog: Path, hem: Path, *argument: str) -> None:
    miljo = {"PATH": os.environ["PATH"], "HOME": str(hem), **GIT_MILJO}
    subprocess.run(["git", *argument], cwd=katalog, env=miljo, check=True, capture_output=True)


def _skapa_hemmet(hem: Path) -> None:
    """Gits inställning som starten kräver, inställningsfilen och klonen."""
    hem.mkdir()
    (hem / ".gitconfig").write_text("[safe]\n\tbareRepository = explicit\n", encoding="utf-8")
    installningar = hem / ".config" / "dj-piggvar-agent" / "installningar"
    installningar.parent.mkdir(parents=True)
    installningar.write_text(INSTALLNINGAR, encoding="utf-8")
    klonen = hem / ".local" / "share" / "dj-piggvar-agent" / "regler"
    shutil.copytree(ROT / "agent", klonen / "agent")
    (klonen / "scripts").mkdir()
    shutil.copy(ROT / "scripts" / "agentprofil.py", klonen / "scripts" / "agentprofil.py")


def _skapa_worktreen(katalog: Path, hem: Path) -> Path:
    """Ett repo med en commit och en adress till origin, och en worktree till det."""
    repo = katalog / "repo"
    repo.mkdir()
    _git(repo, hem, "init", "--quiet")
    _git(repo, hem, "remote", "add", "origin", "https://github.com/exempel/repo.git")
    _git(repo, hem, "commit", "--quiet", "--allow-empty", "--message", "feat: start")
    worktree = katalog / "worktree"
    _git(repo, hem, "worktree", "add", "--quiet", "-b", "gren", str(worktree))
    return worktree


@pytest.fixture
def starten(tmp_path: Path) -> Starten:
    hem = tmp_path / "hem"
    _skapa_hemmet(hem)
    bin_ = tmp_path / "bin"
    _skriv_programmet(bin_ / "nono", FALSK_NONO)
    _skriv_programmet(bin_ / "op", FALSK_OP)
    worktree = _skapa_worktreen(tmp_path, hem)
    return Starten(hem=hem, worktree=worktree, bin=bin_, logg=tmp_path / "anrop.log")


def _miljon(starten: Starten, nono_version: str) -> dict[str, str]:
    git = Path(shutil.which("git") or "/usr/bin/git").parent
    return {
        "PATH": f"{starten.bin}:{git}:/usr/bin:/bin",
        "HOME": str(starten.hem),
        "DJPIGGVAR_AGENT_FRAN_KLONEN": "1",
        "DJPIGGVAR_TJANSTEKONTO_TOKEN": "falsk-token",
        "FALSK_NONO_VERSION": nono_version,
        "FALSK_LOGG": str(starten.logg),
        **GIT_MILJO,
    }


def _starta(starten: Starten, nono_version: str = LAGSTA) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["/bin/bash", str(STARTEN), "--tjanstekonto-ur-miljon", str(starten.worktree)],
        env=_miljon(starten, nono_version),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def _anropen(starten: Starten) -> list[str]:
    if not starten.logg.exists():
        return []
    return starten.logg.read_text(encoding="utf-8").splitlines()


def _sessionen_startade(starten: Starten) -> bool:
    return any(anrop.startswith("nono run") for anrop in _anropen(starten))


def _varningarna(resultat: subprocess.CompletedProcess[str]) -> list[str]:
    return [rad for rad in resultat.stderr.splitlines() if "varning" in rad.lower()]


def test_starten_med_den_provade_nono_startar_sessionen_utan_varning(
    starten: Starten,
) -> None:
    resultat = _starta(starten, LAGSTA)

    assert resultat.returncode == 0, resultat.stderr
    assert _sessionen_startade(starten), resultat.stderr
    assert not _varningarna(resultat), resultat.stderr


@pytest.mark.parametrize("versionen", ["0.83.0", "0.9.0", "0.79.12"])
def test_en_aldre_nono_stoppar_starten_innan_sessionen_startar(
    versionen: str, starten: Starten
) -> None:
    """0.9.0 är äldre än 0.84.0, fast texten sorteras efter den."""
    resultat = _starta(starten, versionen)

    assert resultat.returncode != 0, resultat.stderr
    assert not _sessionen_startade(starten), _anropen(starten)
    assert versionen in resultat.stderr, resultat.stderr
    assert LAGSTA in resultat.stderr, resultat.stderr


@pytest.mark.parametrize("versionen", ["0.85.0", "0.84.10", "1.0.0"])
def test_en_nyare_nono_ger_en_varning_och_startar_sessionen(
    versionen: str, starten: Starten
) -> None:
    """Ägaren vet då att skydden bör prövas igen med den nya versionen (R34)."""
    resultat = _starta(starten, versionen)

    assert resultat.returncode == 0, resultat.stderr
    assert _sessionen_startade(starten), resultat.stderr
    assert any(versionen in rad for rad in _varningarna(resultat)), resultat.stderr


def test_starten_loggar_ut_alla_konton_ur_1password(starten: Starten) -> None:
    """T296: med flera inloggade konton loggar `op signout` bara ut ett."""
    resultat = _starta(starten)

    assert resultat.returncode == 0, resultat.stderr
    assert "op signout --all" in _anropen(starten), _anropen(starten)
