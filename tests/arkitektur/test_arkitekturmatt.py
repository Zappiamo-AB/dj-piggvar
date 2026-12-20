"""Arkitekturmåtten: rapporten om strukturen och dubbletterna (T272, T276, research R42).

Skriptet `scripts/arkitekturmatt.py` körs mot paketfixturen i `conftest.py` med
`--rot <projektet> --paket matpaket` och skriver rapporten som JSON till stdout.
"""

import json
import os
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

KorSkript = Callable[[str, Path], subprocess.CompletedProcess[str]]
LaggTillDubblett = Callable[[Path, str], tuple[str, str]]

# Fixturens kontexter: fan-in, fan-out och instabilitet per kontext.
KONTEXTERNA = {
    "frakt": {"fan_in": [], "fan_out": ["kassa"], "instabilitet": 1.0},
    "kassa": {"fan_in": ["frakt"], "fan_out": ["lager"], "instabilitet": 0.5},
    "lager": {"fan_in": ["kassa"], "fan_out": [], "instabilitet": 0.0},
}

# Fixturens publicerade moduler: (modul, direkta användare, indirekta användare).
PUBLICERADE = [
    ("matpaket.frakt", [], []),
    ("matpaket.kassa", ["frakt"], []),
    ("matpaket.lager", ["kassa"], ["frakt"]),
]


def _kor_matten(kor_skript: KorSkript, projekt: Path) -> str:
    resultat = kor_skript("arkitekturmatt", projekt)
    assert resultat.returncode == 0, resultat.stderr
    return resultat.stdout


def _rapport(kor_skript: KorSkript, projekt: Path) -> dict[str, Any]:
    rapport: dict[str, Any] = json.loads(_kor_matten(kor_skript, projekt))
    return rapport


def _kontrollera_sorterade_nycklar(par: list[tuple[str, Any]]) -> dict[str, Any]:
    nycklar = [nyckel for nyckel, _ in par]
    assert nycklar == sorted(nycklar), f"nycklarna är inte sorterade: {nycklar}"
    return dict(par)


def _npx_som_skriver_sina_argument(tmp_path: Path) -> tuple[Path, Path]:
    """Ett eget `npx` som skriver sina argument till en fil och fallerar."""
    katalog = tmp_path / "bin"
    katalog.mkdir()
    argumenten = tmp_path / "npx-argument.txt"
    npx = katalog / "npx"
    npx.write_text(f'#!/bin/sh\necho "$@" >> "{argumenten}"\nexit 1\n', encoding="utf-8")
    npx.chmod(0o755)
    return katalog, argumenten


@pytest.fixture(scope="module")
def rapporten(kor_skript: KorSkript, orort_matprojekt: Path) -> dict[str, Any]:
    """Rapporten för fixturen som den är, utan tillagda filer."""
    return _rapport(kor_skript, orort_matprojekt)


@pytest.mark.parametrize("kontext", sorted(KONTEXTERNA))
@pytest.mark.parametrize("matt", ["fan_in", "fan_out", "instabilitet"])
def test_rapporten_har_fan_in_fan_out_och_instabilitet_per_kontext(
    kontext: str, matt: str, rapporten: dict[str, Any]
) -> None:
    assert rapporten["kontexter"][kontext][matt] == KONTEXTERNA[kontext][matt]


def test_kompositionsroten_ar_ingen_kontext_men_listas_separat(
    rapporten: dict[str, Any],
) -> None:
    assert sorted(rapporten["kontexter"]) == ["frakt", "kassa", "lager"]
    assert rapporten["ingangar"]["importerar"] == ["frakt", "kassa"]


def test_importer_under_type_checking_raknas_inte(rapporten: dict[str, Any]) -> None:
    assert rapporten["kontexter"]["lager"]["fan_out"] == []
    assert rapporten["kontexter"]["frakt"]["fan_in"] == []
    assert rapporten["cykler"] == []


def test_rapporten_namnger_en_cykel_mellan_kontexter(
    kor_skript: KorSkript, matprojekt: Path
) -> None:
    (matprojekt / "src/matpaket/lager/pris.py").write_text(
        "from matpaket.kassa import summa\n", encoding="utf-8"
    )

    cykler = _rapport(kor_skript, matprojekt)["cykler"]

    assert [sorted(cykel) for cykel in cykler] == [["kassa", "lager"]]


@pytest.mark.parametrize(("modul", "direkt", "indirekt"), PUBLICERADE)
def test_rapporten_har_direkta_och_indirekta_anvandare_per_publicerad_modul(
    modul: str, direkt: list[str], indirekt: list[str], rapporten: dict[str, Any]
) -> None:
    anvandare = rapporten["publicerade_moduler"][modul]

    assert anvandare["direkt"] == direkt
    assert anvandare["indirekt"] == indirekt


@pytest.mark.parametrize("sprak", ["python", "typescript"])
def test_rapporten_har_dubbletterna_per_filpar_med_troskeln_ur_baslinjen(
    sprak: str, kor_skript: KorSkript, lagg_till_dubblett: LaggTillDubblett, matprojekt: Path
) -> None:
    filer = lagg_till_dubblett(matprojekt, sprak)

    dubbletter = _rapport(kor_skript, matprojekt)["dubbletter"]

    assert dubbletter["min_tokens"] == 50
    par = [(sorted(p["filer"]), p["antal_block"]) for p in dubbletter["par"]]
    assert par == [(sorted(filer), 1)]


def test_rapporten_ar_json_med_sorterade_nycklar(
    kor_skript: KorSkript, lagg_till_dubblett: LaggTillDubblett, matprojekt: Path
) -> None:
    lagg_till_dubblett(matprojekt, "python")

    json.loads(
        _kor_matten(kor_skript, matprojekt), object_pairs_hook=_kontrollera_sorterade_nycklar
    )


@pytest.mark.scenario("002", "us4_s8")
def test_us4_s8_samma_commit_ger_samma_rapport_byte_for_byte(
    kor_skript: KorSkript, lagg_till_dubblett: LaggTillDubblett, matprojekt: Path
) -> None:
    lagg_till_dubblett(matprojekt, "python")
    lagg_till_dubblett(matprojekt, "typescript")

    forsta = _kor_matten(kor_skript, matprojekt)
    andra = _kor_matten(kor_skript, matprojekt)

    assert forsta == andra


def test_jscpd_kors_med_npx_som_inte_hamtar_paket(
    kor_skript: KorSkript, matprojekt: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    katalog, argumenten = _npx_som_skriver_sina_argument(tmp_path)
    monkeypatch.setenv("PATH", f"{katalog}{os.pathsep}{os.environ['PATH']}")

    kor_skript("arkitekturmatt", matprojekt)

    anropen = argumenten.read_text(encoding="utf-8").splitlines() if argumenten.exists() else []
    assert anropen, "skriptet anropade inte npx"
    assert all("--no-install" in anrop.split() and "jscpd" in anrop.split() for anrop in anropen)
