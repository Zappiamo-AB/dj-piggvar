"""Städsteget i testhjälpen mot Sanity tar bara bort testdokument äldre än ett dygn (T157,
research R31 punkt 3). Testinnehållet från `scripts/ladda_testinnehall.py` har inget prefix och
ska aldrig tas bort. Utan token, som i en körning från en fork eller av Dependabot där
hemligheten är en tom sträng, avbryts städningen med ett meddelande innan något anrop görs.
Prefixet har körningens id och försök, så att ett omförsök inte delar prefix med det första."""

import sys
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sanity"))

from klient import gamla_testdokument, korningens_prefix, main

NU = datetime(2026, 12, 27, 12, 0, tzinfo=UTC)
FOR_TVA_DYGN_SEDAN = "2026-12-25T11:00:00Z"
FOR_EN_TIMME_SEDAN = "2026-12-27T11:00:00Z"


@pytest.mark.parametrize("id_", ["test-123-dj-ny", "drafts.test-123-dj-utkast"])
def test_ett_gammalt_testdokument_tas_bort(id_: str) -> None:
    rader = [{"_id": id_, "_createdAt": FOR_TVA_DYGN_SEDAN}]

    assert gamla_testdokument(rader, NU) == [id_]


def test_ett_nytt_testdokument_ligger_kvar() -> None:
    """En körning som pågår har dokument som är yngre än ett dygn."""
    rader = [{"_id": "test-456-dj-ny", "_createdAt": FOR_EN_TIMME_SEDAN}]

    assert gamla_testdokument(rader, NU) == []


@pytest.mark.parametrize("id_", ["dj-stig", "start", "drafts.dj-stig", "fraga-1"])
def test_testinnehallet_tas_aldrig_bort(id_: str) -> None:
    rader = [{"_id": id_, "_createdAt": FOR_TVA_DYGN_SEDAN}]

    assert gamla_testdokument(rader, NU) == []


def test_korningens_prefix_borjar_med_test_och_slutar_med_bindestreck(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_RUN_ID", "12345")
    monkeypatch.delenv("GITHUB_RUN_ATTEMPT", raising=False)

    assert korningens_prefix() == "test-12345-"


def test_korningens_prefix_har_korningens_forsok(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ett omförsök av en körning har samma `GITHUB_RUN_ID` men ett nytt `GITHUB_RUN_ATTEMPT`."""
    monkeypatch.setenv("GITHUB_RUN_ID", "12345")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")

    assert korningens_prefix() == "test-12345-2-"


def _satt_token(monkeypatch: pytest.MonkeyPatch, token: str | None) -> None:
    """Sätter `SANITY_TEST_TOKEN`, eller tar bort den när `token` är `None`."""
    monkeypatch.delenv("SANITY_TEST_TOKEN", raising=False)
    if token is not None:
        monkeypatch.setenv("SANITY_TEST_TOKEN", token)


def _inget_anrop(*_: object, **__: object) -> None:
    raise AssertionError("Städningen anropade Sanity utan token.")


@pytest.mark.parametrize("token", ["", None], ids=["tom", "saknas"])
def test_stadningen_utan_token_avbryts_med_variabelns_namn(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], token: str | None
) -> None:
    monkeypatch.setenv("SANITY_PROJEKT_ID", "abc123xy")
    _satt_token(monkeypatch, token)
    monkeypatch.setattr(urllib.request, "urlopen", _inget_anrop)

    assert main(["stada"]) == 1
    assert "SANITY_TEST_TOKEN" in capsys.readouterr().err
