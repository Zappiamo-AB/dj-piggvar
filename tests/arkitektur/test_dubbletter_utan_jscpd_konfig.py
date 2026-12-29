"""Dubbletterna går inte att gömma med jscpd:s konfigfiler eller `.gitignore` (T276, R42 punkt 3).

jscpd läser själv `.jscpd.json` och `.config/jscpd.json` och följer `.gitignore` i ett
git-repo. Ingen av filerna är skyddad, så en sådan fil i repots rot eller i projektet
(`--rot`) får inte ändra vilka dubbletter rapporten och grinden hittar (fynd i
förgranskningen av PR #143). Grinden räknar fram dubbletterna med samma funktion som rapporten,
så varje fil prövas mot rapporten och bara en mot grinden (T398, R60 punkt 5).
Kommentarerna `jscpd:ignore` prövas inte här (T280).

Skripten läser repots rot ur sin egen sökväg och körs med den som arbetskatalog. Testerna
som prövar en fil i repots rot kör därför en kopia av `scripts/` i en egen katalog, med
repots `node_modules`, och lägger filen i kopians rot. Repots rot ändras aldrig, så testerna
kan köras parallellt (T324, research R47 punkt 1).
"""

import json
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

KorSkript = Callable[[str, Path], subprocess.CompletedProcess[str]]
LaggTillDubblett = Callable[[Path, str], tuple[str, str]]

ROT = Path(__file__).resolve().parents[2]

# En konfig som säger åt jscpd att hoppa över allt under en katalog som heter src.
IGNORERA_SRC = json.dumps({"ignore": ["**/src/**"]})

JSCPD_KONFIGFILER = [".jscpd.json", ".config/jscpd.json"]


@dataclass(frozen=True)
class Projektfil:
    """En fil i projektet som försöker dölja en dubblett på språket `sprak`."""

    sprak: str
    fil: str
    text: str


GITIGNORE_FOR_SRC = Projektfil("python", ".gitignore", "src/**\n")

PROJEKTETS_FILER = [
    pytest.param(Projektfil("python", ".jscpd.json", IGNORERA_SRC), id="jscpd.json"),
    pytest.param(Projektfil("python", ".config/jscpd.json", IGNORERA_SRC), id="config-jscpd.json"),
    pytest.param(GITIGNORE_FOR_SRC, id="gitignore-src"),
    pytest.param(Projektfil("python", "src/.gitignore", "*\n"), id="gitignore-i-src"),
    pytest.param(
        Projektfil("typescript", ".gitignore", "frontend/src/**\n"), id="gitignore-frontend"
    ),
    pytest.param(
        Projektfil("typescript", "frontend/src/.gitignore", "*\n"), id="gitignore-i-frontend"
    ),
]


def _utskriften(resultat: subprocess.CompletedProcess[str]) -> str:
    return resultat.stdout + resultat.stderr


def _rapporten_har_paret(
    resultat: subprocess.CompletedProcess[str], filer: tuple[str, str]
) -> None:
    assert resultat.returncode == 0, _utskriften(resultat)
    par = [
        (sorted(p["filer"]), p["antal_block"])
        for p in json.loads(resultat.stdout)["dubbletter"]["par"]
    ]
    assert par == [(sorted(filer), 1)]


def _grinden_namnger_paret(
    resultat: subprocess.CompletedProcess[str], filer: tuple[str, str]
) -> None:
    rader = _utskriften(resultat).splitlines()
    fynden = [
        rad for rad in rader if "dubblett" in rad.lower() and all(fil in rad for fil in filer)
    ]
    assert resultat.returncode != 0, _utskriften(resultat)
    assert fynden, _utskriften(resultat)


def _skriv(sokvag: Path, text: str) -> None:
    sokvag.parent.mkdir(parents=True, exist_ok=True)
    sokvag.write_text(text, encoding="utf-8")


def _gor_till_git_repo(projekt: Path) -> None:
    """jscpd följer `.gitignore` bara i ett git-repo, som repot är."""
    subprocess.run(["git", "init", "--quiet", str(projekt)], check=True, capture_output=True)


def _kopia_av_repots_rot(katalog: Path) -> Path:
    """En egen rot med en kopia av `scripts/` och en länk till repots `node_modules`."""
    kopia = katalog / "repot"
    shutil.copytree(
        ROT / "scripts", kopia / "scripts", ignore=shutil.ignore_patterns("__pycache__")
    )
    (kopia / "node_modules").symlink_to(ROT / "node_modules", target_is_directory=True)
    return kopia


def _mat_fran_kopian(kopia: Path, projekt: Path) -> subprocess.CompletedProcess[str]:
    """Kör kopians `scripts/arkitekturmatt.py` mot projektet, med kopian som arbetskatalog."""
    return subprocess.run(
        [
            sys.executable,
            str(kopia / "scripts" / "arkitekturmatt.py"),
            "--rot",
            str(projekt),
            "--paket",
            "matpaket",
        ],
        cwd=kopia,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )


@dataclass(frozen=True)
class Projektet:
    """Kopian av paketfixturen och verktygen från `conftest.py` för att ändra och köra den."""

    katalog: Path
    kor_skript: KorSkript
    lagg_till_dubblett: LaggTillDubblett


@pytest.fixture
def projektet(
    kor_skript: KorSkript, lagg_till_dubblett: LaggTillDubblett, matprojekt: Path
) -> Projektet:
    return Projektet(matprojekt, kor_skript, lagg_till_dubblett)


def _kor_med_projektfilen(
    skript: str, projektfil: Projektfil, projektet: Projektet
) -> tuple[subprocess.CompletedProcess[str], tuple[str, str]]:
    """Lägger en dubblett och projektfilen i projektet, och svarar med körningen och filparet."""
    _gor_till_git_repo(projektet.katalog)
    filer = projektet.lagg_till_dubblett(projektet.katalog, projektfil.sprak)
    _skriv(projektet.katalog / projektfil.fil, projektfil.text)
    return projektet.kor_skript(skript, projektet.katalog), filer


@pytest.mark.parametrize("fil", JSCPD_KONFIGFILER)
def test_en_jscpd_konfig_i_repots_rot_doljer_inga_dubbletter(
    fil: str, projektet: Projektet, tmp_path: Path
) -> None:
    kopia = _kopia_av_repots_rot(tmp_path)
    filer = projektet.lagg_till_dubblett(projektet.katalog, "python")
    _skriv(kopia / fil, IGNORERA_SRC)

    resultat = _mat_fran_kopian(kopia, projektet.katalog)

    _rapporten_har_paret(resultat, filer)


@pytest.mark.parametrize("projektfil", PROJEKTETS_FILER)
def test_en_jscpd_konfig_eller_gitignore_i_projektet_doljer_inga_dubbletter(
    projektfil: Projektfil, projektet: Projektet
) -> None:
    resultat, filer = _kor_med_projektfilen("arkitekturmatt", projektfil, projektet)

    _rapporten_har_paret(resultat, filer)


def test_grinden_namnger_dubbletten_trots_gitignore_i_projektet(projektet: Projektet) -> None:
    resultat, filer = _kor_med_projektfilen("arkitekturgrind", GITIGNORE_FOR_SRC, projektet)

    _grinden_namnger_paret(resultat, filer)
