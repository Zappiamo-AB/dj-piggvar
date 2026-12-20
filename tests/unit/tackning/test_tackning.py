"""Rapporten över täckningen per testnivå och totalt (T288, spec 002 US5, research R43).

`scripts/tackning.py --rot <projekt> --data <katalog>` skriver rapporten som text, med
fixturens projekt och data i `conftest.py`. Raderna i rapporten:

- en rad per testnivå som börjar med nivåns namn, med täckningen per källa som
  `src/djpiggvar/ 75,0 %` och `scripts/ 75,0 %`, eller `inte körd` när nivån saknar data,
- en rad som börjar med `total`, med den totala täckningen som grinden jämför,
- en rad per fil med sökvägen relativt projektet och filens täckning i procent.

Procenten skrivs med en decimal, med punkt eller komma. `--skriv-baslinjen` skriver den
totala täckningen till `<rot>/config/tackning-baslinje.json`, som `make tackningsbaslinje`.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from tackningsprojekt import BASLINJEN, TOTALEN, TYPESCRIPT_DATA, KorSkript, Projekt

PROCENT = r"(\d+(?:[.,]\d+)?)\s*%"


@pytest.fixture(scope="module")
def rapporten(kor_skript: KorSkript, orort_projekt: Projekt) -> subprocess.CompletedProcess[str]:
    """Rapporten för projektet med data för alla nivåer."""
    return kor_skript("tackning", orort_projekt)


def _utskriften(resultat: subprocess.CompletedProcess[str]) -> str:
    return resultat.stdout + resultat.stderr


def _rader_som_borjar_med(resultat: subprocess.CompletedProcess[str], ordet: str) -> list[str]:
    monster = re.compile(rf"^\s*{re.escape(ordet)}\b", flags=re.IGNORECASE)
    return [rad for rad in resultat.stdout.splitlines() if monster.search(rad)]


def _procent_for_filen(resultat: subprocess.CompletedProcess[str], fil: str) -> list[float]:
    """Procenten som står efter filens sökväg, en per rad som namnger filen."""
    monster = re.compile(re.escape(fil) + r"\D*?" + PROCENT)
    traffar = [monster.search(rad) for rad in resultat.stdout.splitlines()]
    return [float(traff.group(1).replace(",", ".")) for traff in traffar if traff]


def _har_kallan_med_procent(rad: str, kallan: str) -> bool:
    """Raden har källan som eget ord följt av en procent, som `scripts/ 75,0 %`."""
    return re.search(rf"(?<![\w/]){re.escape(kallan)}/?\s+{PROCENT}", rad) is not None


def _lyckades(resultat: subprocess.CompletedProcess[str]) -> None:
    assert resultat.returncode == 0, _utskriften(resultat)


@pytest.mark.scenario("002", "us5_s1")
@pytest.mark.parametrize("nivan", ["unit", "integration", "arkitektur", "infra", "innehall"])
def test_002_us5_s1_rapporten_har_en_rad_per_testniva(
    nivan: str, rapporten: subprocess.CompletedProcess[str]
) -> None:
    _lyckades(rapporten)
    rader = _rader_som_borjar_med(rapporten, nivan)

    assert any(re.search(PROCENT, rad) for rad in rader), rapporten.stdout


@pytest.mark.scenario("002", "us5_s1")
def test_002_us5_s1_rapporten_har_en_rad_for_sajt_och_en_total(
    rapporten: subprocess.CompletedProcess[str],
) -> None:
    _lyckades(rapporten)

    assert any(re.search(PROCENT, rad) for rad in _rader_som_borjar_med(rapporten, "sajt"))
    assert any(re.search(PROCENT, rad) for rad in _rader_som_borjar_med(rapporten, "total"))


@pytest.mark.scenario("002", "us5_s1")
def test_002_us5_s1_bygget_som_bara_sajttesterna_kor_ar_tackt(
    rapporten: subprocess.CompletedProcess[str],
) -> None:
    _lyckades(rapporten)
    procent = _procent_for_filen(rapporten, "src/djpiggvar/ingangar/bygg.py")

    assert procent, rapporten.stdout
    assert max(procent) > 0, rapporten.stdout


@pytest.mark.scenario("002", "us5_s1")
def test_002_us5_s1_totalen_ar_den_som_grinden_jamfor(
    rapporten: subprocess.CompletedProcess[str],
) -> None:
    _lyckades(rapporten)
    rader = _rader_som_borjar_med(rapporten, "total")

    assert any(re.search(TOTALEN.replace(".", "[.,]"), rad) for rad in rader), rapporten.stdout


@pytest.mark.scenario("002", "us5_s2")
def test_002_us5_s2_scripts_ar_en_egen_kalla_skild_fran_src(
    rapporten: subprocess.CompletedProcess[str],
) -> None:
    _lyckades(rapporten)
    rader = rapporten.stdout.splitlines()

    assert any(_har_kallan_med_procent(rad, "scripts") for rad in rader), rapporten.stdout
    assert any(_har_kallan_med_procent(rad, "src/djpiggvar") for rad in rader), rapporten.stdout


@pytest.mark.scenario("002", "us5_s2")
def test_002_us5_s2_rader_som_bara_underprocessen_kor_ar_tackta(
    rapporten: subprocess.CompletedProcess[str],
) -> None:
    _lyckades(rapporten)

    assert 100.0 in _procent_for_filen(rapporten, "scripts/verktyg.py"), rapporten.stdout


def test_skript_som_kors_med_datorns_python_raknas_inte_som_tackt(
    rapporten: subprocess.CompletedProcess[str],
) -> None:
    """Edge case i spec 002 US5 och research R43 punkt 2: skriptet har ingen data."""
    _lyckades(rapporten)

    assert all(procent == 0 for procent in _procent_for_filen(rapporten, "systemskript.py"))


@pytest.mark.scenario("002", "us5_s5")
def test_002_us5_s5_nivan_e2e_har_en_tackning(
    rapporten: subprocess.CompletedProcess[str],
) -> None:
    _lyckades(rapporten)
    rader = _rader_som_borjar_med(rapporten, "e2e")

    assert any(re.search(PROCENT, rad) for rad in rader), rapporten.stdout
    assert not any("inte körd" in rad for rad in rader), rapporten.stdout


@pytest.mark.scenario("002", "us5_s5")
def test_002_us5_s5_utvecklingsservern_ar_tackt_under_e2e(
    rapporten: subprocess.CompletedProcess[str],
) -> None:
    _lyckades(rapporten)
    procent = _procent_for_filen(rapporten, "src/djpiggvar/ingangar/dev_server.py")

    assert procent, rapporten.stdout
    assert max(procent) > 0, rapporten.stdout


@pytest.mark.scenario("002", "us5_s5")
def test_002_us5_s5_typescript_filen_med_data_har_sin_tackning(
    rapporten: subprocess.CompletedProcess[str],
) -> None:
    _lyckades(rapporten)
    procent = _procent_for_filen(rapporten, "frontend/src/kalkylator.ts")

    assert procent, rapporten.stdout
    assert any(0 < varde < 100 for varde in procent), rapporten.stdout


@pytest.mark.scenario("002", "us5_s5")
def test_002_us5_s5_varje_typescript_fil_star_i_rapporten(
    rapporten: subprocess.CompletedProcess[str],
) -> None:
    _lyckades(rapporten)

    assert "frontend/src/formular.ts" in rapporten.stdout, rapporten.stdout


@pytest.mark.scenario("002", "us5_s5")
def test_002_us5_s5_totalen_ar_densamma_utan_e2e(
    kor_skript: KorSkript, projekt: Projekt, rapporten: subprocess.CompletedProcess[str]
) -> None:
    (projekt.data / "e2e.coverage").unlink()
    (projekt.data / TYPESCRIPT_DATA).unlink()

    utan_e2e = kor_skript("tackning", projekt)

    _lyckades(utan_e2e)
    assert _rader_som_borjar_med(utan_e2e, "total") == _rader_som_borjar_med(rapporten, "total")


def test_en_niva_utan_data_star_som_inte_kord(kor_skript: KorSkript, projekt: Projekt) -> None:
    """Edge case i spec 002 US5: saknas data för en nivå står den som "inte körd"."""
    (projekt.data / "e2e.coverage").unlink()
    (projekt.data / TYPESCRIPT_DATA).unlink()

    resultat = kor_skript("tackning", projekt)

    _lyckades(resultat)
    rader = _rader_som_borjar_med(resultat, "e2e")
    assert any("inte körd" in rad for rad in rader), resultat.stdout


def test_skriv_baslinjen_skriver_totalen_med_en_decimal(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    """`make tackningsbaslinje` (FR-014): baslinjen får rapportens total."""
    (projekt.rot / BASLINJEN).write_text(json.dumps({"total": 10.0}), encoding="utf-8")

    resultat = kor_skript("tackning", projekt, "--skriv-baslinjen")

    _lyckades(resultat)
    baslinjen = json.loads((projekt.rot / BASLINJEN).read_text(encoding="utf-8"))
    assert baslinjen["total"] == float(TOTALEN)
