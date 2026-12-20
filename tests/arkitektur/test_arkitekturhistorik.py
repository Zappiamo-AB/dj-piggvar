"""Historiken i arkitekturmåtten och grinden (T274, spec 002 US4 scenario 3 och 4).

Besluten står i research R42 punkt 4 och 13. Paketfixturen i `conftest.py` är ett git-repo
med fixturen i en första commit. Testerna gör egna commits i repot och kör
`scripts/arkitekturmatt.py` och `scripts/arkitekturgrind.py` mot det. Historiken står i
rapportens del `historik`, med samma form i baslinjen:

- `fonster`, `min_commits_par` och `min_commits_testfil`: trösklarna, som läses ur baslinjen
  och är 200, 5 och 20 i fixturens baslinje (R42 punkt 4),
- `andringsfrekvens`: antalet commits per fil, med sökvägen relativt projektet,
- `par`: filerna i olika kontexter som har ändrats i samma commit, med `filer` (sorterade) och
  `antal_commits`,
- `ofta_andrade_testfiler`: testfilerna med `fil` och `antal_commits`.

Avbockningarna (meddelanden som börjar med `chore(tasks)`) räknas inte, och inte heller
kompositionsroten `ingangar` i paren. Grinden fallerar bara på ett nytt par.

Grenens commits som inte finns på `main` (`origin/main..HEAD`) räknas som en enda commit,
som efter squash-mergen. Fixturens repo saknar `origin/main`, så där räknas varje commit för
sig. Testerna för grenen sätter `origin/main` själva (R42 punkt 13, ägarens beslut 2026-12-20).
"""

import json
import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

KorSkript = Callable[[str, Path], subprocess.CompletedProcess[str]]
KorGit = Callable[..., str]

BASLINJEN = "config/arkitektur-baslinje.json"

# Nya filer i två kontexter, så att alla commits som rör dem görs av testet.
KASSA = "src/matpaket/kassa/rabatt.py"
LAGER = "src/matpaket/lager/reserv.py"
KASSA_ANDRA = "src/matpaket/kassa/moms.py"
INGANGAR = "src/matpaket/ingangar/rabatt.py"
TESTFILEN = "tests/unit/test_kassa.py"

PAR_OVER_TROSKELN = 5  # minst 5 gemensamma commits (R42 punkt 4)
PAR_UNDER_TROSKELN = 4
# Minst så många commits som tröskeln (spec 002 US4 scenario 4), som är 20 (R42 punkt 4).
TESTFIL_PA_TROSKELN = 20
TESTFIL_UNDER_TROSKELN = 19


@dataclass(frozen=True)
class Repot:
    """Kopian av paketfixturen som git-repo, och verktygen för att ändra och mäta den."""

    katalog: Path
    kor_git: KorGit
    kor_skript: KorSkript

    def andra(self, filer: list[str], antal: int, meddelande: str = "feat: ändring") -> None:
        """Gör `antal` commits som var och en ändrar alla filerna."""
        for nummer in range(antal):
            self._committa(filer, f"{meddelande} {nummer}")

    def _committa(self, filer: list[str], meddelande: str) -> None:
        for fil in filer:
            _lagg_till_rad(self.katalog / fil, f"# {meddelande}\n")
        self.kor_git(self.katalog, "add", "--all")
        self.kor_git(self.katalog, "commit", "--quiet", "--message", meddelande)

    def satt_main_hit(self) -> None:
        """Pekar `origin/main` på HEAD, så att commitarna hittills finns på `main`."""
        self.kor_git(self.katalog, "update-ref", "refs/remotes/origin/main", "HEAD")

    def historiken(self) -> dict[str, Any]:
        resultat = self.kor_skript("arkitekturmatt", self.katalog)
        assert resultat.returncode == 0, _utskriften(resultat)
        historik: dict[str, Any] = json.loads(resultat.stdout)["historik"]
        return historik

    def grinden(self) -> subprocess.CompletedProcess[str]:
        return self.kor_skript("arkitekturgrind", self.katalog)

    def andra_baslinjen(self, del_: str, varden: dict[str, Any]) -> None:
        """Ändrar värdena i en del av baslinjen, utan att committa."""
        fil = self.katalog / BASLINJEN
        baslinjen = json.loads(fil.read_text(encoding="utf-8"))
        baslinjen[del_] |= varden
        fil.write_text(json.dumps(baslinjen, indent=2), encoding="utf-8")


@pytest.fixture
def repot(matprojekt: Path, kor_git: KorGit, kor_skript: KorSkript) -> Repot:
    return Repot(matprojekt, kor_git, kor_skript)


def _lagg_till_rad(sokvag: Path, rad: str) -> None:
    sokvag.parent.mkdir(parents=True, exist_ok=True)
    with sokvag.open("a", encoding="utf-8") as fil:
        fil.write(rad)


def _utskriften(resultat: subprocess.CompletedProcess[str]) -> str:
    return resultat.stdout + resultat.stderr


def _fynd_med_paret_och_antalet(
    resultat: subprocess.CompletedProcess[str], filer: list[str], antal: int
) -> list[str]:
    """Raderna i grindens utskrift som namnger båda filerna och antalet gemensamma commits."""
    rader = _utskriften(resultat).splitlines()
    return [
        rad for rad in rader if all(fil in rad for fil in filer) and re.search(rf"\b{antal}\b", rad)
    ]


def _par(filer: list[str], antal: int) -> dict[str, Any]:
    return {"filer": sorted(filer), "antal_commits": antal}


def _grund_klon(repot: Repot, katalog: Path) -> Path:
    """En klon med bara den senaste commiten, som i CI utan `fetch-depth: 0`."""
    klonen = katalog / "grund"
    adress = repot.katalog.resolve().as_uri()
    repot.kor_git(katalog, "clone", "--quiet", "--depth", "1", adress, str(klonen))
    return klonen


# --- Paren -------------------------------------------------------------------


@pytest.mark.scenario("002", "us4_s3")
def test_us4_s3_nytt_par_i_olika_kontexter_fallerar_och_namnger_filerna_och_antalet(
    repot: Repot,
) -> None:
    repot.andra([KASSA, LAGER], PAR_OVER_TROSKELN)

    resultat = repot.grinden()

    assert resultat.returncode != 0, _utskriften(resultat)
    assert _fynd_med_paret_och_antalet(resultat, [KASSA, LAGER], PAR_OVER_TROSKELN), _utskriften(
        resultat
    )


@pytest.mark.scenario("002", "us4_s3")
def test_us4_s3_rapporten_har_paret_med_antalet_gemensamma_commits(repot: Repot) -> None:
    repot.andra([KASSA, LAGER], PAR_OVER_TROSKELN)

    assert repot.historiken()["par"] == [_par([KASSA, LAGER], PAR_OVER_TROSKELN)]


def test_ett_par_under_troskeln_ar_ingen_forsamring(repot: Repot) -> None:
    repot.andra([KASSA, LAGER], PAR_UNDER_TROSKELN)

    resultat = repot.grinden()

    assert resultat.returncode == 0, _utskriften(resultat)
    assert repot.historiken()["par"] == []


def test_ett_par_som_finns_i_baslinjen_ar_ingen_forsamring(repot: Repot) -> None:
    repot.andra([KASSA, LAGER], PAR_OVER_TROSKELN)
    repot.andra_baslinjen("historik", {"par": [_par([KASSA, LAGER], PAR_OVER_TROSKELN)]})

    resultat = repot.grinden()

    assert resultat.returncode == 0, _utskriften(resultat)
    assert repot.historiken()["par"] == [_par([KASSA, LAGER], PAR_OVER_TROSKELN)]


def test_avbockningarna_raknas_inte_i_paren(repot: Repot) -> None:
    repot.andra([KASSA, LAGER], PAR_OVER_TROSKELN, meddelande="chore(tasks): bocka av T999")

    resultat = repot.grinden()

    assert resultat.returncode == 0, _utskriften(resultat)
    assert repot.historiken()["par"] == []


@pytest.mark.parametrize(
    ("annan_fil", "fall"),
    [(INGANGAR, "kompositionsroten"), (KASSA_ANDRA, "samma kontext")],
    ids=["ingangar", "samma-kontext"],
)
def test_filer_som_inte_ar_i_olika_kontexter_ar_inget_par(
    annan_fil: str, fall: str, repot: Repot
) -> None:
    repot.andra([KASSA, annan_fil], PAR_OVER_TROSKELN)

    resultat = repot.grinden()

    assert resultat.returncode == 0, f"{fall}: {_utskriften(resultat)}"
    assert repot.historiken()["par"] == [], fall


# --- Testfilerna och ändringsfrekvensen -------------------------------------


@pytest.mark.scenario("002", "us4_s4")
def test_us4_s4_ofta_andrad_testfil_listas_med_antalet_commits(repot: Repot) -> None:
    repot.andra([TESTFILEN], TESTFIL_PA_TROSKELN)

    testfilerna = repot.historiken()["ofta_andrade_testfiler"]

    assert testfilerna == [{"fil": TESTFILEN, "antal_commits": TESTFIL_PA_TROSKELN}]


def test_ofta_andrad_testfil_faller_inte_grinden(repot: Repot) -> None:
    repot.andra([TESTFILEN], TESTFIL_PA_TROSKELN)

    resultat = repot.grinden()

    assert resultat.returncode == 0, _utskriften(resultat)
    assert repot.historiken()["ofta_andrade_testfiler"], "testfilen står i rapporten"


def test_testfil_under_troskeln_listas_inte(repot: Repot) -> None:
    repot.andra([TESTFILEN], TESTFIL_UNDER_TROSKELN)

    assert repot.historiken()["ofta_andrade_testfiler"] == []


@pytest.mark.parametrize(
    ("meddelande", "antal"),
    [("chore(tasks): bocka av T999", 3), ("chore(deps): uppdatera", 5)],
    ids=["avbockning", "annan-chore"],
)
def test_andringsfrekvensen_raknar_commits_per_fil_utan_avbockningarna(
    meddelande: str, antal: int, repot: Repot
) -> None:
    repot.andra([KASSA], 3)
    repot.andra([KASSA], 2, meddelande=meddelande)

    assert repot.historiken()["andringsfrekvens"][KASSA] == antal


# --- Trösklarna och fönstret -------------------------------------------------


def test_troskarna_for_historiken_las_ur_baslinjen(repot: Repot) -> None:
    repot.andra([KASSA, LAGER], 2)
    repot.andra([TESTFILEN], 4)
    repot.andra_baslinjen("historik", {"min_commits_par": 2, "min_commits_testfil": 3})

    historiken = repot.historiken()

    assert historiken["par"] == [_par([KASSA, LAGER], 2)]
    assert historiken["ofta_andrade_testfiler"] == [{"fil": TESTFILEN, "antal_commits": 4}]
    assert (historiken["min_commits_par"], historiken["min_commits_testfil"]) == (2, 3)


def test_fonstret_las_ur_baslinjen(repot: Repot) -> None:
    repot.andra([KASSA], 5)
    repot.andra_baslinjen("historik", {"fonster": 3})

    historiken = repot.historiken()

    assert historiken["andringsfrekvens"][KASSA] == 3
    assert historiken["fonster"] == 3


def test_farre_commits_an_fonstret_ger_matt_pa_de_commits_som_finns(repot: Repot) -> None:
    befintlig = "src/matpaket/kassa/berakna.py"
    repot.andra([befintlig], 2)

    historiken = repot.historiken()

    assert historiken["fonster"] == 200
    assert historiken["andringsfrekvens"][befintlig] == 3


# --- Grenens commits mot origin/main --------------------------------------------


def test_grenens_commits_ar_en_commit_och_ger_inget_par(repot: Repot) -> None:
    repot.satt_main_hit()
    repot.andra([KASSA, LAGER], PAR_OVER_TROSKELN)

    resultat = repot.grinden()

    assert resultat.returncode == 0, _utskriften(resultat)
    assert repot.historiken()["par"] == []


def test_commits_som_finns_pa_main_raknas_var_for_sig(repot: Repot) -> None:
    repot.andra([KASSA, LAGER], PAR_OVER_TROSKELN)
    repot.satt_main_hit()

    resultat = repot.grinden()

    assert resultat.returncode != 0, _utskriften(resultat)
    assert repot.historiken()["par"] == [_par([KASSA, LAGER], PAR_OVER_TROSKELN)]


def test_grenens_commits_laggs_till_main_som_en_commit(repot: Repot) -> None:
    repot.andra([KASSA, LAGER], PAR_UNDER_TROSKELN)
    repot.satt_main_hit()
    repot.andra([KASSA, LAGER], PAR_OVER_TROSKELN)

    historiken = repot.historiken()

    assert historiken["par"] == [_par([KASSA, LAGER], PAR_UNDER_TROSKELN + 1)]
    assert historiken["andringsfrekvens"][KASSA] == PAR_UNDER_TROSKELN + 1


def test_grenens_commits_ar_en_commit_i_andringsfrekvensen(repot: Repot) -> None:
    repot.satt_main_hit()
    repot.andra([KASSA], 3)

    assert repot.historiken()["andringsfrekvens"][KASSA] == 1


def test_en_avbockning_pa_grenen_raknas_inte_i_grenens_commit(repot: Repot) -> None:
    repot.andra([KASSA, LAGER], PAR_UNDER_TROSKELN)
    repot.satt_main_hit()
    repot.andra([KASSA], 2)
    repot.andra([LAGER], 1, meddelande="chore(tasks): bocka av T999")

    historiken = repot.historiken()

    assert historiken["par"] == []
    assert historiken["andringsfrekvens"][KASSA] == PAR_UNDER_TROSKELN + 1
    assert historiken["andringsfrekvens"][LAGER] == PAR_UNDER_TROSKELN


@pytest.mark.parametrize("skript", ["arkitekturmatt", "arkitekturgrind"])
def test_en_grund_klon_ger_ett_tydligt_fel(skript: str, repot: Repot, tmp_path: Path) -> None:
    repot.andra([KASSA], 2)
    klonen = _grund_klon(repot, tmp_path)

    resultat = repot.kor_skript(skript, klonen)

    assert resultat.returncode != 0, _utskriften(resultat)
    assert "grund" in _utskriften(resultat).lower(), _utskriften(resultat)
    assert "Traceback" not in _utskriften(resultat)


@pytest.mark.scenario("002", "us4_s8")
def test_us4_s8_samma_commit_ger_samma_historik_byte_for_byte(repot: Repot) -> None:
    repot.andra([KASSA, LAGER], PAR_OVER_TROSKELN)
    repot.andra([TESTFILEN], TESTFIL_PA_TROSKELN)

    forsta = repot.kor_skript("arkitekturmatt", repot.katalog)
    andra = repot.kor_skript("arkitekturmatt", repot.katalog)

    assert forsta.returncode == 0, _utskriften(forsta)
    assert json.loads(forsta.stdout)["historik"]["par"], "rapporten har historiken"
    assert forsta.stdout == andra.stdout
