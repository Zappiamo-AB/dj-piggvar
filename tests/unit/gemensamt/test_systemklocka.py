"""Systemklockan, adaptern för porten Klocka (T070, ordlistan: Klocka)."""

from datetime import UTC, datetime, timedelta

from djpiggvar.gemensamt.adaptrar.klocka import Systemklocka
from djpiggvar.gemensamt.tillampning.klocka import Klocka


def test_systemklockan_ger_tiden_nu_i_utc() -> None:
    klocka: Klocka = Systemklocka()
    fore = datetime.now(UTC)
    nu = klocka.nu()
    efter = datetime.now(UTC)
    assert nu.utcoffset() == timedelta(0)
    assert fore <= nu <= efter
