"""Research-krockar i diffar som git själv har skrivit (T416, issue #168, research R37 punkt 4).

`krockande_researchnummer` i `scripts/konflikter.py` jämför besluten i en PR:s diff med besluten
på `main`. Diffen kommer här från git i en tillfällig katalog, så att citerade sökvägar (å, ä och
ö), borttagna filer och omdöpningar ser ut som i en riktig PR:

- Ett beslut hittas också när git citerar filnamnet.
- Bara ett beslut som diffen tar bort eller byter namn på räknas bort från `main`. Ett beslut som
  bara ändras räknas kvar, så ett nytt beslut med samma nummer är en krock.
- Ett omdöpt beslut som behåller sitt nummer är ingen krock (T334).
- Ett beslut som döps om till ett nummer som ett annat beslut på `main` har är en krock, också
  utan ändrat innehåll. Diffen har då bara `rename from` och `rename to`.
"""

import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import konflikter as skript

RESEARCH = "specs/002-arbetssatt/research"
R47 = f"{RESEARCH}/R47-snabbare-make-check.md"
R48 = f"{RESEARCH}/R48-språk-för-gäster.md"
PA_MAIN = [R47, R48]

NYTT_R47 = f"{RESEARCH}/R47-annat-beslut.md"
NYTT_R47_CITERAT = f"{RESEARCH}/R47-beslut-på-två-språk.md"
NYTT_R48 = f"{RESEARCH}/R48-annat-beslut.md"
R47_NYTT_NAMN = f"{RESEARCH}/R47-snabbare-kontroller.md"
R47_NYTT_NUMMER = f"{RESEARCH}/R52-snabbare-make-check.md"
R47_MED_NUMMER_48 = f"{RESEARCH}/R48-snabbare-make-check.md"
R48_MED_NUMMER_47 = f"{RESEARCH}/R47-språk-för-gäster.md"
R48_NYTT_NAMN = f"{RESEARCH}/R48-tilltal.md"
R48_NYTT_NAMN_CITERAT = f"{RESEARCH}/R48-tilltal-för-gäster.md"


def _miljon() -> dict[str, str]:
    """Miljön utan GIT_-variabler och utan globala git-inställningar, som kan ändra diffen."""
    miljo = {namn: varde for namn, varde in os.environ.items() if not namn.startswith("GIT_")}
    return miljo | {
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.se",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.se",
    }


def _git(rot: Path, *argument: str) -> str:
    return subprocess.run(
        ("git", "-C", str(rot), *argument),
        env=_miljon(),
        check=True,
        capture_output=True,
        encoding="utf-8",
    ).stdout


def _skriv(rot: Path, fil: str) -> None:
    """Ett beslut med egen text på varje rad, så att git inte tar två beslut för samma."""
    sokvag = rot / fil
    sokvag.parent.mkdir(parents=True, exist_ok=True)
    rader = [f"{sokvag.stem}, rad {nummer}\n" for nummer in range(20)]
    sokvag.write_text("".join(rader), encoding="utf-8")


def _andra(rot: Path, fil: str) -> None:
    with (rot / fil).open("a", encoding="utf-8") as beslutet:
        beslutet.write("*Ändrat* i PR:en.\n")


def _dop_om(rot: Path, gammalt: str, nytt: str) -> None:
    (rot / gammalt).rename(rot / nytt)


@pytest.fixture
def rot(tmp_path: Path) -> Path:
    """Ett repo med besluten i `PA_MAIN` committade."""
    _git(tmp_path, "init", "--quiet", "-b", "main")
    for fil in PA_MAIN:
        _skriv(tmp_path, fil)
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "--quiet", "-m", "Besluten på main")
    return tmp_path


def _krockarna(rot: Path) -> list[str]:
    """Krockarna i diffen mellan `main` och det som har ändrats i `rot`."""
    _git(rot, "add", "-A")
    return skript.krockande_researchnummer(_git(rot, "diff", "--cached"), PA_MAIN)


def _nytt_beslut_med_citerat_namn(rot: Path) -> None:
    _skriv(rot, NYTT_R47_CITERAT)


def _nytt_beslut_nar_det_pa_main_andras(rot: Path) -> None:
    _andra(rot, R47)
    _skriv(rot, NYTT_R47)


def _nytt_beslut_nar_det_citerade_pa_main_andras(rot: Path) -> None:
    _andra(rot, R48)
    _skriv(rot, NYTT_R48)


def _omdopt_till_ett_taget_nummer(rot: Path) -> None:
    _dop_om(rot, R47, R47_MED_NUMMER_48)


def _citerat_omdopt_till_ett_taget_nummer(rot: Path) -> None:
    _dop_om(rot, R48, R48_MED_NUMMER_47)


@pytest.mark.parametrize(
    ("andringen", "krockar"),
    [
        (_nytt_beslut_med_citerat_namn, ["R47"]),
        (_nytt_beslut_nar_det_pa_main_andras, ["R47"]),
        (_nytt_beslut_nar_det_citerade_pa_main_andras, ["R48"]),
        (_omdopt_till_ett_taget_nummer, ["R48"]),
        (_citerat_omdopt_till_ett_taget_nummer, ["R47"]),
    ],
    ids=[
        "citerat-namn",
        "beslutet-andras",
        "citerat-beslut-andras",
        "omdopt-till-taget-nummer",
        "citerat-omdopt-till-taget-nummer",
    ],
)
def test_nytt_beslut_med_ett_nummer_som_finns_pa_main_ar_en_krock(
    rot: Path, andringen: Callable[[Path], None], krockar: list[str]
) -> None:
    andringen(rot)

    assert _krockarna(rot) == krockar


def _omdopt_utan_andring(rot: Path) -> None:
    _dop_om(rot, R47, R47_NYTT_NAMN)


def _omdopt_med_andring(rot: Path) -> None:
    _dop_om(rot, R47, R47_NYTT_NAMN)
    _andra(rot, R47_NYTT_NAMN)


def _citerat_omdopt_utan_andring(rot: Path) -> None:
    _dop_om(rot, R48, R48_NYTT_NAMN_CITERAT)


def _citerat_omdopt_med_andring(rot: Path) -> None:
    _dop_om(rot, R48, R48_NYTT_NAMN)
    _andra(rot, R48_NYTT_NAMN)


def _citerat_borttaget_och_ett_nytt(rot: Path) -> None:
    (rot / R48).unlink()
    _skriv(rot, NYTT_R48)


def _nytt_nummer_utan_andring_och_ett_nytt(rot: Path) -> None:
    """Beslutet får ett ledigt nummer utan ändrat innehåll, och ett nytt beslut tar det gamla."""
    _dop_om(rot, R47, R47_NYTT_NUMMER)
    _skriv(rot, NYTT_R47)


@pytest.mark.parametrize(
    "andringen",
    [
        _omdopt_utan_andring,
        _omdopt_med_andring,
        _citerat_omdopt_utan_andring,
        _citerat_omdopt_med_andring,
        _citerat_borttaget_och_ett_nytt,
        _nytt_nummer_utan_andring_och_ett_nytt,
    ],
    ids=lambda andringen: andringen.__name__.removeprefix("_"),
)
def test_ett_omdopt_eller_borttaget_beslut_ar_ingen_krock(
    rot: Path, andringen: Callable[[Path], None]
) -> None:
    andringen(rot)

    assert _krockarna(rot) == []


def test_ett_citerat_beslut_som_redan_finns_pa_main_ar_ingen_krock(rot: Path) -> None:
    """En staplad PR vars bas har squash-mergats har kvar basens beslut som nya i sin diff."""
    _git(rot, "rm", "--quiet", "--cached", R48)
    _git(rot, "commit", "--quiet", "-m", "Basen före det citerade beslutet")

    assert _krockarna(rot) == []
