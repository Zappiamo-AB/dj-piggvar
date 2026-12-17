"""Länkarnas kontrast i designsystemet (T253, FR-058, US3-9), utan webbläsare.

Färgerna som länkar får i `design-system/components/bundle.css` och `static/css/sajt.css`
(länken i löptext, menyn och sidfoten, också vid hover) räknas mot bakgrunderna `bg`,
`surface` och `surface-raised` med värdena i `design-system/tokens.json`, i båda temana.
"""

import json
import re
from collections.abc import Callable
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
TOKENS = ROT / "design-system" / "tokens.json"
CSS_FILER = [
    ROT / "design-system" / "components" / "bundle.css",
    ROT / "static" / "css" / "sajt.css",
]
TEMAN = ["klubb", "dag"]
BAKGRUNDER = ["bg", "surface", "surface-raised"]
MINSTA_KONTRAST = 4.5  # WCAG 2.1 AA, kriterium 1.4.3 (FR-058)


def _fargtokens() -> dict[str, dict[str, str]]:
    """Varje färgtoken med sitt värde per tema, till exempel `{"bg": {"klubb": "#121417", …}}`."""
    data = json.loads(TOKENS.read_text(encoding="utf-8"))
    return {token["name"]: token["value"] for token in data["color"]["tokens"]}


def _farger_i(deklarationer: str) -> list[str]:
    """Tokens i `color:` (inte `background-color` eller `border-color`)."""
    return re.findall(r"(?<![\w-])color:\s*var\(--([\w-]+)\)", deklarationer)


@pytest.fixture(scope="module")
def lankfarger(css_regler: Callable, lankselektor: Callable[[str], bool]) -> list[str]:
    """Tokens som någon länkregel i designsystemet eller sajtens CSS ger texten."""
    farger: set[str] = set()
    for fil in CSS_FILER:
        for regel in css_regler(fil.read_text(encoding="utf-8")):
            if lankselektor(regel.selektor):
                farger.update(_farger_i(regel.deklarationer))
    return sorted(farger)


def test_us3_s9_lankstilen_har_designsystemets_grona_lankfarg(lankfarger: list[str]) -> None:
    assert "green-text" in lankfarger


@pytest.fixture(scope="module")
def kontrast_mellan_tokens(
    kontrast: Callable, hex_till_rgb: Callable
) -> Callable[[str, str, str], float]:
    """Kontrasten mellan två färgtokens i ett tema, till exempel ("dag", "green-text", "bg")."""
    tokens = _fargtokens()

    def rakna(tema: str, forgrund: str, bakgrund: str) -> float:
        varde: float = kontrast(
            hex_till_rgb(tokens[forgrund][tema]), hex_till_rgb(tokens[bakgrund][tema])
        )
        return varde

    return rakna


@pytest.mark.parametrize("bakgrund", BAKGRUNDER)
@pytest.mark.parametrize("tema", TEMAN)
def test_us3_s9_lankfargerna_har_kontrast_mot_bakgrunden(
    lankfarger: list[str], tema: str, bakgrund: str, kontrast_mellan_tokens: Callable
) -> None:
    kontraster = {farg: kontrast_mellan_tokens(tema, farg, bakgrund) for farg in lankfarger}
    for_lite = {
        farg: round(varde, 2) for farg, varde in kontraster.items() if varde < MINSTA_KONTRAST
    }
    assert for_lite == {}, f"Länkfärger under {MINSTA_KONTRAST}:1 mot {bakgrund} i {tema}"
