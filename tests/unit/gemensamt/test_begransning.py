"""Begränsning av anrop per avsändare (T049, research R7, data-model §6)."""

from datetime import UTC, datetime, timedelta, timezone

from djpiggvar.gemensamt.adaptrar.minne_begransning import MinnesBegransning
from djpiggvar.gemensamt.tillampning.begransning import PRIS_IP_TIMME, Regel, inom_gransen

NU = datetime(2027, 6, 14, 20, 35, tzinfo=UTC)


class Inspelning:
    """Sparar nycklarna och tiderna som begränsningen räknar med."""

    def __init__(self) -> None:
        self.anrop: list[tuple[str, int]] = []

    def oka(self, nyckel: str, radera_efter: int) -> int:
        self.anrop.append((nyckel, radera_efter))
        return len(self.anrop)


def test_prisforslag_far_120_anrop_per_ip_och_timme() -> None:
    assert Regel("pris_ip_timme", 120, "timme") == PRIS_IP_TIMME


def test_gransen_nas_efter_max_antal() -> None:
    raknare = MinnesBegransning()
    regel = Regel("test", 3, "timme")
    svar = [inom_gransen(raknare, regel, "198.51.100.10", NU) for _ in range(4)]
    assert svar == [True, True, True, False]


def test_avsandare_och_regler_raknas_var_for_sig() -> None:
    raknare = MinnesBegransning()
    regel = Regel("test", 1, "timme")
    assert inom_gransen(raknare, regel, "198.51.100.10", NU)
    assert inom_gransen(raknare, regel, "203.0.113.7", NU)
    assert inom_gransen(raknare, Regel("annan", 1, "timme"), "198.51.100.10", NU)
    assert not inom_gransen(raknare, regel, "198.51.100.10", NU)


def test_nytt_fonster_borjar_om_raknandet() -> None:
    raknare = MinnesBegransning()
    regel = Regel("test", 1, "timme")
    assert inom_gransen(raknare, regel, "198.51.100.10", NU)
    assert inom_gransen(raknare, regel, "198.51.100.10", NU + timedelta(hours=1))


def test_nyckeln_har_hash_och_timfonster_och_raderas_nar_timmen_ar_slut() -> None:
    inspelning = Inspelning()
    inom_gransen(inspelning, PRIS_IP_TIMME, "198.51.100.10", NU)
    nyckel, radera_efter = inspelning.anrop[0]
    regel, namn, hash_, fonster = nyckel.split("#")
    assert (regel, namn, fonster) == ("GRANS", "pris_ip_timme", "2027-06-14T20")
    assert len(hash_) == 64
    assert "198.51.100.10" not in nyckel
    assert radera_efter == int(datetime(2027, 6, 14, 21, tzinfo=UTC).timestamp())


def test_dygnsfonster_raknas_i_utc() -> None:
    inspelning = Inspelning()
    stockholm = timezone(timedelta(hours=2))
    inom_gransen(
        inspelning,
        Regel("ip_dygn", 20, "dygn"),
        "198.51.100.10",
        datetime(2027, 6, 15, 1, 0, tzinfo=stockholm),  # 23:00 UTC dagen före
    )
    nyckel, radera_efter = inspelning.anrop[0]
    assert nyckel.endswith("#2027-06-14")
    assert radera_efter == int(datetime(2027, 6, 15, tzinfo=UTC).timestamp())
