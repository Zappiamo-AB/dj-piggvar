"""Att uppdatera baslinjen behåller trösklarna och undantagen (T281, T327, research R42).

`make arkitekturmatt > config/arkitektur-baslinje.json` tömmer baslinjen innan skriptet läser
trösklarna i den. Uppdateringen görs i stället med `make arkitekturbaslinje`, som kör
`scripts/arkitekturmatt.py --skriv-baslinjen`: skriptet räknar fram rapporten med trösklarna
ur baslinjen och skriver den sedan till `<rot>/config/arkitektur-baslinje.json`.
"""

import json
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

KorSkript = Callable[[str, Path], subprocess.CompletedProcess[str]]

ROT = Path(__file__).resolve().parents[2]
BASLINJEN = "config/arkitektur-baslinje.json"

# Trösklar som skiljer sig från standardvärdena (50 tokens, 200, 5 och 20 commits).
TROSKLARNA = [
    ("dubbletter", "min_tokens", 60),
    ("historik", "fonster", 150),
    ("historik", "min_commits_par", 3),
    ("historik", "min_commits_testfil", 10),
]


def _baslinje(projekt: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((projekt / BASLINJEN).read_text(encoding="utf-8"))
    return data


def _skriv_baslinje(projekt: Path, data: dict[str, Any]) -> None:
    (projekt / BASLINJEN).write_text(json.dumps(data, indent=2), encoding="utf-8")


def _satt_trosklarna(projekt: Path) -> None:
    baslinjen = _baslinje(projekt)
    for del_, nyckel, varde in TROSKLARNA:
        baslinjen[del_][nyckel] = varde
    _skriv_baslinje(projekt, baslinjen)


def _skriv_baslinjen_med_skriptet(projekt: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(ROT / "scripts" / "arkitekturmatt.py"),
            "--rot",
            str(projekt),
            "--paket",
            "matpaket",
            "--skriv-baslinjen",
        ],
        cwd=ROT,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )


@pytest.fixture
def uppdateringen(matprojekt: Path) -> subprocess.CompletedProcess[str]:
    """Uppdateringen av baslinjen, när trösklarna var ändrade och frakt importerar lager."""
    _satt_trosklarna(matprojekt)
    (matprojekt / "src/matpaket/frakt/lagerkoll.py").write_text(
        "from matpaket.lager import saldo\n", encoding="utf-8"
    )
    return _skriv_baslinjen_med_skriptet(matprojekt)


@pytest.mark.parametrize("troskeln", TROSKLARNA, ids=lambda troskeln: troskeln[1])
def test_uppdaterad_baslinje_behaller_troskeln(
    troskeln: tuple[str, str, int],
    uppdateringen: subprocess.CompletedProcess[str],
    matprojekt: Path,
) -> None:
    del_, nyckel, varde = troskeln

    assert uppdateringen.returncode == 0, uppdateringen.stdout + uppdateringen.stderr
    assert _baslinje(matprojekt)[del_][nyckel] == varde


def test_uppdaterad_baslinje_har_de_nya_matten(
    uppdateringen: subprocess.CompletedProcess[str], matprojekt: Path
) -> None:
    assert uppdateringen.returncode == 0, uppdateringen.stdout + uppdateringen.stderr
    assert _baslinje(matprojekt)["kontexter"]["lager"]["fan_in"] == ["frakt", "kassa"]


def test_grinden_foreslar_att_uppdatera_med_det_egna_malet(
    kor_skript: KorSkript, matprojekt: Path
) -> None:
    baslinjen = _baslinje(matprojekt)
    baslinjen["kontexter"]["lager"]["fan_in"] = ["frakt", "kassa"]
    _skriv_baslinje(matprojekt, baslinjen)

    resultat = kor_skript("arkitekturgrind", matprojekt)

    rader = [rad for rad in resultat.stdout.splitlines() if "uppdatera" in rad.lower()]
    assert rader, resultat.stdout + resultat.stderr
    assert all("make arkitekturbaslinje" in rad for rad in rader), rader
    assert all("> config" not in rad for rad in rader), rader


# Ett undantag i historikmåttet medan en user story utvecklas (T327, research R42 punkt 16).
UNDANTAGET = {
    "kontexter": ["kassa", "lager"],
    "spec": "001",
    "user_story": "US3",
    "motivering": "Porten och bygget ändras ihop när en ny sorts innehåll läggs till.",
    "beslut": "Ägarens beslut 2026-12-21, issue #18",
}


def test_uppdaterad_baslinje_behaller_undantagen(matprojekt: Path) -> None:
    baslinjen = _baslinje(matprojekt)
    baslinjen["historik"]["undantag"] = [UNDANTAGET]
    _skriv_baslinje(matprojekt, baslinjen)

    uppdateringen = _skriv_baslinjen_med_skriptet(matprojekt)

    assert uppdateringen.returncode == 0, uppdateringen.stdout + uppdateringen.stderr
    assert _baslinje(matprojekt)["historik"]["undantag"] == [UNDANTAGET]
