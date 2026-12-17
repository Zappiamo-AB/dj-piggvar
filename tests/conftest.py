"""Gemensamt för alla tester: loggposterna från `djpiggvar`, kontrasten mellan två färger
enligt WCAG 2.1 och länkarnas regler i CSS (FR-058, US3-9)."""

import logging
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass

import pytest

Rgb = tuple[int, int, int]
Kontrast = Callable[[Rgb, Rgb], float]


def _linjar(kanal: int) -> float:
    """En färgkanal 0–255 som linjärt ljus, enligt definitionen av relativ luminans."""
    andel = kanal / 255
    if andel <= 0.04045:
        return andel / 12.92
    return float(((andel + 0.055) / 1.055) ** 2.4)


def _luminans(farg: Rgb) -> float:
    rod, gron, bla = (_linjar(kanal) for kanal in farg)
    return 0.2126 * rod + 0.7152 * gron + 0.0722 * bla


def kontrastforhallande(forgrund: Rgb, bakgrund: Rgb) -> float:
    """Kontrasten mellan två färger, från 1 (samma) till 21 (svart mot vitt)."""
    ljusast, morkast = sorted([_luminans(forgrund), _luminans(bakgrund)], reverse=True)
    return (ljusast + 0.05) / (morkast + 0.05)


def fran_hex(hex_farg: str) -> Rgb:
    """`#3f7a14` blir (63, 122, 20)."""
    siffror = hex_farg.lstrip("#")
    return (int(siffror[0:2], 16), int(siffror[2:4], 16), int(siffror[4:6], 16))


@dataclass(frozen=True)
class CssRegel:
    """En regel i en CSS-fil: en selektor (utan kommatecken) och regelns deklarationer."""

    selektor: str
    deklarationer: str


def las_css_regler(css: str) -> list[CssRegel]:
    """Varje selektor i filen med sina deklarationer. Regler i `@media` räknas med."""
    utan_kommentarer = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    regler = []
    for selektorer, deklarationer in re.findall(r"([^{}]+)\{([^{}]*)\}", utan_kommentarer):
        regler += [CssRegel(s.strip(), deklarationer) for s in selektorer.split(",")]
    return regler


def ar_lankselektor(selektor: str) -> bool:
    """Selektorn väljer länkar: sista ledet är elementet `a` eller klassen `.dp-link`."""
    sista_ledet = re.split(r"[\s>+~]+", selektor)[-1]
    return (
        re.match(r"(?::where\(|:is\()?(?:a(?![\w-])|\.dp-link(?![\w-]))", sista_ledet) is not None
    )


@pytest.fixture(scope="session")
def css_regler() -> Callable[[str], list[CssRegel]]:
    return las_css_regler


@pytest.fixture(scope="session")
def lankselektor() -> Callable[[str], bool]:
    return ar_lankselektor


@pytest.fixture(scope="session")
def kontrast() -> Kontrast:
    """Kontrasten mellan förgrund och bakgrund som RGB, till exempel 4,96 för grön länk i Dag."""
    return kontrastforhallande


@pytest.fixture(scope="session")
def hex_till_rgb() -> Callable[[str], Rgb]:
    return fran_hex


@pytest.fixture
def djpiggvar_loggposter(caplog: pytest.LogCaptureFixture) -> Iterator[pytest.LogCaptureFixture]:
    """Loggposterna från loggaren `djpiggvar` på nivån INFO, i `caplog.records`.

    Loggaren skickar inte posterna vidare till rotloggaren (T257), så caplog fångar dem
    bara när dess hanterare sitter på loggaren själv.
    """
    loggare = logging.getLogger("djpiggvar")
    loggare.addHandler(caplog.handler)
    with caplog.at_level(logging.INFO, logger="djpiggvar"):
        yield caplog
    loggare.removeHandler(caplog.handler)
