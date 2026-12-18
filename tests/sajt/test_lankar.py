"""Länkarna i den byggda sajten (T253, FR-058, US3-9), utan webbläsare.

Ingen länk får visas med webbläsarens förvalda färger. Länkar utan egen komponent (i löptext,
i CMS-text och i formuläret) får designsystemets länkstil från en grundregel i CSS:en som
sidorna läser in: färgen `--green-text` och understrykning.
"""

import re
from collections.abc import Callable
from pathlib import Path

import pytest

CSS_FILER = ["css/bundle.css", "css/sajt.css"]


def _ar_grundregel(selektor: str) -> bool:
    """En regel för elementet `a`, inte bara för länkar i en komponent som `.dp-nav a`."""
    *fore, sista_ledet = re.split(r"[\s>+~]+", selektor)
    for_elementet_a = re.match(r"(?::where\(|:is\()?a(?![\w-])", sista_ledet) is not None
    return for_elementet_a and ".dp-" not in " ".join(fore)


def _ger_lankstilen(deklarationer: str) -> bool:
    gron = re.search(r"(?<![\w-])color:\s*var\(--green-text\)", deklarationer)
    return gron is not None and "underline" in deklarationer


@pytest.fixture(scope="module")
def grundregler(dist: Path, css_regler: Callable) -> list:
    regler = []
    for fil in CSS_FILER:
        regler += css_regler((dist / fil).read_text(encoding="utf-8"))
    return [regel for regel in regler if _ar_grundregel(regel.selektor)]


def _lankar_utan_klass(html_sidor: dict[str, str]) -> list[str]:
    return [
        f"{sida}: {lank}"
        for sida, html in html_sidor.items()
        for lank in re.findall(r"<a\b(?![^>]*\bclass=)[^>]*>", html)
    ]


def test_us3_s9_sidorna_laser_in_designsystemets_css(html_sidor: dict[str, str]) -> None:
    for sida, html in html_sidor.items():
        for fil in CSS_FILER:
            assert f'href="/{fil}"' in html, f"{sida} saknar /{fil}"


def test_us3_s9_ingen_lank_star_utan_stil(grundregler: list, html_sidor: dict[str, str]) -> None:
    """Grundregeln ger varje länk designsystemets länkstil, så länge en komponent inte ger en
    egen. Utan den får länkarna nedan webbläsarens blå färg."""
    lankstil = [regel.selektor for regel in grundregler if _ger_lankstilen(regel.deklarationer)]
    assert lankstil, "ingen grundregel för länkar med --green-text och understrykning:\n" + (
        "\n".join(_lankar_utan_klass(html_sidor))
    )
