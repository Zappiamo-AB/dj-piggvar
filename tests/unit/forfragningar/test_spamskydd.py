"""Skyddet mot missbruk för förfrågningar (T067, research R7, data-model §6).

Honeypot: ett ifyllt fält `webbplats` betyder spam. Begränsningar: högst 5 förfrågningar
per IP-adress och timme, 20 per IP-adress och dygn och 3 per e-postadress och dygn.
"""

from datetime import UTC, datetime, timedelta

import pytest

from djpiggvar.forfragningar import (
    EPOST_DYGN,
    IP_DYGN,
    IP_TIMME,
    Avsandare,
    ar_honeypot_ifylld,
    overskriden_regel,
)
from djpiggvar.gemensamt.adaptrar.minne_begransning import MinnesBegransning
from djpiggvar.gemensamt.tillampning.begransning import Regel

NU = datetime(2027, 6, 14, 20, 35, tzinfo=UTC)
AVSANDARE = Avsandare(ip="198.51.100.10", epost="testa@exempel.se")


def _skicka(
    raknare: MinnesBegransning, antal: int, avsandare: Avsandare = AVSANDARE
) -> list[Regel | None]:
    """Skickar `antal` förfrågningar med en minut emellan och svarar med regeln som stoppade."""
    return [overskriden_regel(raknare, avsandare, NU + timedelta(minutes=i)) for i in range(antal)]


def test_reglerna_enligt_research_r7() -> None:
    assert Regel("ip_timme", 5, "timme") == IP_TIMME
    assert Regel("ip_dygn", 20, "dygn") == IP_DYGN
    assert Regel("epost_dygn", 3, "dygn") == EPOST_DYGN


@pytest.mark.parametrize(
    ("webbplats", "ifylld"), [("", False), ("   ", False), ("https://x.se", True)]
)
def test_honeypot_ar_ifylld_bara_med_text(webbplats: str, ifylld: bool) -> None:
    assert ar_honeypot_ifylld(webbplats) is ifylld


def test_tre_forfragningar_fran_samma_epost_per_dygn_gar_igenom() -> None:
    assert _skicka(MinnesBegransning(), 3) == [None, None, None]


def test_den_fjarde_fran_samma_epost_samma_dygn_stoppas() -> None:
    assert _skicka(MinnesBegransning(), 4)[-1] == EPOST_DYGN


def test_epostadressen_raknas_utan_versaler() -> None:
    raknare = MinnesBegransning()
    _skicka(raknare, 3)
    andra = Avsandare(ip="203.0.113.7", epost="TESTA@Exempel.se")
    assert overskriden_regel(raknare, andra, NU) == EPOST_DYGN


def test_den_sjatte_fran_samma_ip_samma_timme_stoppas() -> None:
    raknare = MinnesBegransning()
    stopp = [
        overskriden_regel(raknare, Avsandare(ip=AVSANDARE.ip, epost=f"person{i}@exempel.se"), NU)
        for i in range(6)
    ]
    assert stopp == [None] * 5 + [IP_TIMME]


def test_den_tjugoforsta_fran_samma_ip_samma_dygn_stoppas() -> None:
    raknare = MinnesBegransning()
    stopp = [
        overskriden_regel(
            raknare,
            Avsandare(ip=AVSANDARE.ip, epost=f"person{i}@exempel.se"),
            NU.replace(hour=i // 5),
        )
        for i in range(21)
    ]
    assert stopp == [None] * 20 + [IP_DYGN]


def test_ett_nytt_dygn_borjar_om_raknandet() -> None:
    raknare = MinnesBegransning()
    _skicka(raknare, 4)
    assert overskriden_regel(raknare, AVSANDARE, NU + timedelta(days=1)) is None
