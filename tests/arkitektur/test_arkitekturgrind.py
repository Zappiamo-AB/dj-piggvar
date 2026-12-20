"""Arkitekturgrinden: måtten jämförs med baslinjen (T273, T276, T282, spec 002 US4, R42).

Skriptet `scripts/arkitekturgrind.py` körs mot paketfixturen i `conftest.py` med
`--rot <projektet> --paket matpaket`. Det räknar fram rapporten själv och jämför den med
`config/arkitektur-baslinje.json` i projektet. Fixturens baslinje stämmer med fixturen, så
varje test lägger till en fil eller ändrar baslinjen för att ge en försämring eller en
förbättring.
"""

import json
import re
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

KorSkript = Callable[[str, Path], subprocess.CompletedProcess[str]]
LaggTillDubblett = Callable[[Path, str], tuple[str, str]]

BASLINJEN = "config/arkitektur-baslinje.json"

# Ett andra block, längre än tröskeln, och två funktioner som skiljer blocken åt.
ANDRA_BLOCKET = """

def rakna_moms(rader: list[int], procent: int, avrunda: bool) -> dict[str, int]:
    netto = sum(rader)
    moms = netto * procent // 100
    if avrunda:
        moms = (moms + 50) // 100 * 100
    brutto = netto + moms
    storsta = max(rader) if rader else 0
    minsta = min(rader) if rader else 0
    return {"netto": netto, "moms": moms, "brutto": brutto, "spann": storsta - minsta}
"""
SKILJE = {
    "src/matpaket/frakt/etikett.py": "\n\ndef etikett() -> str:\n    return 'frakt'\n",
    "src/matpaket/kassa/kvitto.py": "\n\ndef kvitto(belopp: int) -> int:\n    return belopp * 3\n",
}


def _baslinje(projekt: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((projekt / BASLINJEN).read_text(encoding="utf-8"))
    return data


def _skriv_baslinje(projekt: Path, data: dict[str, Any]) -> None:
    (projekt / BASLINJEN).write_text(json.dumps(data, indent=2), encoding="utf-8")


def _skriv(projekt: Path, fil: str, text: str) -> None:
    (projekt / fil).parent.mkdir(parents=True, exist_ok=True)
    (projekt / fil).write_text(text, encoding="utf-8")


def _utskriften(resultat: subprocess.CompletedProcess[str]) -> str:
    return resultat.stdout + resultat.stderr


def _rader_med(resultat: subprocess.CompletedProcess[str], *orden: str) -> list[str]:
    """Raderna i grindens utskrift som har alla orden, utan hänsyn till stora bokstäver."""
    rader = _utskriften(resultat).splitlines()
    return [rad for rad in rader if all(ordet.lower() in rad.lower() for ordet in orden)]


def _har_rader(rad: str, fil: str) -> bool:
    """Raden namnger filen med raderna, som `src/x.py:4-15`."""
    return re.search(re.escape(fil) + r":\d+-\d+", rad) is not None


def _lagg_till_tva_block_i_paret(projekt: Path, lagg_till_dubblett: LaggTillDubblett) -> None:
    filer = lagg_till_dubblett(projekt, "python")
    for fil in filer:
        text = (projekt / fil).read_text(encoding="utf-8")
        _skriv(projekt, fil, text + SKILJE[fil] + ANDRA_BLOCKET)


def _baslinje_som_ar_samre(projekt: Path, filer: list[str]) -> dict[str, Any]:
    """Baslinjen med ett lager som har två importerande kontexter, en cykel och en dubblett."""
    data = _baslinje(projekt)
    data["kontexter"]["lager"]["fan_in"] = ["frakt", "kassa"]
    data["cykler"] = [["kassa", "lager"]]
    data["dubbletter"]["par"] = [{"filer": filer, "antal_block": 1}]
    return data


def test_grinden_lyckas_nar_matten_ar_som_baslinjen(
    kor_skript: KorSkript, matprojekt: Path
) -> None:
    resultat = kor_skript("arkitekturgrind", matprojekt)

    assert resultat.returncode == 0, _utskriften(resultat)


@pytest.mark.scenario("002", "us4_s1")
def test_us4_s1_ny_cykel_mellan_kontexter_fallerar_och_namnger_cykeln(
    kor_skript: KorSkript, matprojekt: Path
) -> None:
    _skriv(matprojekt, "src/matpaket/lager/pris.py", "from matpaket.kassa import summa\n")

    resultat = kor_skript("arkitekturgrind", matprojekt)

    assert resultat.returncode != 0
    assert _rader_med(resultat, "cykel", "kassa", "lager"), _utskriften(resultat)


@pytest.mark.scenario("002", "us4_s2")
def test_us4_s2_ny_importerande_kontext_fallerar_och_namnger_fan_in(
    kor_skript: KorSkript, matprojekt: Path
) -> None:
    _skriv(matprojekt, "src/matpaket/frakt/lagerkoll.py", "from matpaket.lager import saldo\n")

    resultat = kor_skript("arkitekturgrind", matprojekt)

    assert resultat.returncode != 0
    assert _rader_med(resultat, "lager", "frakt", "fan-in 2 (baslinjen 1)"), _utskriften(resultat)


def test_ny_importerad_kontext_fallerar_och_namnger_fan_out(
    kor_skript: KorSkript, matprojekt: Path
) -> None:
    _skriv(matprojekt, "src/matpaket/frakt/lagerkoll.py", "from matpaket.lager import saldo\n")

    resultat = kor_skript("arkitekturgrind", matprojekt)

    assert resultat.returncode != 0
    assert _rader_med(resultat, "frakt", "lager", "fan-out 2 (baslinjen 1)"), _utskriften(resultat)


def test_en_ny_kontext_som_inte_finns_i_baslinjen_ar_en_forsamring(
    kor_skript: KorSkript, matprojekt: Path
) -> None:
    _skriv(matprojekt, "src/matpaket/retur/__init__.py", '"""En ny kontext."""\n')

    resultat = kor_skript("arkitekturgrind", matprojekt)

    assert resultat.returncode != 0
    assert _rader_med(resultat, "retur"), _utskriften(resultat)


def test_kompositionsroten_far_importera_fler_kontexter(
    kor_skript: KorSkript, matprojekt: Path
) -> None:
    _skriv(matprojekt, "src/matpaket/ingangar/lager.py", "from matpaket.lager import saldo\n")

    resultat = kor_skript("arkitekturgrind", matprojekt)

    assert resultat.returncode == 0, _utskriften(resultat)


def _baslinje_med_cykeln_utan_frakt(projekt: Path) -> dict[str, Any]:
    """Baslinjen när lager importerar frakt, men med cykeln som den var före frakt (T282)."""
    data = _baslinje(projekt)
    data["kontexter"]["lager"]["fan_out"] = ["frakt"]
    data["kontexter"]["frakt"]["fan_in"] = ["lager"]
    data["cykler"] = [["kassa", "lager"]]
    return data


@pytest.mark.scenario("002", "us4_s1")
def test_us4_s1_en_cykel_som_vaxer_namnger_den_nya_kontexten_i_cykeln(
    kor_skript: KorSkript, matprojekt: Path
) -> None:
    _skriv(matprojekt, "src/matpaket/lager/fraktkoll.py", "from matpaket.frakt import boka\n")
    _skriv_baslinje(matprojekt, _baslinje_med_cykeln_utan_frakt(matprojekt))

    resultat = kor_skript("arkitekturgrind", matprojekt)

    assert resultat.returncode != 0
    assert _rader_med(resultat, "cykel", "frakt"), _utskriften(resultat)
    assert not _rader_med(resultat, "ny cykel"), _utskriften(resultat)
    assert not _rader_med(resultat, "bättre", "cykel"), _utskriften(resultat)


def _baslinje_med_frakt_i_cykeln(projekt: Path) -> dict[str, Any]:
    """Baslinjen när lager importerar kassa, men med frakt kvar i cykeln (T282)."""
    data = _baslinje(projekt)
    data["kontexter"]["lager"]["fan_out"] = ["frakt", "kassa"]
    data["kontexter"]["frakt"]["fan_in"] = ["lager"]
    data["kontexter"]["kassa"]["fan_in"] = ["frakt", "lager"]
    data["publicerade_moduler"]["matpaket.kassa"]["direkt"] = ["frakt", "lager"]
    data["cykler"] = [["frakt", "kassa", "lager"]]
    return data


@pytest.mark.scenario("002", "us4_s1")
def test_us4_s1_en_cykel_som_krymper_ger_battre_om_kontexten_som_lamnade_cykeln(
    kor_skript: KorSkript, matprojekt: Path
) -> None:
    _skriv(matprojekt, "src/matpaket/lager/pris.py", "from matpaket.kassa import summa\n")
    _skriv_baslinje(matprojekt, _baslinje_med_frakt_i_cykeln(matprojekt))

    resultat = kor_skript("arkitekturgrind", matprojekt)

    assert resultat.returncode == 0, _utskriften(resultat)
    assert not _rader_med(resultat, "ny cykel"), _utskriften(resultat)
    assert _rader_med(resultat, "bättre", "cykel", "frakt"), _utskriften(resultat)


@pytest.mark.parametrize("sprak", ["python", "typescript"])
@pytest.mark.scenario("002", "us4_s6")
def test_us4_s6_ny_dubblett_fallerar_och_namnger_bada_filerna_och_raderna(
    sprak: str, kor_skript: KorSkript, lagg_till_dubblett: LaggTillDubblett, matprojekt: Path
) -> None:
    forsta, andra = lagg_till_dubblett(matprojekt, sprak)

    resultat = kor_skript("arkitekturgrind", matprojekt)

    assert resultat.returncode != 0
    fynden = _rader_med(resultat, "dubblett")
    assert any(_har_rader(rad, forsta) and _har_rader(rad, andra) for rad in fynden), _utskriften(
        resultat
    )


@pytest.mark.scenario("002", "us4_s6")
def test_us4_s6_ett_block_kortare_an_troskeln_i_baslinjen_ar_ingen_dubblett(
    kor_skript: KorSkript, lagg_till_dubblett: LaggTillDubblett, matprojekt: Path
) -> None:
    baslinjen = _baslinje(matprojekt)
    baslinjen["dubbletter"]["min_tokens"] = 1000
    _skriv_baslinje(matprojekt, baslinjen)
    lagg_till_dubblett(matprojekt, "python")

    resultat = kor_skript("arkitekturgrind", matprojekt)

    assert resultat.returncode == 0, _utskriften(resultat)


def test_en_dubblett_som_finns_i_baslinjen_ar_ingen_forsamring(
    kor_skript: KorSkript, lagg_till_dubblett: LaggTillDubblett, matprojekt: Path
) -> None:
    filer = lagg_till_dubblett(matprojekt, "python")
    baslinjen = _baslinje(matprojekt)
    baslinjen["dubbletter"]["par"] = [{"filer": sorted(filer), "antal_block": 1}]
    _skriv_baslinje(matprojekt, baslinjen)

    resultat = kor_skript("arkitekturgrind", matprojekt)

    assert resultat.returncode == 0, _utskriften(resultat)


def test_fler_block_i_ett_filpar_i_baslinjen_ar_en_forsamring(
    kor_skript: KorSkript, lagg_till_dubblett: LaggTillDubblett, matprojekt: Path
) -> None:
    _lagg_till_tva_block_i_paret(matprojekt, lagg_till_dubblett)
    baslinjen = _baslinje(matprojekt)
    filer = sorted(SKILJE)
    baslinjen["dubbletter"]["par"] = [{"filer": filer, "antal_block": 1}]
    _skriv_baslinje(matprojekt, baslinjen)

    resultat = kor_skript("arkitekturgrind", matprojekt)

    assert resultat.returncode != 0
    assert _rader_med(resultat, "dubblett", *filer), _utskriften(resultat)


@pytest.mark.parametrize(
    "orden",
    [
        ("lager", "fan-in 1 (baslinjen 2)"),
        ("cykel", "kassa", "lager"),
        ("dubblett", *sorted(SKILJE)),
    ],
    ids=["fan-in", "cykel", "dubblett"],
)
@pytest.mark.scenario("002", "us4_s7")
def test_us4_s7_battre_matt_lyckas_och_lamnar_baslinjen_oforandrad(
    orden: tuple[str, ...], kor_skript: KorSkript, matprojekt: Path
) -> None:
    _skriv_baslinje(matprojekt, _baslinje_som_ar_samre(matprojekt, sorted(SKILJE)))
    fore = (matprojekt / BASLINJEN).read_bytes()

    resultat = kor_skript("arkitekturgrind", matprojekt)

    assert resultat.returncode == 0, _utskriften(resultat)
    assert _rader_med(resultat, "bättre", *orden), _utskriften(resultat)
    assert _rader_med(resultat, "uppdatera"), _utskriften(resultat)
    assert (matprojekt / BASLINJEN).read_bytes() == fore
