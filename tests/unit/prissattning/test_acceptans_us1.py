"""Acceptansscenarierna i US1 genom användningsfallet (spec US1-1 till US1-10, T035,
US1-13, T263, och klubb utan tillval i US1-14 till US1-18, T326).

Beloppen kommer från tabellen i data-model §4. Kalkylatorn i webbläsaren prövas med samma
scenarier i tests/e2e/test_us1_kalkylator.py.
"""

from collections.abc import Callable
from datetime import date, timedelta

import pytest

from djpiggvar.prissattning.doman.kommuner import Kommunkoppling
from djpiggvar.prissattning.doman.modeller import (
    Faltfel,
    OgiltigPrisforfragan,
    Prisforfragan,
    Prisforslag,
)
from djpiggvar.prissattning.doman.regler import Prisregler
from djpiggvar.prissattning.tillampning.tjanst import Prisberakning

Fraga = Callable[..., Prisforfragan]


class Regelkalla:
    def __init__(self, regler: Prisregler) -> None:
        self._regler = regler

    def prisregler(self) -> Prisregler:
        return self._regler


class Kommunkalla:
    def __init__(self, kommuner: Kommunkoppling) -> None:
        self._kommuner = kommuner

    def kommunkoppling(self) -> Kommunkoppling:
        return self._kommuner


@pytest.fixture
def berakning(regler: Prisregler, kommuner: Kommunkoppling, idag: date) -> Prisberakning:
    return Prisberakning(Regelkalla(regler), Kommunkalla(kommuner), idag=lambda: idag)


def test_berakningen_ger_de_gallande_prisreglerna(
    berakning: Prisberakning, regler: Prisregler
) -> None:
    assert berakning.prisregler() is regler


def _belopp(forslag: Prisforslag) -> list[tuple[str, int | None]]:
    return [(rad.id, rad.belopp_inkl_moms) for rad in forslag.rader]


def _fel(berakning: Prisberakning, forfragan: Prisforfragan) -> tuple[Faltfel, ...]:
    with pytest.raises(OgiltigPrisforfragan) as fangat:
        berakning.rakna_ut(forfragan)
    return fangat.value.fel


@pytest.mark.scenario("001", "us1_s1")
def test_us1_s1_tre_timmar_i_linkoping(berakning: Prisberakning, fraga: Fraga) -> None:
    forslag = berakning.rakna_ut(fraga(timmar=3, postnummer="582 22"))
    assert forslag.summa_inkl_moms == 4000
    assert forslag.moms == 800
    assert _belopp(forslag) == [("grundpaket", 4000)]


@pytest.mark.scenario("001", "us1_s2")
def test_us1_s2_fem_timmar_med_toppar_och_baslada(berakning: Prisberakning, fraga: Fraga) -> None:
    forslag = berakning.rakna_ut(
        fraga(timmar=5, tillval=frozenset({"toppar", "baslada"}), postnummer="582 22")
    )
    assert _belopp(forslag) == [
        ("grundpaket", 4000),
        ("extra_timmar", 2000),
        ("toppar", 1250),
        ("baslada", 625),
    ]
    assert forslag.rader[1].antal == 2
    assert forslag.summa_inkl_moms == 7875


@pytest.mark.scenario("001", "us1_s3")
def test_us1_s3_resa_inom_ostergotland(berakning: Prisberakning, fraga: Fraga) -> None:
    forslag = berakning.rakna_ut(fraga(postnummer="602 22"))
    resa = forslag.rader[-1]
    assert (resa.typ, resa.text_id, resa.belopp_inkl_moms) == (
        "resa",
        "prisrader.resa_ostergotland",
        1250,
    )
    assert forslag.summa_inkl_moms == 5250


@pytest.mark.scenario("001", "us1_s4")
def test_us1_s4_goteborgsregionen_utan_tillval_ar_resan_0_kr(
    berakning: Prisberakning, fraga: Fraga
) -> None:
    forslag = berakning.rakna_ut(fraga(timmar=4, postnummer="431 30"))
    resa = forslag.rader[-1]
    assert (resa.typ, resa.id, resa.belopp_inkl_moms) == ("resa", "goteborgsregionen", 0)
    assert forslag.summa_inkl_moms == 5000


@pytest.mark.scenario("001", "us1_s5")
def test_us1_s5_frakt_av_utrustning_till_goteborgsregionen(
    berakning: Prisberakning, fraga: Fraga
) -> None:
    forslag = berakning.rakna_ut(fraga(tillval=frozenset({"toppar"}), postnummer="411 05"))
    resa = forslag.rader[-1]
    assert (resa.text_id, resa.belopp_inkl_moms) == ("prisrader.frakt_goteborgsregionen", 2500)
    assert forslag.summa_inkl_moms == 7750


@pytest.mark.scenario("001", "us1_s6")
def test_us1_s6_stockholm_ar_exklusive_resa(berakning: Prisberakning, fraga: Fraga) -> None:
    forslag = berakning.rakna_ut(fraga(postnummer="111 20"))
    resa = forslag.rader[-1]
    assert (resa.text_id, resa.belopp_inkl_moms) == ("prisrader.resa_ovriga", None)
    assert forslag.summa_inkl_moms == 4000
    assert forslag.exklusive_resa
    assert forslag.kraver_kompletterande_offert


@pytest.mark.scenario("001", "us1_s7")
def test_us1_s7_silent_disco_ar_exklusive_silent_disco(
    berakning: Prisberakning, fraga: Fraga
) -> None:
    forslag = berakning.rakna_ut(fraga(tillval=frozenset({"silent_disco"})))
    rad = forslag.rader[-1]
    assert (rad.text_id, rad.belopp_inkl_moms) == ("prisrader.silent_disco", None)
    assert forslag.summa_inkl_moms == 4000
    assert forslag.exklusive_tillval == ("silent_disco",)
    assert not forslag.exklusive_resa
    assert forslag.kraver_kompletterande_offert


@pytest.mark.scenario("001", "us1_s8")
def test_us1_s8_baslada_utan_toppar_underkanns(berakning: Prisberakning, fraga: Fraga) -> None:
    fel = _fel(berakning, fraga(tillval=frozenset({"baslada"})))
    assert fel == (Faltfel("tillval", "fel.kraver.baslada"),)


@pytest.mark.scenario("001", "us1_s9")
def test_us1_s9_postnummer_som_inte_finns(berakning: Prisberakning, fraga: Fraga) -> None:
    assert _fel(berakning, fraga(postnummer="123 45")) == (
        Faltfel("postnummer", "fel.postnummer_finns_inte"),
    )


@pytest.mark.scenario("001", "us1_s10")
def test_us1_s10_passerat_datum(berakning: Prisberakning, fraga: Fraga, idag: date) -> None:
    fel = _fel(berakning, fraga(datum=idag - timedelta(days=1)))
    assert fel == (Faltfel("datum", "fel.datum_passerat"),)


@pytest.mark.scenario("001", "us1_s13")
def test_us1_s13_rokmaskin_ar_ett_tillval_utan_pris(berakning: Prisberakning, fraga: Fraga) -> None:
    forslag = berakning.rakna_ut(fraga(tillval=frozenset({"rokmaskin"})))
    rad = forslag.rader[-1]
    assert (rad.typ, rad.id, rad.text_id, rad.belopp_inkl_moms) == (
        "tillval",
        "rokmaskin",
        "prisrader.rokmaskin",
        None,
    )
    assert forslag.summa_inkl_moms == 4000
    assert forslag.exklusive_tillval == ("rokmaskin",)
    assert not forslag.exklusive_resa
    assert forslag.kraver_kompletterande_offert


@pytest.mark.scenario("001", "us1_s13")
def test_us1_s13_rokmaskin_och_silent_disco_saknar_bada_pris(
    berakning: Prisberakning, fraga: Fraga
) -> None:
    forslag = berakning.rakna_ut(fraga(tillval=frozenset({"rokmaskin", "silent_disco"})))
    utan_pris = {rad.id for rad in forslag.rader if rad.belopp_inkl_moms is None}
    assert utan_pris == {"rokmaskin", "silent_disco"}
    assert forslag.exklusive_tillval == ("silent_disco", "rokmaskin")  # prisreglernas ordning
    assert forslag.summa_inkl_moms == 4000
    assert forslag.kraver_kompletterande_offert


# --- Klubb utan tillval (US1-14 till US1-18, FR-060, research R52, T326) -----------------------

KLUBB = "klubb"
LINKOPING = "582 22"
KUNGSBACKA = "434 30"
MOLNDAL = "431 30"
GOTEBORG = "411 05"
STOCKHOLM = "111 20"


def _typer_och_belopp(forslag: Prisforslag) -> list[tuple[str, int | None]]:
    return [(rad.typ, rad.belopp_inkl_moms) for rad in forslag.rader]


@pytest.mark.scenario("001", "us1_s14")
def test_us1_s14_klubb_fyra_timmar_i_linkoping(berakning: Prisberakning, fraga: Fraga) -> None:
    forslag = berakning.rakna_ut(fraga(eventtyp=KLUBB, timmar=4, postnummer=LINKOPING))
    assert _typer_och_belopp(forslag) == [("grundpaket", 4000)]
    assert forslag.summa_inkl_moms == 4000
    assert forslag.moms == 800


@pytest.mark.scenario("001", "us1_s15")
def test_us1_s15_klubb_fem_timmar_i_kungsbacka(berakning: Prisberakning, fraga: Fraga) -> None:
    forslag = berakning.rakna_ut(fraga(eventtyp=KLUBB, timmar=5, postnummer=KUNGSBACKA))
    assert _typer_och_belopp(forslag) == [
        ("grundpaket", 4000),
        ("extra_timmar", 1000),
        ("resa", 625),
    ]
    assert forslag.rader[1].antal == 1
    assert forslag.summa_inkl_moms == 5625


@pytest.mark.parametrize("postnummer", [MOLNDAL, GOTEBORG], ids=["molndal", "goteborg"])
@pytest.mark.scenario("001", "us1_s16")
def test_us1_s16_klubb_tre_timmar_i_molndal_och_goteborg_kostar_som_fyra(
    berakning: Prisberakning, fraga: Fraga, postnummer: str
) -> None:
    tre = berakning.rakna_ut(fraga(eventtyp=KLUBB, timmar=3, postnummer=postnummer))
    fyra = berakning.rakna_ut(fraga(eventtyp=KLUBB, timmar=4, postnummer=postnummer))
    assert _typer_och_belopp(tre) == [("grundpaket", 4000), ("resa", 0)]
    assert tre.summa_inkl_moms == 4000
    assert fyra.summa_inkl_moms == tre.summa_inkl_moms


@pytest.mark.scenario("001", "us1_s17")
def test_us1_s17_klubb_i_stockholm_ar_exklusive_resa(
    berakning: Prisberakning, fraga: Fraga
) -> None:
    forslag = berakning.rakna_ut(fraga(eventtyp=KLUBB, timmar=4, postnummer=STOCKHOLM))
    assert _typer_och_belopp(forslag) == [("grundpaket", 4000), ("resa", None)]
    assert forslag.summa_inkl_moms == 4000
    assert forslag.exklusive_resa
    assert forslag.kraver_kompletterande_offert


@pytest.mark.scenario("001", "us1_s18")
def test_us1_s18_klubb_raknas_utan_tillval(berakning: Prisberakning, fraga: Fraga) -> None:
    forslag = berakning.rakna_ut(
        fraga(eventtyp=KLUBB, tillval=frozenset({"toppar", "discoljus"}), postnummer=LINKOPING)
    )
    assert _typer_och_belopp(forslag) == [("grundpaket", 4000)]
    assert forslag.summa_inkl_moms == 4000


@pytest.mark.scenario("001", "us1_s18")
def test_us1_s18_klubb_med_tillval_utan_pris_ar_inte_exklusive_tillvalen(
    berakning: Prisberakning, fraga: Fraga
) -> None:
    forslag = berakning.rakna_ut(
        fraga(eventtyp=KLUBB, tillval=frozenset({"silent_disco", "rokmaskin"}))
    )
    assert forslag.exklusive_tillval == ()
    assert not forslag.kraver_kompletterande_offert
    assert forslag.summa_inkl_moms == 4000


@pytest.mark.scenario("001", "us1_s18")
def test_us1_s18_klubb_med_baslada_utan_toppar_ger_inget_fel(
    berakning: Prisberakning, fraga: Fraga
) -> None:
    """Tillvalen tas bort för klubb, så kravet på toppar prövas inte (US1-8 gäller inte)."""
    forslag = berakning.rakna_ut(fraga(eventtyp=KLUBB, tillval=frozenset({"baslada"})))
    assert _typer_och_belopp(forslag) == [("grundpaket", 4000)]


@pytest.mark.scenario("001", "us1_s18")
def test_us1_s18_klubb_med_tillval_ger_ingen_frakt_till_goteborgsregionen(
    berakning: Prisberakning, fraga: Fraga
) -> None:
    forslag = berakning.rakna_ut(
        fraga(eventtyp=KLUBB, tillval=frozenset({"toppar"}), postnummer=KUNGSBACKA)
    )
    assert _typer_och_belopp(forslag) == [("grundpaket", 4000), ("resa", 625)]
    assert forslag.summa_inkl_moms == 4625
