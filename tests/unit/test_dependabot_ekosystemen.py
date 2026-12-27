"""Dependabot föreslår nya versioner för actions, npm och uv (T313, research R46 punkt 2).

`.github/dependabot.yml` har ekosystemen `github-actions`, `npm` och `uv`, med en PR per
ekosystem och vecka. `npm` och `uv` har en grupp var, så att veckans uppdateringar kommer i
en PR. Alla tre har `cooldown`: en version måste ha funnits några dagar innan den föreslås,
eftersom ett kapat paket oftast upptäcks inom den tiden. `npm` gäller både roten och Studio i
`cms/`, som har en egen `package-lock.json` (research R17 och R45).
"""

from pathlib import Path
from typing import Any

import pytest
import yaml

ROT = Path(__file__).resolve().parents[2]
DEPENDABOT = ROT / ".github" / "dependabot.yml"

EKOSYSTEMEN = ["github-actions", "npm", "uv"]
NYA_EKOSYSTEM = ["npm", "uv"]


def _posterna() -> list[dict[str, Any]]:
    return yaml.safe_load(DEPENDABOT.read_text(encoding="utf-8"))["updates"]


def _posten(ekosystem: str) -> dict[str, Any]:
    """Ekosystemets post i filen, eller en tom post om ekosystemet saknas."""
    traffar = [post for post in _posterna() if post["package-ecosystem"] == ekosystem]
    return traffar[0] if traffar else {}


def _dagarna(cooldown: dict[str, Any]) -> list[int]:
    """Antalen dagar i blocket `cooldown`, till exempel värdet för `default-days`."""
    return [varde for namn, varde in cooldown.items() if namn.endswith("-days")]


def test_dependabot_har_en_post_per_ekosystem() -> None:
    assert sorted(post["package-ecosystem"] for post in _posterna()) == EKOSYSTEMEN


@pytest.mark.parametrize("ekosystem", EKOSYSTEMEN)
def test_ekosystemet_far_forslag_varje_vecka(ekosystem: str) -> None:
    assert _posten(ekosystem).get("schedule", {}).get("interval") == "weekly"


@pytest.mark.parametrize("ekosystem", NYA_EKOSYSTEM)
def test_ekosystemet_har_en_grupp(ekosystem: str) -> None:
    assert len(_posten(ekosystem).get("groups", {})) == 1


@pytest.mark.parametrize("ekosystem", EKOSYSTEMEN)
def test_ekosystemet_har_cooldown_pa_minst_en_dag(ekosystem: str) -> None:
    dagarna = _dagarna(_posten(ekosystem).get("cooldown", {}))

    assert dagarna
    assert min(dagarna) >= 1


def _npm_katalogerna() -> list[str]:
    """Katalogerna som npm-posten gäller, med `directory` eller `directories`."""
    posten = _posten("npm")
    return [*posten.get("directories", []), *filter(None, [posten.get("directory")])]


@pytest.mark.parametrize("katalog", ["/", "/cms"])
def test_npm_far_forslag_for_roten_och_studio(katalog: str) -> None:
    assert katalog in _npm_katalogerna()
