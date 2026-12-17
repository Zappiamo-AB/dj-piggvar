"""Strukturerade loggar utan personuppgifter (constitution, Säkerhet)."""

import io
import json
import logging
from collections.abc import Iterator

import pytest

from djpiggvar.gemensamt.adaptrar.loggning import LOGGARE, JsonFormat, logga


@pytest.fixture
def rotloggaren_pa_warning() -> Iterator[None]:
    """Rotloggaren på nivån WARNING, som Lambdas Python-runtime sätter den (T257)."""
    rot = logging.getLogger()
    tidigare = rot.level
    rot.setLevel(logging.WARNING)
    yield
    rot.setLevel(tidigare)


def _loggarens_stromhanterare() -> logging.StreamHandler:  # type: ignore[type-arg]
    """Hanteraren som skriver loggaren `djpiggvar`s rader till en ström (stdout eller stderr)."""
    hanterare = [h for h in LOGGARE.handlers if type(h) is logging.StreamHandler]
    assert len(hanterare) == 1, "loggaren djpiggvar ska ha en egen StreamHandler (T257)"
    return hanterare[0]


@pytest.fixture
def utskrift(rotloggaren_pa_warning: None) -> Iterator[io.StringIO]:
    """Det loggaren skriver ut, med rotloggaren på WARNING som i Lambda (T257)."""
    hanterare = _loggarens_stromhanterare()
    fangad = io.StringIO()
    tidigare = hanterare.setStream(fangad)
    yield fangad
    hanterare.setStream(tidigare)


def _utskrivna_rader(utskrift: io.StringIO) -> list[dict[str, object]]:
    return [json.loads(rad) for rad in utskrift.getvalue().splitlines()]


def test_t257_loggraden_ar_json_med_handelse_och_falt_nar_rotloggaren_har_niva_warning(
    utskrift: io.StringIO,
) -> None:
    logga("mejl_sandningsfel", referens="DP-7K3M9Q", orsak="AccessDenied")

    assert _utskrivna_rader(utskrift) == [
        {
            "niva": "INFO",
            "handelse": "mejl_sandningsfel",
            "referens": "DP-7K3M9Q",
            "orsak": "AccessDenied",
        }
    ]


def test_t257_loggraden_skrivs_inte_ocksa_via_rotloggaren(
    utskrift: io.StringIO, caplog: pytest.LogCaptureFixture
) -> None:
    """caplog sitter på rotloggaren, som Lambdas egen hanterare gör."""
    logga("mejl_sandningsfel", referens="DP-7K3M9Q", orsak="AccessDenied")

    assert len(_utskrivna_rader(utskrift)) == 1
    assert caplog.records == []


def test_loggrad_ar_json_med_handelse_och_falt(
    djpiggvar_loggposter: pytest.LogCaptureFixture,
) -> None:
    djpiggvar_loggposter.handler.setFormatter(JsonFormat())
    logga("forfragan_sparad", referens="DP-7K3M9Q")
    rad = json.loads(djpiggvar_loggposter.handler.format(djpiggvar_loggposter.records[-1]))
    assert rad["handelse"] == "forfragan_sparad"
    assert rad["referens"] == "DP-7K3M9Q"
    assert rad["niva"] == "INFO"


@pytest.mark.parametrize("falt", ["namn", "epost", "telefon", "adress", "fritext"])
def test_personuppgifter_kan_inte_loggas(falt: str) -> None:
    with pytest.raises(ValueError, match="personuppgift"):
        logga("forfragan_sparad", **{falt: "hemligt"})
