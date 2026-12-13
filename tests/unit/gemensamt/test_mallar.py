"""Den delade Jinja2-miljön och filtren för belopp och datum."""

from datetime import UTC, date, datetime, time
from pathlib import Path

import pytest

from djpiggvar.gemensamt.adaptrar.mallar import (
    datum,
    klockslag,
    kronor,
    skapa_miljo,
    tidsintervall,
)


@pytest.mark.parametrize(
    ("tid", "text"),
    [
        (datetime(2027, 1, 15, 13, 3, tzinfo=UTC), "14.03"),
        (datetime(2027, 7, 15, 12, 3, tzinfo=UTC), "14.03"),
        (datetime(2027, 7, 15, 22, 5, tzinfo=UTC), "00.05"),
    ],
    ids=["vintertid", "sommartid", "efter_midnatt"],
)
def test_klockslag_i_svensk_tid_som_i_kontraktet(tid: datetime, text: str) -> None:
    """Formatet i exemplet i MojligDubblett.meddelande: "kl. 14.03" (FR-056)."""
    assert klockslag(tid) == text


@pytest.mark.parametrize(
    ("belopp", "text"),
    [(0, "0 kr"), (625, "625 kr"), (5000, "5 000 kr"), (9375, "9 375 kr"), (125000, "125 000 kr")],
)
def test_kronor_med_mellanslag_som_tusentalsavgransare(belopp: int, text: str) -> None:
    assert kronor(belopp) == text


def test_datum_med_veckodag_och_kort_manad() -> None:
    assert datum(date(2027, 6, 14)) == "mån 14 jun 2027"


def test_tidsintervall_over_midnatt() -> None:
    assert tidsintervall(time(20, 0), 5) == "20:00–01:00"


def test_miljon_escapar_html(tmp_path: Path) -> None:
    (tmp_path / "x.html.j2").write_text("{{ v }}", encoding="utf-8")
    miljo = skapa_miljo(tmp_path)
    assert miljo.get_template("x.html.j2").render(v="<b>") == "&lt;b&gt;"
    assert "kronor" in miljo.filters
