"""CodeScenes grindar står som kod i `.codescene/custom-quality-gates.json` (T361, research R58).

CodeScene läser filen från grenen som granskas. Filen har nycklarna `usage` och `rule_sets`.
Varje regelverk i `rule_sets` har ett sökvägsfilter `matching_content_path` (glob) och
`quality_gates`. Det första regelverket som matchar en sökväg gäller, och matchar inget stängs
alla grindar av. Regelverket som fångar alla sökvägar skrivs `**/*`.

Proven läser filen som den ligger i repot. De visar att det sista regelverket fångar alla
sökvägar, att varje grind där har läget i tabellen i R58 punkt 1, och att inget regelverk före
det har andra grindar, så att samma grindar gäller vilket regelverk som än matchar först.
"""

import json
from pathlib import Path
from typing import Any

import pytest

ROT = Path(__file__).resolve().parents[2]
GRINDFILEN = ROT / ".codescene" / "custom-quality-gates.json"
ALLA_SOKVAGAR = "**/*"

# R58 punkt 1, tabellen med grindarna och lägena.
GRINDARNA = {
    "critical_health_rules": True,
    "new_code_health": True,
    "hotspot_decline": True,
    "advisory_health_rules": False,
    "refactoring_goals": False,
    "supervise_goals": False,
    "codeowners_for_critical_code": False,
}


def _grindfilen() -> Any:
    """Grindfilen tolkad som JSON."""
    return json.loads(GRINDFILEN.read_text(encoding="utf-8"))


def _regelverken() -> list[dict[str, Any]]:
    """Regelverken i grindfilen, i den ordning CodeScene prövar dem."""
    return _grindfilen()["rule_sets"]


def _sista_regelverket() -> dict[str, Any]:
    """Regelverket som gäller när inget före det matchar."""
    return _regelverken()[-1]


def test_grindfilen_finns() -> None:
    assert GRINDFILEN.is_file()


def test_grindfilen_ar_json_med_usage_och_regelverk() -> None:
    grindfilen = _grindfilen()

    assert isinstance(grindfilen["usage"], str)
    assert isinstance(grindfilen["rule_sets"], list)
    assert grindfilen["rule_sets"], "rule_sets är tom, och då stängs alla grindar av"


def test_sista_regelverket_galler_alla_sokvagar() -> None:
    assert _sista_regelverket()["matching_content_path"] == ALLA_SOKVAGAR


@pytest.mark.parametrize(("grind", "lage"), GRINDARNA.items())
def test_grinden_har_laget_i_r58(grind: str, lage: bool) -> None:
    assert _sista_regelverket()["quality_gates"].get(grind) is lage


def test_regelverket_har_bara_grindarna_i_r58() -> None:
    assert set(_sista_regelverket()["quality_gates"]) == set(GRINDARNA)


def test_inget_regelverk_har_andra_grindar_an_r58() -> None:
    avvikande = [r for r in _regelverken() if r.get("quality_gates") != GRINDARNA]
    assert avvikande == []
