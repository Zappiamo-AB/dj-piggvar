"""Dubbletter som jscpd hoppar över märks ändå i grinden (T280, T283, spec 002 US4 scenario 6).

- Kommentarerna `jscpd:ignore-start` och `jscpd:ignore-end` får jscpd att hoppa över ett
  block. Under `src/` och `frontend/src/` ger de ett fynd i `make arkitekturgrind`, så att en
  dubblett inte kan döljas i koden (T280, förgranskningen av PR #143).
- jscpd 5.4.4 hoppar över filer större än `--max-size` (standard 1mb) med bara en varning på
  stderr, och returkoden är 0. En dubblett i en så stor fil ska ändå bli ett fynd (T283,
  agentgranskningen av PR #143). `--max-lines` har ingen standardgräns i 5.4.4 (prövat med
  24 014 rader), så fallet med många rader är ett skydd.
"""

import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

KorSkript = Callable[[str, Path], subprocess.CompletedProcess[str]]
LaggTillDubblett = Callable[[Path, str], tuple[str, str]]
# En ändring av en fil med dubbletten: filens text och sökväg ger den nya texten.
Andring = Callable[[str, Path], str]

# Kommentarerna som jscpd läser, per filändelse.
KOMMENTAR = {".py": "#", ".ts": "//"}


def _utskriften(resultat: subprocess.CompletedProcess[str]) -> str:
    return resultat.stdout + resultat.stderr


def _rader_med(resultat: subprocess.CompletedProcess[str], *orden: str) -> list[str]:
    """Raderna i grindens utskrift som har alla orden, utan hänsyn till stora bokstäver."""
    rader = _utskriften(resultat).splitlines()
    return [rad for rad in rader if all(ordet.lower() in rad.lower() for ordet in orden)]


@dataclass(frozen=True)
class Projektet:
    """Kopian av paketfixturen och verktygen från `conftest.py` för att ändra och köra den."""

    katalog: Path
    kor_skript: KorSkript
    lagg_till_dubblett: LaggTillDubblett

    def kor_grinden_med_dubbletten(
        self, sprak: str, andring: Andring
    ) -> tuple[subprocess.CompletedProcess[str], tuple[str, str]]:
        """Lägger dubbletten i två filer, ändrar båda och kör grinden. Svarar med filerna."""
        filer = self.lagg_till_dubblett(self.katalog, sprak)
        for fil in filer:
            sokvag = self.katalog / fil
            sokvag.write_text(andring(sokvag.read_text(encoding="utf-8"), sokvag), encoding="utf-8")
        return self.kor_skript("arkitekturgrind", self.katalog), filer


@pytest.fixture
def projektet(
    kor_skript: KorSkript, lagg_till_dubblett: LaggTillDubblett, matprojekt: Path
) -> Projektet:
    return Projektet(matprojekt, kor_skript, lagg_till_dubblett)


def _omge_med_ignore(text: str, fil: Path) -> str:
    """Blocket mellan `jscpd:ignore-start` och `jscpd:ignore-end`."""
    tecken = KOMMENTAR[fil.suffix]
    return f"{tecken} jscpd:ignore-start\n{text}{tecken} jscpd:ignore-end\n"


def _namnger_ignore_i_varje_fil(
    resultat: subprocess.CompletedProcess[str], filer: tuple[str, str]
) -> bool:
    return all(_rader_med(resultat, "jscpd:ignore", fil) for fil in filer)


@pytest.mark.parametrize("sprak", ["python", "typescript"])
def test_jscpd_ignore_kring_en_dubblett_ar_ett_fynd_som_namnger_filen(
    sprak: str, projektet: Projektet
) -> None:
    resultat, filer = projektet.kor_grinden_med_dubbletten(sprak, _omge_med_ignore)

    assert resultat.returncode != 0, _utskriften(resultat)
    assert _namnger_ignore_i_varje_fil(resultat, filer), _utskriften(resultat)


def _over_en_megabyte(text: str, fil: Path) -> str:
    """En docstring före blocket gör filen större än jscpd:s standard för `--max-size` (1mb)."""
    return f'"""Fyllnad i {fil.stem}: {"fyllnad " * 150_000}"""\n\n{text}'


def _manga_rader(text: str, fil: Path) -> str:
    """20 000 rader före blocket, med olika namn i varje fil, så att de inte är dubbletter."""
    rader = "".join(f"{fil.stem}_{index} = {index}\n" for index in range(20_000))
    return f"{rader}\n{text}"


@pytest.mark.parametrize(
    "andring", [_over_en_megabyte, _manga_rader], ids=["over-max-size", "manga-rader"]
)
@pytest.mark.scenario("002", "us4_s6")
def test_us4_s6_en_dubblett_i_en_stor_fil_ar_ett_fynd(
    andring: Andring, projektet: Projektet
) -> None:
    resultat, filer = projektet.kor_grinden_med_dubbletten("python", andring)

    assert resultat.returncode != 0, _utskriften(resultat)
    assert _rader_med(resultat, "dubblett", *filer), _utskriften(resultat)
