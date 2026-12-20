"""Länkarna i den byggda sajten (T253, FR-058, US3-9), utan webbläsare.

Ingen länk får visas med webbläsarens förvalda färger. Länkar utan egen komponent (i löptext,
i CMS-text och i formuläret) får designsystemets länkstil från en grundregel i CSS:en som
sidorna läser in: färgen `--green-text` och understrykning.
"""

import re
from collections.abc import Callable
from html.parser import HTMLParser
from pathlib import Path

import pytest

CSS_FILER = ["css/bundle.css", "css/sajt.css"]
GRUNDREGELNS_KLASSER = {"dp", "dp-page"}  # :where(.dp a, .dp-page a) i bundle.css
TOMMA_ELEMENT = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta"}
TOMMA_ELEMENT |= {"source", "track", "wbr"}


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


class _LankarUtanForfader(HTMLParser):
    """Samlar länkar utan klass som inte står inuti ett element med `.dp` eller `.dp-page`."""

    def __init__(self) -> None:
        super().__init__()
        self.oppna: list[tuple[str, set[str]]] = []
        self.utan_forfader: list[str] = []

    def handle_starttag(self, tagg: str, attribut: list[tuple[str, str | None]]) -> None:
        klasser = dict(attribut).get("class")
        if self._ar_lank_utanfor_grundregeln(tagg, klasser):
            self.utan_forfader.append(self.get_starttag_text() or "<a>")
        if tagg not in TOMMA_ELEMENT:
            self.oppna.append((tagg, set((klasser or "").split())))

    def handle_endtag(self, tagg: str) -> None:
        taggar = [oppen for oppen, _ in self.oppna]
        if tagg in taggar:
            del self.oppna[len(taggar) - 1 - taggar[::-1].index(tagg) :]

    def _ar_lank_utanfor_grundregeln(self, tagg: str, klasser: str | None) -> bool:
        lank_utan_klass = tagg == "a" and klasser is None
        return lank_utan_klass and not self._inom_grundregeln()

    def _inom_grundregeln(self) -> bool:
        return any(klasser & GRUNDREGELNS_KLASSER for _, klasser in self.oppna)


def _lankar_utanfor_grundregeln(html_sidor: dict[str, str]) -> list[str]:
    rader = []
    for sida, html in html_sidor.items():
        tolk = _LankarUtanForfader()
        tolk.feed(html)
        rader += [f"{sida}: {lank}" for lank in tolk.utan_forfader]
    return rader


@pytest.mark.scenario("001", "us3_s9")
def test_us3_s9_sidorna_laser_in_designsystemets_css(html_sidor: dict[str, str]) -> None:
    for sida, html in html_sidor.items():
        for fil in CSS_FILER:
            assert f'href="/{fil}"' in html, f"{sida} saknar /{fil}"


@pytest.mark.scenario("001", "us3_s9")
def test_us3_s9_ingen_lank_star_utan_stil(grundregler: list, html_sidor: dict[str, str]) -> None:
    """Grundregeln ger varje länk designsystemets länkstil, så länge en komponent inte ger en
    egen. Utan den får länkarna nedan webbläsarens blå färg."""
    lankstil = [regel.selektor for regel in grundregler if _ger_lankstilen(regel.deklarationer)]
    assert lankstil, "ingen grundregel för länkar med --green-text och understrykning:\n" + (
        "\n".join(_lankar_utan_klass(html_sidor))
    )
    utanfor = _lankar_utanfor_grundregeln(html_sidor)
    assert utanfor == [], "länkar utan klass utanför .dp och .dp-page:\n" + "\n".join(utanfor)
