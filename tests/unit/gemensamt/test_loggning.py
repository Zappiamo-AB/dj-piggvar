"""Strukturerade loggar utan personuppgifter (constitution, Säkerhet)."""

import json
import logging
from collections.abc import Iterator

import pytest

from djpiggvar.gemensamt.adaptrar.loggning import JsonFormat, logga


@pytest.fixture
def rotloggaren_pa_warning() -> Iterator[None]:
    """Rotloggaren på nivån WARNING, som Lambdas Python-runtime sätter den (T257)."""
    rot = logging.getLogger()
    tidigare = rot.level
    rot.setLevel(logging.WARNING)
    yield
    rot.setLevel(tidigare)


def test_t257_info_poster_slapps_igenom_nar_rotloggaren_har_niva_warning(
    caplog: pytest.LogCaptureFixture, rotloggaren_pa_warning: None
) -> None:
    logga("mejl_skickat", referens="DP-7K3M9Q")
    assert [(post.getMessage(), post.levelname) for post in caplog.records] == [
        ("mejl_skickat", "INFO")
    ]


def test_loggrad_ar_json_med_handelse_och_falt(caplog: pytest.LogCaptureFixture) -> None:
    caplog.handler.setFormatter(JsonFormat())
    with caplog.at_level(logging.INFO):
        logga("forfragan_sparad", referens="DP-7K3M9Q")
    rad = json.loads(caplog.handler.format(caplog.records[-1]))
    assert rad["handelse"] == "forfragan_sparad"
    assert rad["referens"] == "DP-7K3M9Q"
    assert rad["niva"] == "INFO"


@pytest.mark.parametrize("falt", ["namn", "epost", "telefon", "adress", "fritext"])
def test_personuppgifter_kan_inte_loggas(falt: str) -> None:
    with pytest.raises(ValueError, match="personuppgift"):
        logga("forfragan_sparad", **{falt: "hemligt"})
