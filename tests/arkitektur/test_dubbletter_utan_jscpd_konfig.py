"""Dubbletterna går inte att gömma med jscpd:s konfigfiler eller `.gitignore` (T276, R42 punkt 3).

jscpd läser själv `.jscpd.json` och `.config/jscpd.json` och följer `.gitignore` i ett
git-repo. Ingen av filerna är skyddad, så en sådan fil i repots rot eller i projektet
(`--rot`) får inte ändra vilka dubbletter rapporten och grinden hittar (fynd i
förgranskningen av PR #143). Kommentarerna `jscpd:ignore` prövas inte här (T280).

Skripten körs med repots rot som arbetskatalog. Testerna som lägger en fil där tar bort den
efteråt, och fallerar i stället för att skriva över en fil som redan finns.
"""

import json
import subprocess
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import pytest

KorSkript = Callable[[str, Path], subprocess.CompletedProcess[str]]
LaggTillDubblett = Callable[[Path, str], tuple[str, str]]
Kontroll = Callable[[subprocess.CompletedProcess[str], tuple[str, str]], None]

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


PROJEKTETS_FILER = [
    pytest.param(Projektfil("python", ".jscpd.json", IGNORERA_SRC), id="jscpd.json"),
    pytest.param(Projektfil("python", ".config/jscpd.json", IGNORERA_SRC), id="config-jscpd.json"),
    pytest.param(Projektfil("python", ".gitignore", "src/**\n"), id="gitignore-src"),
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


KONTROLLER: dict[str, Kontroll] = {
    "arkitekturmatt": _rapporten_har_paret,
    "arkitekturgrind": _grinden_namnger_paret,
}


def _skriv(sokvag: Path, text: str) -> None:
    sokvag.parent.mkdir(parents=True, exist_ok=True)
    sokvag.write_text(text, encoding="utf-8")


def _gor_till_git_repo(projekt: Path) -> None:
    """jscpd följer `.gitignore` bara i ett git-repo, som repot är."""
    subprocess.run(["git", "init", "--quiet", str(projekt)], check=True, capture_output=True)


def _ta_bort_katalogen_om_den_ar_ny(katalog: Path, var_ny: bool) -> None:
    if var_ny:
        katalog.rmdir()


@contextmanager
def _tillfallig_fil_i_repots_rot(fil: str, text: str) -> Iterator[None]:
    """Lägger filen i repots rot under testet och tar bort den, och en ny katalog, efteråt."""
    sokvag = ROT / fil
    assert not sokvag.exists(), f"{fil} finns redan i repots rot, så testet kan inte pröva den"
    ny_katalog = not sokvag.parent.exists()
    _skriv(sokvag, text)
    try:
        yield
    finally:
        sokvag.unlink()
        _ta_bort_katalogen_om_den_ar_ny(sokvag.parent, ny_katalog)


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


@pytest.mark.parametrize("skript", sorted(KONTROLLER))
@pytest.mark.parametrize("fil", JSCPD_KONFIGFILER)
def test_en_jscpd_konfig_i_repots_rot_doljer_inga_dubbletter(
    fil: str, skript: str, projektet: Projektet
) -> None:
    filer = projektet.lagg_till_dubblett(projektet.katalog, "python")

    with _tillfallig_fil_i_repots_rot(fil, IGNORERA_SRC):
        resultat = projektet.kor_skript(skript, projektet.katalog)

    KONTROLLER[skript](resultat, filer)


@pytest.mark.parametrize("skript", sorted(KONTROLLER))
@pytest.mark.parametrize("projektfil", PROJEKTETS_FILER)
def test_en_jscpd_konfig_eller_gitignore_i_projektet_doljer_inga_dubbletter(
    projektfil: Projektfil, skript: str, projektet: Projektet
) -> None:
    _gor_till_git_repo(projektet.katalog)
    filer = projektet.lagg_till_dubblett(projektet.katalog, projektfil.sprak)
    _skriv(projektet.katalog / projektfil.fil, projektfil.text)

    resultat = projektet.kor_skript(skript, projektet.katalog)

    KONTROLLER[skript](resultat, filer)
