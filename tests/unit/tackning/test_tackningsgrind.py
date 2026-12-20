"""Täckningsgrinden: den totala täckningen jämförs med baslinjen (T288, spec 002 US5, R43).

`scripts/tackningsgrind.py --rot <projekt> --data <katalog>` räknar fram den totala
täckningen för `make test` och `make sajttest` och jämför den med
`<rot>/config/tackning-baslinje.json`, med en decimal (research R43 punkt 4). Fixturens
total är 75,0 % och baslinjen i fixturen är lika stor, så varje test ändrar baslinjen eller
tar bort data.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from tackningsprojekt import BASLINJEN, TOTALEN, KorSkript, Projekt


def _utskriften(resultat: subprocess.CompletedProcess[str]) -> str:
    return resultat.stdout + resultat.stderr


def _skriv_baslinjen(projekt: Projekt, total: float) -> None:
    text = json.dumps({"total": total}, indent=2) + "\n"
    (projekt.rot / BASLINJEN).write_text(text, encoding="utf-8")


def _har_talet(utskrift: str, tal: str) -> bool:
    """Utskriften har talet med en decimal, med punkt eller komma."""
    return re.search(rf"(?<![\d.,]){tal.replace('.', '[.,]')}(?![\d])", utskrift) is not None


def test_grinden_lyckas_nar_totalen_ar_som_baslinjen(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    resultat = kor_skript("tackningsgrind", projekt)

    assert resultat.returncode == 0, _utskriften(resultat)


@pytest.mark.scenario("002", "us5_s3")
def test_002_us5_s3_lagre_total_fallerar_och_skriver_bada_vardena(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    _skriv_baslinjen(projekt, 90.0)

    resultat = kor_skript("tackningsgrind", projekt)

    assert resultat.returncode != 0, _utskriften(resultat)
    assert _har_talet(_utskriften(resultat), TOTALEN), _utskriften(resultat)
    assert _har_talet(_utskriften(resultat), "90.0"), _utskriften(resultat)


@pytest.mark.scenario("002", "us5_s4")
def test_002_us5_s4_hogre_total_lyckas_och_sager_att_den_blev_battre(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    _skriv_baslinjen(projekt, 50.0)

    resultat = kor_skript("tackningsgrind", projekt)

    assert resultat.returncode == 0, _utskriften(resultat)
    assert "bättre" in _utskriften(resultat).lower(), _utskriften(resultat)


@pytest.mark.scenario("002", "us5_s4")
def test_002_us5_s4_hogre_total_lamnar_baslinjen_oforandrad(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    _skriv_baslinjen(projekt, 50.0)
    fore = (projekt.rot / BASLINJEN).read_bytes()

    resultat = kor_skript("tackningsgrind", projekt)

    assert resultat.returncode == 0, _utskriften(resultat)
    assert (projekt.rot / BASLINJEN).read_bytes() == fore


@pytest.mark.scenario("002", "us5_s5")
def test_002_us5_s5_e2e_raknas_inte_i_totalen_som_grinden_jamfor(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    """Med e2e skulle totalen bli 91,7 %, och grinden skulle säga att den blev bättre."""
    resultat = kor_skript("tackningsgrind", projekt)

    assert resultat.returncode == 0, _utskriften(resultat)
    assert "bättre" not in _utskriften(resultat).lower(), _utskriften(resultat)
    assert not _har_talet(_utskriften(resultat), "91.7"), _utskriften(resultat)


@pytest.mark.parametrize(
    ("nivan", "namnen"),
    [("unit", ("unit", "make test")), ("sajt", ("sajt",))],
)
def test_saknade_data_for_make_test_eller_sajttest_ger_ett_tydligt_fel(
    nivan: str, namnen: tuple[str, ...], kor_skript: KorSkript, projekt: Projekt
) -> None:
    """Edge case i spec 002 US5: grinden jämför inte en för låg siffra."""
    (projekt.data / f"{nivan}.coverage").unlink()

    resultat = kor_skript("tackningsgrind", projekt)

    assert resultat.returncode != 0, _utskriften(resultat)
    assert "Traceback" not in _utskriften(resultat), _utskriften(resultat)
    assert any(namnet in _utskriften(resultat) for namnet in namnen), _utskriften(resultat)


def test_grinden_lyckas_utan_data_for_e2e(kor_skript: KorSkript, projekt: Projekt) -> None:
    (projekt.data / "e2e.coverage").unlink()

    resultat = kor_skript("tackningsgrind", projekt)

    assert resultat.returncode == 0, _utskriften(resultat)
