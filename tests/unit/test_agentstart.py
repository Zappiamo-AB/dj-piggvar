"""Starten av en autonom session: versionen av nono, utloggningen ur 1Password, PATH utan
ägarens Claude-katalog och kontrollerna före start (T287, T296, T307, T210, research R44
punkt 3 och R34, *Genomgången av issue #85*, *Sandlådan och paketeringen av Lambda* och
*En egen katalog per session, och starten skriver aldrig där en session kan skriva*).

`agent/start.sh` körs här utanför sandlådan i en temporär hemkatalog, med en klon som bara
har det starten läser (`agent/` och `scripts/`), en worktree till ett litet repo och falska
`nono` och `op` först i PATH. De falska programmen skriver sina argument i en
logg, den falska `nono` också sin PATH, och `nono --version` svarar med versionen i
`FALSK_NONO_VERSION`, i samma form som nono själv (`nono 0.84.0`).
Med `DJPIGGVAR_AGENT_FRAN_KLONEN=1` hämtar starten inte `main`.

Den lägsta och den prövade versionen av nono är 0.84.0 (research R44 punkt 2 och 3): en äldre
nono stoppar starten med ett fel innan sessionen startar, och en nyare ger en varning.
"""

import dataclasses
import os
import shutil
import subprocess
from collections.abc import Callable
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
echo "PATH=${PATH}" >>"${FALSK_LOGG}"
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
    shutil.copytree(
        ROT / "scripts", klonen / "scripts", ignore=shutil.ignore_patterns("__pycache__")
    )


def _skapa_worktreen(
    repo: Path, worktree: Path, hem: Path, origin: str = "https://github.com/exempel/repo.git"
) -> Path:
    """Ett repo med en commit och en adress till origin, och en worktree till det."""
    repo.mkdir(parents=True)
    _git(repo, hem, "init", "--quiet")
    _git(repo, hem, "remote", "add", "origin", origin)
    _git(repo, hem, "commit", "--quiet", "--allow-empty", "--message", "feat: start")
    _git(repo, hem, "worktree", "add", "--quiet", "-b", "gren", str(worktree))
    return worktree


@pytest.fixture
def starten(tmp_path: Path) -> Starten:
    hem = tmp_path / "hem"
    _skapa_hemmet(hem)
    bin_ = tmp_path / "bin"
    _skriv_programmet(bin_ / "nono", FALSK_NONO)
    _skriv_programmet(bin_ / "op", FALSK_OP)
    worktree = _skapa_worktreen(tmp_path / "repo", tmp_path / "worktree", hem)
    return Starten(hem=hem, worktree=worktree, bin=bin_, logg=tmp_path / "anrop.log")


def _vanliga_kataloger(starten: Starten) -> list[str]:
    """PATH i starten: de falska programmen, git och systemets kataloger."""
    git = Path(shutil.which("git") or "/usr/bin/git").parent
    return [str(starten.bin), str(git), "/usr/bin", "/bin"]


def _miljon(starten: Starten, nono_version: str, kataloger: list[str]) -> dict[str, str]:
    return {
        "PATH": ":".join(kataloger),
        "HOME": str(starten.hem),
        "DJPIGGVAR_AGENT_FRAN_KLONEN": "1",
        "DJPIGGVAR_TJANSTEKONTO_TOKEN": "falsk-token",
        "FALSK_NONO_VERSION": nono_version,
        "FALSK_LOGG": str(starten.logg),
        **GIT_MILJO,
    }


def _starta(
    starten: Starten, nono_version: str = LAGSTA, kataloger: list[str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["/bin/bash", str(STARTEN), "--tjanstekonto-ur-miljon", str(starten.worktree)],
        env=_miljon(starten, nono_version, kataloger or _vanliga_kataloger(starten)),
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


def _path_som_nono_fick(starten: Starten) -> list[str]:
    raderna = [anrop for anrop in _anropen(starten) if anrop.startswith("PATH=")]
    assert raderna, _anropen(starten)
    return raderna[-1].removeprefix("PATH=").split(":")


def _med_claude_kataloger(starten: Starten) -> list[str]:
    """Ägarens rm-skydd först i PATH, som i terminalen som startar sessionen, och en till
    katalog under `~/.claude/` mitt i."""
    claude = starten.hem / ".claude"
    vanliga = _vanliga_kataloger(starten)
    return [
        str(claude / "rm-guard" / "abc123"),
        *vanliga[:2],
        str(claude / "bin"),
        *vanliga[2:],
    ]


def test_nono_far_path_utan_katalogerna_under_claude_i_hemmet(starten: Starten) -> None:
    """T307: sandlådan nekar att köra ägarens rm-skydd i `~/.claude` (research R34)."""
    resultat = _starta(starten, kataloger=_med_claude_kataloger(starten))

    assert resultat.returncode == 0, resultat.stderr
    claude = f"{starten.hem}/.claude/"
    assert not [k for k in _path_som_nono_fick(starten) if k.startswith(claude)], _anropen(starten)


def test_nono_far_ovriga_kataloger_i_path_i_samma_ordning(starten: Starten) -> None:
    resultat = _starta(starten, kataloger=_med_claude_kataloger(starten))

    assert resultat.returncode == 0, resultat.stderr
    assert _path_som_nono_fick(starten) == _vanliga_kataloger(starten), _anropen(starten)


# Kontrollerna före start och skrivningen i sessionens katalog (T210, research R34, *En egen
# katalog per session, och starten skriver aldrig där en session kan skriva*). Kontrollerna
# görs av `scripts/agentstart.py`, som `agent/start.sh` anropar.

FALSK_AGENTSTART = """import sys
from pathlib import Path

with open(Path(__file__).with_name("agentstart-anrop.log"), "a", encoding="utf-8") as logg:
    logg.write("agentstart " + " ".join(sys.argv[1:]) + "\\n")
sys.exit(1)
"""


def _klonen(hem: Path) -> Path:
    return hem / ".local" / "share" / "dj-piggvar-agent" / "regler"


def _agentens_katalog(hem: Path) -> Path:
    """Katalogen där varje session får en egen katalog, som bara starten skriver i."""
    return hem / ".local" / "share" / "dj-piggvar-agent" / "hem"


def _sessionernas_gitconfig(hem: Path) -> list[Path]:
    sessionerna = hem / ".local" / "state" / "dj-piggvar-agent" / "sessioner"
    return sorted(sessionerna.glob("*/delat/gitconfig"))


def _stoppades(starten: Starten, resultat: subprocess.CompletedProcess[str]) -> bool:
    return resultat.returncode != 0 and not _sessionen_startade(starten)


def test_starten_anropar_agentstart_och_stannar_nar_det_fallerar(starten: Starten) -> None:
    skriptet = _klonen(starten.hem) / "scripts" / "agentstart.py"
    skriptet.write_text(FALSK_AGENTSTART, encoding="utf-8")

    resultat = _starta(starten)

    assert _stoppades(starten, resultat), resultat.stderr
    assert skriptet.with_name("agentstart-anrop.log").exists(), resultat.stderr


def _raderna_som_kor_agentstart() -> list[str]:
    raderna = STARTEN.read_text(encoding="utf-8").splitlines()
    return [rad for rad in raderna if "scripts/agentstart.py" in rad and "#" not in rad]


def test_starten_kor_agentstart_utan_pythonpath_och_anvandarens_paket() -> None:
    """T320: skriptet körs utanför sandlådan, så `-E -s` som i `agent/i_sandladan.sh`."""
    raderna = _raderna_som_kor_agentstart()

    assert raderna
    assert all("/usr/bin/python3 -E -s " in rad for rad in raderna), raderna


def _lank_till_agarens_katalog(starten: Starten) -> Path:
    agarens = starten.hem.parent / "agarens"
    agarens.mkdir()
    return agarens


def _lank_till_ingenting(starten: Starten) -> Path:
    return starten.hem.parent / "finns-inte"


@pytest.mark.parametrize("malet", [_lank_till_agarens_katalog, _lank_till_ingenting])
def test_agentens_katalog_som_lank_stoppar_starten_utan_att_skriva_genom_den(
    malet: Callable[[Starten], Path], starten: Starten
) -> None:
    """En länk där en katalog väntas: starten skapar inget genom länken (granskningen av #69)."""
    lankens_mal = malet(starten)
    katalogen = _agentens_katalog(starten.hem)
    katalogen.parent.mkdir(parents=True, exist_ok=True)
    katalogen.symlink_to(lankens_mal, target_is_directory=True)

    resultat = _starta(starten)

    assert _stoppades(starten, resultat), resultat.stderr
    assert not lankens_mal.exists() or not any(lankens_mal.iterdir()), resultat.stderr


def _hemmet_via_lank(starten: Starten) -> Path:
    """Samma hemkatalog genom en länk, så att HOME inte är en upplöst sökväg."""
    lanken = starten.hem.parent / "hem-via-lank"
    lanken.symlink_to(starten.hem, target_is_directory=True)
    return lanken


@pytest.mark.parametrize("via_lank", [False, True], ids=["hemmet", "hemmet-via-lank"])
def test_en_worktree_med_gits_data_i_agentens_katalog_stoppar_starten(
    via_lank: bool, starten: Starten
) -> None:
    """Agentens katalog löses upp som de andra sökvägarna innan de jämförs (T210)."""
    repo = _agentens_katalog(starten.hem) / "repo"
    worktree = _skapa_worktreen(repo, starten.hem.parent / "worktree-i-agentens", starten.hem)
    hem = _hemmet_via_lank(starten) if via_lank else starten.hem
    i_agentens = dataclasses.replace(starten, hem=hem, worktree=worktree)

    resultat = _starta(i_agentens)

    assert _stoppades(starten, resultat), resultat.stderr
    assert str(repo.resolve() / ".git") in resultat.stderr, resultat.stderr


def _huvudutcheckningen(starten: Starten) -> Starten:
    return dataclasses.replace(starten, worktree=starten.hem.parent / "repo")


def _ett_eget_repo_i_worktreen(starten: Starten) -> Starten:
    (starten.worktree / "underkatalog" / ".git").mkdir(parents=True)
    return starten


def _en_undermodul_i_worktreen(starten: Starten) -> Starten:
    objektet = "0123456789abcdef0123456789abcdef01234567"
    _git(
        starten.worktree,
        starten.hem,
        "update-index",
        "--add",
        "--cacheinfo",
        f"160000,{objektet},modul",
    )
    return starten


def _utan_safe_bare_repository(starten: Starten) -> Starten:
    (starten.hem / ".gitconfig").write_text("", encoding="utf-8")
    return starten


def _utan_installningar(starten: Starten) -> Starten:
    (starten.hem / ".config" / "dj-piggvar-agent" / "installningar").unlink()
    return starten


@pytest.mark.parametrize(
    "forberedelsen",
    [
        _huvudutcheckningen,
        _ett_eget_repo_i_worktreen,
        _en_undermodul_i_worktreen,
        _utan_safe_bare_repository,
        _utan_installningar,
    ],
)
def test_kontrollerna_fore_start_stoppar_sessionen(
    forberedelsen: Callable[[Starten], Starten], starten: Starten
) -> None:
    resultat = _starta(forberedelsen(starten))

    assert _stoppades(starten, resultat), resultat.stderr
    assert not any(_agentens_katalog(starten.hem).glob("djp-*")), resultat.stderr


def _starta_med_origin(starten: Starten, origin: str) -> str:
    """Startar med en worktree vars origin har adressen, och läser sessionens gitconfig."""
    tmp = starten.hem.parent
    worktree = _skapa_worktreen(tmp / "repo-origin", tmp / "worktree-origin", starten.hem, origin)
    resultat = _starta(dataclasses.replace(starten, worktree=worktree))
    assert resultat.returncode == 0, resultat.stderr
    [gitconfig] = _sessionernas_gitconfig(starten.hem)
    return gitconfig.read_text(encoding="utf-8")


def test_sessionens_gitconfig_har_appens_namn(starten: Starten) -> None:
    gitconfig = _starta_med_origin(starten, "https://github.com/exempel/repo.git")

    assert "name = dj-piggvar-agent[bot]" in gitconfig
    assert "insteadOf" not in gitconfig


def test_ett_anvandarnamn_i_origin_tas_bort_i_sessionens_gitconfig(starten: Starten) -> None:
    """Proxyn loggar då in som appen, inte som användaren i adressen."""
    gitconfig = _starta_med_origin(starten, "https://agare@github.com/exempel/repo.git")

    assert '[url "https://github.com/"]' in gitconfig
    assert "insteadOf = https://agare@github.com/" in gitconfig
