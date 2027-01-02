"""Textstilarna för brödtext, ingress och formulärvärden i designsystemets tokens (T462, R65)."""

import json
import re
from pathlib import Path

import pytest

DESIGNSYSTEM = Path(__file__).resolve().parents[2] / "design-system"

TEXTSTILAR = {
    "lead": ("20px", "1.55"),
    "body": ("18px", "1.6"),
    "ui": ("16px", "1.5"),
}


def _stilar_i_css() -> dict[str, tuple[str, str]]:
    """`--text-body: 400 18px/1.6 var(…)` blir `{"body": ("18px", "1.6")}`."""
    css = (DESIGNSYSTEM / "tokens.css").read_text(encoding="utf-8")
    stilar = re.findall(r"--text-([\w-]+):\s*\d+ ([\d.]+px)/([\d.]+) ", css)
    return {namn: (storlek, rad) for namn, storlek, rad in stilar}


def _stilar_i_json() -> dict[str, tuple[str, str]]:
    tokens = json.loads((DESIGNSYSTEM / "tokens.json").read_text(encoding="utf-8"))
    return {
        stil["name"]: (stil["fontSize"], str(stil["lineHeight"]))
        for grupp in tokens["type"]["groups"]
        for stil in grupp["styles"]
    }


@pytest.mark.parametrize("namn", TEXTSTILAR)
def test_t462_textstilen_har_storleken_i_css_och_json(namn: str) -> None:
    assert _stilar_i_css().get(namn) == TEXTSTILAR[namn]
    assert _stilar_i_json().get(namn) == TEXTSTILAR[namn]
