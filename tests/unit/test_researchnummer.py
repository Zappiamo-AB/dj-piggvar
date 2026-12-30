"""Research-numren är unika i hela repot (T328, research R37 punkt 4).

Varje beslut är en fil `specs/<spec>/research/R<nummer>-<namn>.md`, och numret får bara finnas
i en fil, i alla specar tillsammans. `scripts/uppgifter.py` får två kommandon:

    uv run python scripts/uppgifter.py kontrollera-research   # fallerar vid samma nummer
    uv run python scripts/uppgifter.py nasta-research         # skriver ut nästa lediga nummer

`kontrollera-research` läser `specs/*/research/` från repots rot, också när den körs från en
underkatalog, och fallerar när den inte hittar något beslut (T332). `nasta-research` räknar
med samma källor som `nasta`: `main`, arbetskopian, öppna PR:er och alla lokala worktrees.
Testet mot repots egna filer körs av `make check` (som ett enhetstest) och av `make check-dok`,
som testet för unika uppgifts-id.
"""

import os
import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
SKRIPT = ROT / "scripts" / "uppgifter.py"
MAKEFILE = ROT / "Makefile"

SPEC_001 = "specs/001-webbplats-pris-bokning/research"
SPEC_002 = "specs/002-arbetssatt/research"


def _kor(
    katalog: Path, *argument: str, miljo: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        (sys.executable, str(SKRIPT), *argument),
        cwd=katalog,
        env=miljo,
        capture_output=True,
        text=True,
        check=False,
    )


def _skriv(katalog: Path, fil: str, text: str = "# Beslut\n") -> None:
    sokvag = katalog / fil
    sokvag.parent.mkdir(parents=True, exist_ok=True)
    sokvag.write_text(text)


# --- Kontrollen ---------------------------------------------------------------------------
# Kontrollen utgår från repots rot (T332), så testerna kör den i ett git-repo under `tmp_path`.


def _miljo_utan_git() -> dict[str, str]:
    """Miljön utan GIT_-variabler, så att en hook som kör testerna inte pekar ut ett annat repo,
    och utan globala git-inställningar, som i sandlådan inte går att läsa (T354)."""
    miljo = {namn: varde for namn, varde in os.environ.items() if not namn.startswith("GIT_")}
    return miljo | {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def _git_repo(katalog: Path) -> Path:
    subprocess.run(
        ("git", "init", "--quiet", str(katalog)),
        env=_miljo_utan_git(),
        check=True,
        capture_output=True,
    )
    return katalog


def _kontrollera(katalog: Path) -> subprocess.CompletedProcess[str]:
    return _kor(katalog, "kontrollera-research", miljo=_miljo_utan_git())


SAMMA_NUMMER = [
    (f"{SPEC_001}/R47-snabbare-make-check.md", f"{SPEC_002}/R47-betrodd-text.md"),
    (f"{SPEC_002}/R47-snabbare-make-check.md", f"{SPEC_002}/R47-betrodd-text.md"),
]


@pytest.mark.parametrize(("forsta", "andra"), SAMMA_NUMMER, ids=["tva-specar", "samma-spec"])
def test_kontrollen_fallerar_och_namnger_filerna_nar_tva_beslut_har_samma_nummer(
    tmp_path: Path, forsta: str, andra: str
) -> None:
    rot = _git_repo(tmp_path)
    _skriv(rot, forsta)
    _skriv(rot, andra)

    svar = _kontrollera(rot)

    utskrift = svar.stdout + svar.stderr
    assert svar.returncode != 0, utskrift
    assert all(text in utskrift for text in ("R47", Path(forsta).name, Path(andra).name))


def test_kontrollen_godtar_olika_nummer_i_olika_specar(tmp_path: Path) -> None:
    rot = _git_repo(tmp_path)
    _skriv(rot, f"{SPEC_001}/R47-snabbare-make-check.md")
    _skriv(rot, f"{SPEC_002}/R48-betrodd-text.md")

    svar = _kontrollera(rot)

    assert svar.returncode == 0, svar.stdout + svar.stderr


def test_kontrollen_fran_en_underkatalog_laser_besluten_fran_repots_rot(tmp_path: Path) -> None:
    rot = _git_repo(tmp_path)
    _skriv(rot, f"{SPEC_001}/R47-snabbare-make-check.md")
    _skriv(rot, f"{SPEC_002}/R47-betrodd-text.md")
    underkatalog = rot / "scripts"
    underkatalog.mkdir()

    svar = _kontrollera(underkatalog)

    utskrift = svar.stdout + svar.stderr
    assert svar.returncode != 0, utskrift
    assert "R47-betrodd-text.md" in utskrift, utskrift


def test_kontrollen_fallerar_nar_den_inte_hittar_nagot_beslut(tmp_path: Path) -> None:
    rot = _git_repo(tmp_path)

    svar = _kontrollera(rot)

    assert svar.returncode != 0, svar.stdout + svar.stderr


def _antal_beslut(utskrift: str) -> int:
    """Antalet i raden "Research-numren är unika i <antal> beslut.", eller 0 utan raden."""
    traff = re.search(r"unika i (\d+) beslut", utskrift)
    return 0 if traff is None else int(traff.group(1))


@pytest.mark.parametrize("katalog", [ROT, ROT / "scripts"], ids=["roten", "scripts"])
def test_researchnummer_ar_unika_i_alla_specar(katalog: Path) -> None:
    """Två sessioner kan ta samma nummer utan textkonflikt. Testet körs på merge-resultatet."""
    svar = _kor(katalog, "kontrollera-research", miljo=_miljo_utan_git())

    assert svar.returncode == 0, svar.stdout + svar.stderr
    assert _antal_beslut(svar.stdout) > 0, svar.stdout


def _check_dok_recept() -> str:
    """Kommandoraderna under målet `check-dok` i Makefile."""
    rader = MAKEFILE.read_text(encoding="utf-8").split("\ncheck-dok:", 1)[1].splitlines()[1:]
    return "\n".join(rader[: _receptets_langd(rader)])


def _receptets_langd(rader: list[str]) -> int:
    """Antalet rader i receptet: de som börjar med tab, fram till första som inte gör det."""
    langd = 0
    while langd < len(rader) and rader[langd].startswith("\t"):
        langd += 1
    return langd


def test_check_dok_kor_kontrollen_av_researchnummer() -> None:
    recept = _check_dok_recept()

    kor_kontrollen = (
        "test_researchnummer.py::test_researchnummer_ar_unika_i_alla_specar" in recept
        or "uppgifter.py kontrollera-research" in recept
    )
    assert kor_kontrollen, recept


# --- Nästa lediga nummer ------------------------------------------------------------------
# Testerna kör skriptet i ett riktigt git-repo under `tmp_path`, med en egen `origin` och ett
# falskt `gh` först i PATH, som testerna av `nasta` i `test_uppgifter.py`.

R50_I_SPEC_001 = f"{SPEC_001}/R50-tillval-i-fri-text.md"
R49_I_SPEC_002 = f"{SPEC_002}/R49-andrade-skarmbilder.md"
R52_I_SPEC_002 = f"{SPEC_002}/R52-nytt-beslut.md"

FALSKT_GH = """#!/bin/sh
case "$1 $2" in
  "pr list") cat "$FALSKT_GH_KATALOG/pr-lista.json" ;;
  "pr diff") cat "$FALSKT_GH_KATALOG/pr-$3.diff" ;;
esac
"""


@dataclass(frozen=True)
class Repo:
    """En klon av `origin` med beslut i båda specarna på `main`, och miljön för skriptet."""

    rot: Path
    origin: Path
    gh: Path
    miljo: dict[str, str]


def _miljo_med_falskt_gh(katalog: Path) -> dict[str, str]:
    """Miljön för git och skriptet: utan globala git-inställningar, med ett `gh` utan nät."""
    katalog.mkdir()
    gh = katalog / "gh"
    gh.write_text(FALSKT_GH)
    gh.chmod(0o755)
    (katalog / "pr-lista.json").write_text("[]")
    miljo = {namn: varde for namn, varde in os.environ.items() if not namn.startswith("GIT_")}
    return miljo | {
        "PATH": f"{katalog}{os.pathsep}{os.environ['PATH']}",
        "FALSKT_GH_KATALOG": str(katalog),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.se",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.se",
    }


def _git(katalog: Path, miljo: dict[str, str], *argument: str) -> None:
    subprocess.run(
        ("git", "-C", str(katalog), *argument), env=miljo, check=True, capture_output=True
    )


def _committa_och_pusha(katalog: Path, miljo: dict[str, str], meddelande: str) -> None:
    _git(katalog, miljo, "add", "-A")
    _git(katalog, miljo, "commit", "--quiet", "-m", meddelande)
    _git(katalog, miljo, "push", "--quiet", "origin", "main")


@pytest.fixture
def repo(tmp_path: Path) -> Repo:
    miljo = _miljo_med_falskt_gh(tmp_path / "falskt-gh")
    origin, rot = tmp_path / "origin.git", tmp_path / "klon"
    _git(tmp_path, miljo, "init", "--quiet", "--bare", "-b", "main", str(origin))
    _git(tmp_path, miljo, "clone", "--quiet", str(origin), str(rot))
    _git(rot, miljo, "checkout", "--quiet", "-b", "main")
    _skriv(rot, R50_I_SPEC_001)
    _skriv(rot, R49_I_SPEC_002)
    _committa_och_pusha(rot, miljo, "Beslut i två specar")
    return Repo(rot=rot, origin=origin, gh=tmp_path / "falskt-gh", miljo=miljo)


def _nasta_research(repo: Repo) -> subprocess.CompletedProcess[str]:
    return _kor(repo.rot, "nasta-research", miljo=repo.miljo)


def test_nasta_research_ar_ett_efter_det_hogsta_i_alla_specar(repo: Repo) -> None:
    svar = _nasta_research(repo)

    assert (svar.stdout.strip(), svar.returncode) == ("R51", 0), svar.stderr


def _r52_i_en_oppen_pr(repo: Repo) -> None:
    diff = "\n".join(
        [
            f"diff --git a/{R52_I_SPEC_002} b/{R52_I_SPEC_002}",
            "new file mode 100644",
            "--- /dev/null",
            f"+++ b/{R52_I_SPEC_002}",
            "@@ -0,0 +1 @@",
            "+# Beslut",
            "",
        ]
    )
    (repo.gh / "pr-lista.json").write_text('[{"number": 7}]')
    (repo.gh / "pr-7.diff").write_text(diff)


def _r52_pa_main(repo: Repo) -> None:
    """En annan session har pushat R52 till `main`. Klonen har inte hämtat den."""
    annan = repo.rot.parent / "annan-klon"
    _git(repo.rot.parent, repo.miljo, "clone", "--quiet", str(repo.origin), str(annan))
    _skriv(annan, R52_I_SPEC_002)
    _committa_och_pusha(annan, repo.miljo, "R52")


def _r52_i_en_annan_worktree(repo: Repo) -> None:
    """En annan worktree har lagt till R52 utan att committa."""
    annan = repo.rot.parent / "annan-worktree"
    _git(repo.rot, repo.miljo, "worktree", "add", "--quiet", "-b", "annan", str(annan))
    _skriv(annan, R52_I_SPEC_002)


# Git citerar sökvägar med å, ä och ö, både i `ls-tree` och i en diff (T416, issue #168).
R52_MED_A_A_O = f"{SPEC_002}/R52-nytt-beslut-på-två-språk-för-gäster.md"


def _r52_med_a_a_o_pa_main(repo: Repo) -> None:
    annan = repo.rot.parent / "annan-klon"
    _git(repo.rot.parent, repo.miljo, "clone", "--quiet", str(repo.origin), str(annan))
    _skriv(annan, R52_MED_A_A_O)
    _committa_och_pusha(annan, repo.miljo, "R52")


def _r52_med_a_a_o_i_en_oppen_pr(repo: Repo) -> None:
    """Diffen kommer från git i en egen klon, så att sökvägen är citerad som i en riktig PR."""
    annan = repo.rot.parent / "annan-klon"
    _git(repo.rot.parent, repo.miljo, "clone", "--quiet", str(repo.origin), str(annan))
    _skriv(annan, R52_MED_A_A_O)
    _git(annan, repo.miljo, "add", "-A")
    _git(annan, repo.miljo, "diff", "--cached", f"--output={repo.gh / 'pr-7.diff'}")
    (repo.gh / "pr-lista.json").write_text('[{"number": 7}]')


def _r52_genom_omdopning_i_en_oppen_pr(repo: Repo) -> None:
    """PR:en döper om R50 till R52 utan att ändra innehållet, så diffen har inga `+++`-rader."""
    annan = repo.rot.parent / "annan-klon"
    _git(repo.rot.parent, repo.miljo, "clone", "--quiet", str(repo.origin), str(annan))
    _git(annan, repo.miljo, "mv", R50_I_SPEC_001, R52_I_SPEC_002)
    _git(annan, repo.miljo, "diff", "--cached", f"--output={repo.gh / 'pr-7.diff'}")
    (repo.gh / "pr-lista.json").write_text('[{"number": 7}]')


def _r52_i_arbetskopian(repo: Repo) -> None:
    _skriv(repo.rot, R52_I_SPEC_002)


@pytest.mark.parametrize(
    "lagg_till_r52",
    [
        _r52_i_en_oppen_pr,
        _r52_pa_main,
        _r52_i_en_annan_worktree,
        _r52_i_arbetskopian,
        _r52_med_a_a_o_pa_main,
        _r52_med_a_a_o_i_en_oppen_pr,
        _r52_genom_omdopning_i_en_oppen_pr,
    ],
    ids=lambda kalla: kalla.__name__.removeprefix("_r52_"),
)
def test_nasta_research_raknar_med_nummer_som_redan_ar_tagna(
    repo: Repo, lagg_till_r52: Callable[[Repo], None]
) -> None:
    lagg_till_r52(repo)

    svar = _nasta_research(repo)

    assert (svar.stdout.strip(), svar.returncode) == ("R53", 0), svar.stderr
