"""Utcheckningarna i arbetsflödena sparar inte jobbets token (T400, research R60 punkt 6).

`actions/checkout` skriver annars jobbets token i `.git/config`, där koden som jobbet kör kan
läsa den (T295, T314, spec 002 US6 scenario 8). Varje utcheckning i `.github/workflows/` har
därför `persist-credentials: false`, utom undantagen i `UNDANTAG`. En ny utcheckning som sparar
token fäller testet, och det gör också ett undantag som inte behövs längre.
"""

from collections import Counter
from pathlib import Path
from typing import Any

import pytest
import yaml

ROT = Path(__file__).resolve().parents[2]
ARBETSFLODEN = ROT / ".github" / "workflows"

# En utcheckning: arbetsflödets fil, jobbet och stegets namn.
Utcheckning = tuple[str, str, str]

KOR_BARA_MAINS_SKRIPT = (
    "Jobbet checkar ut main och kör bara skriptet därifrån. Det pushar inte med git, och "
    "skriptet får token i GH_TOKEN, så den sparade token behövs egentligen inte."
)

# Utcheckningarna som sparar token, med skälet.
UNDANTAG: dict[Utcheckning, str] = {
    (
        "agarens-godkannande.yml",
        "bedom",
        "Hämta main med skriptet för statusen",
    ): KOR_BARA_MAINS_SKRIPT,
    (
        "konflikter.yml",
        "markera",
        "Hämta main med skriptet för konflikterna",
    ): KOR_BARA_MAINS_SKRIPT,
    (
        "bocka-av.yml",
        "framdrift",
        "Hämta main med avbockningen från jobbet före",
    ): KOR_BARA_MAINS_SKRIPT,
    (
        "bocka-av.yml",
        "bocka-av",
        "Hämta main med deploy-nyckeln",
    ): "Jobbet pushar avbockningen till main med git och deploy-nyckeln, som utcheckningen sparar.",
    (
        "granskning.yml",
        "publicera",
        "Checka ut main för publiceringen",
    ): "Jobbet pushar bilderna till grenen granskning med git och den sparade token.",
    (
        "granskning.yml",
        "stadning",
        "Hämta main",
    ): "Jobbet pushar borttagningen av bilderna till grenen granskning med git och den sparade "
    "token.",
}


def _arbetsflodena() -> list[Path]:
    return sorted([*ARBETSFLODEN.glob("*.yml"), *ARBETSFLODEN.glob("*.yaml")])


def _stegen(arbetsflode: Path) -> list[tuple[str, dict[str, Any]]]:
    """Alla steg i arbetsflödet, med jobbets namn."""
    jobben = yaml.safe_load(arbetsflode.read_text(encoding="utf-8"))["jobs"]
    return [(namn, steg) for namn, jobb in jobben.items() for steg in jobb.get("steps", [])]


def _sparar_token(steg: dict[str, Any]) -> bool:
    """Om steget är en utcheckning utan `persist-credentials: false`."""
    ar_utcheckning = str(steg.get("uses", "")).startswith("actions/checkout@")
    return ar_utcheckning and steg.get("with", {}).get("persist-credentials") is not False


def _utcheckningarna_som_sparar_token() -> Counter[Utcheckning]:
    """Antalet per utcheckning, så att två steg med samma namn i ett jobb räknas var för sig."""
    return Counter(
        (arbetsflode.name, jobbet, str(steg.get("name", "utan namn")))
        for arbetsflode in _arbetsflodena()
        for jobbet, steg in _stegen(arbetsflode)
        if _sparar_token(steg)
    )


@pytest.mark.scenario("002", "us6_s8")
def test_002_us6_s8_utcheckningarna_sparar_inte_token_utom_undantagen() -> None:
    utan_undantag = _utcheckningarna_som_sparar_token() - Counter(UNDANTAG.keys())

    assert sorted(utan_undantag) == []


def test_varje_undantag_behovs_fortfarande() -> None:
    onodiga = Counter(UNDANTAG.keys()) - _utcheckningarna_som_sparar_token()

    assert sorted(onodiga) == []
