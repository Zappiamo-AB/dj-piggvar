"""Spårljuset (research R28): en prisförfrågan ger grundpaketet. Ersätts av US1:s tester."""

from datetime import date, time

from djpiggvar.prissattning import Prisforfragan, berakna_prisforslag


def test_en_prisforfragan_ger_grundpaketet_5000_kr_inklusive_moms() -> None:
    forfragan = Prisforfragan(
        eventtyp="privatfest",
        datum=date(2027, 6, 12),
        starttid=time(20, 0),
        timmar=3,
        postnummer="58222",
        tillval=frozenset(),
    )
    forslag = berakna_prisforslag(forfragan)
    assert forslag.summa_inkl_moms == 5000
    assert forslag.moms == 1000
    assert [rad.typ for rad in forslag.rader] == ["grundpaket"]
