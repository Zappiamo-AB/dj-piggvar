"""Granskaren i CI får jobbets token (T312, research R45 punkt 1).

`anthropics/claude-code-action` byter annars jobbets OIDC-token mot en token för Claude-appen,
som har appens rätter i repot. Med `github_token: ${{ github.token }}` avgör arbetsflödets
`permissions:` vad granskarens `gh` får göra: läsning, och skrivrätt bara till PR:ens
kommentarer. Då behövs inte `id-token: write`.

Prövas på riktigt vid agentgranskningen av PR:en, och utfallet skrivs i R45.
"""

from pathlib import Path
from typing import Any

import pytest
import yaml

ROT = Path(__file__).resolve().parents[2]
AGENTGRANSKNINGEN = ROT / ".github" / "workflows" / "agentgranskning.yml"

JOBBETS_TOKEN = "${{ github.token }}"


def _flodet() -> dict[str, Any]:
    return yaml.safe_load(AGENTGRANSKNINGEN.read_text(encoding="utf-8"))


def _granskarens_steg() -> list[dict[str, Any]]:
    stegen = [steg for jobb in _flodet()["jobs"].values() for steg in jobb.get("steps", [])]
    return [
        steg
        for steg in stegen
        if str(steg.get("uses", "")).startswith("anthropics/claude-code-action@")
    ]


def _ratterna() -> list[dict[str, str]]:
    """Blocken `permissions:` i arbetsflödet: det gemensamma och jobbens egna."""
    flodet = _flodet()
    jobbens = [jobb.get("permissions", {}) for jobb in flodet["jobs"].values()]
    return [flodet.get("permissions", {}), *jobbens]


def _skrivratter(ratter: dict[str, str]) -> list[str]:
    return sorted(namn for namn, niva in ratter.items() if niva == "write")


def test_agentgranskningen_har_ett_steg_for_granskaren() -> None:
    assert _granskarens_steg()


@pytest.mark.parametrize("steget", _granskarens_steg())
def test_granskaren_far_jobbets_token(steget: dict[str, Any]) -> None:
    assert steget.get("with", {}).get("github_token") == JOBBETS_TOKEN


@pytest.mark.parametrize("ratter", _ratterna())
def test_arbetsflodet_ber_inte_om_en_oidc_token(ratter: dict[str, str]) -> None:
    assert "id-token" not in ratter


def test_jobbets_token_far_bara_skriva_till_pr_ens_kommentarer() -> None:
    assert _skrivratter(_flodet().get("permissions", {})) == ["pull-requests"]
