"""Dagens datum i Europe/Stockholm (US1-10)."""

from datetime import UTC, datetime, timedelta

from djpiggvar.gemensamt.adaptrar.klocka import STOCKHOLM, idag_i_stockholm


def test_idag_ar_datumet_i_stockholm() -> None:
    fore = datetime.now(STOCKHOLM).date()
    idag = idag_i_stockholm()
    efter = datetime.now(STOCKHOLM).date()
    assert fore <= idag <= efter


def test_tidszonen_har_sommartid() -> None:
    midsommar = datetime(2027, 6, 25, 12, tzinfo=UTC).astimezone(STOCKHOLM)
    assert midsommar.utcoffset() == timedelta(hours=2)
