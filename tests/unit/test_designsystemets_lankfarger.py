"""Länkarnas kontrast i designsystemet (T253, FR-058, US3-9), utan webbläsare.

Färgerna som länkar får i `design-system/components/bundle.css` och `static/css/sajt.css`
(också vid hover) räknas mot bakgrunderna med värdena i `design-system/tokens.json`, i båda
temana. En länk prövas mot de bakgrunder den kan stå på (ägarens beslut 2026-12-17): en länk i
löptext mot `bg`, `surface` och `surface-raised`, menyns och sidfotens länkar bara mot `bg`.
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
LOPTEXTENS_BAKGRUNDER = ["bg", "surface", "surface-raised"]
MENYNS_OCH_SIDFOTENS_BAKGRUND = "bg"
MINSTA_KONTRAST = 4.5  # WCAG 2.1 AA, kriterium 1.4.3 (FR-058)
MENY_ELLER_SIDFOT = re.compile(r"\.dp-(?:nav|footer)(?:__[\w-]+)?(?![\w-])")

Urval = Callable[[str], bool]


def _fargtokens() -> dict[str, dict[str, str]]:
    """Varje färgtoken med sitt värde per tema, till exempel `{"bg": {"klubb": "#121417", …}}`."""
    data = json.loads(TOKENS.read_text(encoding="utf-8"))
    return {token["name"]: token["value"] for token in data["color"]["tokens"]}


def _farger_i(deklarationer: str) -> list[str]:
    """Tokens i `color:` (inte `background-color` eller `border-color`)."""
    return re.findall(r"(?<![\w-])color:\s*var\(--([\w-]+)\)", deklarationer)


def _i_meny_eller_sidfot(selektor: str) -> bool:
    """Selektorn väljer länkar i menyn (`.dp-nav`) eller sidfoten (`.dp-footer`)."""
    return MENY_ELLER_SIDFOT.search(selektor) is not None


def _i_loptext(selektor: str) -> bool:
    return not _i_meny_eller_sidfot(selektor)


@pytest.fixture(scope="module")
def lankfarger(css_regler: Callable, lankselektor: Urval) -> Callable[[Urval], list[str]]:
    """Tokens som länkreglerna i designsystemet och sajtens CSS ger texten, för ett urval av
    selektorer."""

    def farger(urval: Urval) -> list[str]:
        hittade: set[str] = set()
        for fil in CSS_FILER:
            for regel in css_regler(fil.read_text(encoding="utf-8")):
                if lankselektor(regel.selektor) and urval(regel.selektor):
                    hittade.update(_farger_i(regel.deklarationer))
        return sorted(hittade)

    return farger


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


@pytest.fixture(scope="module")
def for_lite_kontrast(
    kontrast_mellan_tokens: Callable[[str, str, str], float],
) -> Callable[[list[str], str, str], dict[str, float]]:
    """Färgerna som har under 4,5:1 mot bakgrunden i temat, med sin kontrast."""

    def under_gransen(farger: list[str], tema: str, bakgrund: str) -> dict[str, float]:
        kontraster = {farg: kontrast_mellan_tokens(tema, farg, bakgrund) for farg in farger}
        return {farg: round(v, 2) for farg, v in kontraster.items() if v < MINSTA_KONTRAST}

    return under_gransen


@pytest.mark.scenario("001", "us3_s9")
def test_us3_s9_lankstilen_har_designsystemets_grona_lankfarg(
    lankfarger: Callable[[Urval], list[str]],
) -> None:
    assert "green-text" in lankfarger(_i_loptext)


@pytest.mark.parametrize("bakgrund", LOPTEXTENS_BAKGRUNDER)
@pytest.mark.parametrize("tema", TEMAN)
@pytest.mark.scenario("001", "us3_s9")
def test_us3_s9_lankfarger_i_loptext_har_kontrast_mot_bakgrunden(
    lankfarger: Callable[[Urval], list[str]],
    for_lite_kontrast: Callable[[list[str], str, str], dict[str, float]],
    tema: str,
    bakgrund: str,
) -> None:
    farger = lankfarger(_i_loptext)
    assert farger, "inga länkfärger i löptext hittades"
    assert for_lite_kontrast(farger, tema, bakgrund) == {}, (
        f"Länkfärger i löptext under {MINSTA_KONTRAST}:1 mot {bakgrund} i {tema}"
    )


@pytest.mark.parametrize("tema", TEMAN)
@pytest.mark.scenario("001", "us3_s9")
def test_us3_s9_menyns_och_sidfotens_lankfarger_har_kontrast_mot_bg(
    lankfarger: Callable[[Urval], list[str]],
    for_lite_kontrast: Callable[[list[str], str, str], dict[str, float]],
    tema: str,
) -> None:
    farger = lankfarger(_i_meny_eller_sidfot)
    assert farger, "inga länkfärger i menyn eller sidfoten hittades"
    assert for_lite_kontrast(farger, tema, MENYNS_OCH_SIDFOTENS_BAKGRUND) == {}, (
        f"Menyns och sidfotens länkfärger under {MINSTA_KONTRAST}:1 mot bg i {tema}"
    )
