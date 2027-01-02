"""Lambdorna klarar sig utan CMS:et (T156, FR-031, US4-8).

API:t, utskicket och trafikvakten importerar aldrig Innehåll, så att kalkylatorn,
bokningsförfrågan och vakten fungerar när redigeringsverktyget inte går att nå. Ett
kontrakt i import-linter i pyproject.toml förbjuder importen, och
`test_projektets_kontrakt_haller` i test_kontrakt.py kör kontrakten.
"""

import tomllib
from pathlib import Path
from typing import Any

import pytest

ROT = Path(__file__).resolve().parents[2]
LAMBDORNA = [
    "djpiggvar.ingangar.lambda_api",
    "djpiggvar.ingangar.lambda_utskick",
    "djpiggvar.ingangar.lambda_trafikvakt",
]
INNEHALL = "djpiggvar.innehall"


def _kontrakten() -> list[dict[str, Any]]:
    with (ROT / "pyproject.toml").open("rb") as fil:
        return list(tomllib.load(fil)["tool"]["importlinter"]["contracts"])


def _forbjuder_innehall_for(kontrakt: dict[str, Any], lambda_modul: str) -> bool:
    return (
        kontrakt.get("type") == "forbidden"
        and lambda_modul in kontrakt.get("source_modules", [])
        and INNEHALL in kontrakt.get("forbidden_modules", [])
    )


@pytest.mark.scenario("001", "us4_s8")
@pytest.mark.parametrize("lambda_modul", LAMBDORNA)
def test_us4_s8_ett_kontrakt_forbjuder_lambdan_att_importera_innehall(lambda_modul: str) -> None:
    kontrakt = [k for k in _kontrakten() if _forbjuder_innehall_for(k, lambda_modul)]

    assert kontrakt != [], f"inget kontrakt förbjuder {lambda_modul} att importera {INNEHALL}"
