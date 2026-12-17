"""Fixturer för alla tester."""

import logging
from collections.abc import Iterator

import pytest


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
