"""Röktester mot en driftsatt sajt (quickstart.md §9, T150).

Körs med adressen till sajten, till exempel teststegets distribution:
`uv run pytest tests/smoke --base-url https://test.djpiggvar.zappiamo.se --testmiljo`.
Utan --base-url hoppas testerna över, så att `pytest` utan argument inte går mot nätet.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from djpiggvar.ingangar.sokvagar import BAS_URL
from sajt import Sajt


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--testmiljo",
        action="store_true",
        help="Adressen är teststeget: kontrollera också att sökmotorer stängs ute",
    )


@pytest.fixture
def sajt(base_url: str | None) -> Sajt:
    if not base_url:
        pytest.skip("Röktesterna behöver --base-url")
    return Sajt(base_url)


@pytest.fixture
def produktionen(sajt: Sajt) -> Sajt:
    """Bara när --base-url är sajtens adress, inte testmiljön eller CloudFronts egen adress."""
    if sajt.adress != BAS_URL:
        pytest.skip(f"Gäller bara produktionen (--base-url {BAS_URL})")
    return sajt


@pytest.fixture
def testsajt(sajt: Sajt, pytestconfig: pytest.Config) -> Sajt:
    if not pytestconfig.getoption("--testmiljo"):
        pytest.skip("Gäller bara teststeget (--testmiljo)")
    return sajt
