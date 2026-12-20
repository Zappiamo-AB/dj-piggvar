"""Måtten i varje PR, räknade ur täckningen, kravmatrisen och arkitekturen (T292, R43 punkt 12).

`scripts/matt_insamling.py --rot <projekt> --data <katalog>` skriver måtten som JSON, med
fixturens projekt och data i `conftest.py` (`tackningsprojekt.py`). Projektet är ett git-repo
med alla filer i en första commit, eftersom arkitekturens historik läses ur gitloggen. I
fixturens projekt är måtten:

- täckningen 75,0 % (`TOTALEN`) och TypeScript 50,0 % (en av två satser i `kalkylator.ts`),
- 4 scenarier med test (spec 001 us1_s1, us1_s2, us1_s3 och spec 002 us4_s1), 3 luckor
  (spec 001 us4_s1, spec 002 us3_s1 och us4_s2, medan us3_s2 kontrolleras för hand) och 3
  avvikelser (us4_s9 finns inte, ett id i namnet som inte stämmer, ett id utan märkning),
- inga beroenden mellan kontexterna, inga cykler, inga par och inga dubbletter.

Ett mått som saknas är `null` (research R43 punkt 12).
"""

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

from tackningsprojekt import TOTALEN, TYPESCRIPT_DATA, KorSkript, Projekt

import matt_insamling

# Git utan användarens egen konfiguration (till exempel signering), med en fast författare.
GIT_MILJO = {
    **os.environ,
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
}

KRAVMATRISENS_MATT = ("scenarier_med_test", "luckor", "avvikelser")

TRASIG_TESTFIL = "def test_trasig(:\n    pass\n"


def _git(rot: Path, *argument: str) -> None:
    subprocess.run(["git", *argument], cwd=rot, env=GIT_MILJO, check=True, capture_output=True)


@pytest.fixture
def projekt_i_git(projekt: Projekt) -> Projekt:
    """En kopia av projektet som ett git-repo, med alla filer i en första commit."""
    _git(projekt.rot, "init", "--quiet")
    _git(projekt.rot, "add", "--all")
    _git(projekt.rot, "commit", "--quiet", "--message", "feat: projektet")
    return projekt


def _matten(kor_skript: KorSkript, projekt: Projekt) -> dict[str, Any]:
    resultat = kor_skript("matt_insamling", projekt)
    assert resultat.returncode == 0, resultat.stdout + resultat.stderr
    matten: dict[str, Any] = json.loads(resultat.stdout)
    return matten


@pytest.mark.scenario("002", "us5_s12")
def test_002_us5_s12_matten_ur_projektets_tackning_kravmatris_och_arkitektur(
    kor_skript: KorSkript, projekt_i_git: Projekt
) -> None:
    assert _matten(kor_skript, projekt_i_git) == {
        "tackning": float(TOTALEN),
        "tackning_typescript": 50.0,
        "scenarier_med_test": 4,
        "luckor": 3,
        "avvikelser": 3,
        "cykler": 0,
        "beroenden": 0,
        "par": 0,
        "dubbletter": 0,
    }


def test_tackningen_saknas_nar_sajttesternas_data_saknas(
    kor_skript: KorSkript, projekt_i_git: Projekt
) -> None:
    """Grinden kan inte räkna totalen utan `make sajttest` (spec 002 US5, Edge Cases)."""
    (projekt_i_git.data / "sajt.coverage").unlink()

    matten = _matten(kor_skript, projekt_i_git)

    assert matten["tackning"] is None
    assert matten["tackning_typescript"] == 50.0


def test_typescript_saknas_nar_e2e_inte_har_korts(
    kor_skript: KorSkript, projekt_i_git: Projekt
) -> None:
    """Edge case i spec 002 US5: sajtjobbet hoppades över, så e2e saknas."""
    (projekt_i_git.data / TYPESCRIPT_DATA).unlink()

    matten = _matten(kor_skript, projekt_i_git)

    assert matten["tackning_typescript"] is None
    assert matten["tackning"] == float(TOTALEN)


def test_kravmatrisens_matt_saknas_nar_en_testfil_inte_gar_att_samla_in(
    kor_skript: KorSkript, projekt_i_git: Projekt
) -> None:
    """Talen vore fel när testerna i en fil inte räknas (research R43 punkt 6)."""
    (projekt_i_git.rot / "tests" / "unit" / "test_trasig.py").write_text(
        TRASIG_TESTFIL, encoding="utf-8"
    )

    matten = _matten(kor_skript, projekt_i_git)

    assert {nyckel: matten[nyckel] for nyckel in KRAVMATRISENS_MATT} == dict.fromkeys(
        KRAVMATRISENS_MATT
    )


def _arkitekturens_rapport() -> dict[str, Any]:
    """En rapport från `arkitekturmatt.mat` med tre kanter, en cykel, två par och fem block."""
    return {
        "kontexter": {
            "kassa": {"fan_in": ["frakt"], "fan_out": ["lager", "frakt"]},
            "frakt": {"fan_in": ["kassa"], "fan_out": ["kassa"]},
            "lager": {"fan_in": ["kassa"], "fan_out": []},
        },
        "cykler": [["frakt", "kassa"]],
        "historik": {"par": [{"filer": ["a", "b"]}, {"filer": ["c", "d"]}]},
        "dubbletter": {"par": [{"antal_block": 2}, {"antal_block": 3}]},
    }


def test_arkitekturens_matt_raknar_cykler_kanter_par_och_block(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Beroendena är kanterna mellan kontexterna i importgrafen (R42 punkt 7)."""
    matningen = SimpleNamespace(rapport=_arkitekturens_rapport())
    monkeypatch.setattr(matt_insamling.arkitekturmatt, "mat", lambda rot, paket: matningen)

    assert matt_insamling.arkitekturens_matt(tmp_path) == {
        "cykler": 1,
        "beroenden": 3,
        "par": 2,
        "dubbletter": 5,
    }
