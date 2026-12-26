"""Städsteget i testhjälpen mot Sanity tar bara bort testdokument äldre än ett dygn (T157,
research R31 punkt 3). Testinnehållet från `scripts/ladda_testinnehall.py` har inget prefix och
ska aldrig tas bort."""

import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sanity"))

from klient import gamla_testdokument, korningens_prefix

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

    assert korningens_prefix() == "test-12345-"
