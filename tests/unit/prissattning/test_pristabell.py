"""Testtabellen för beräkningsreglerna 1–5 i data-model §4 (T036).

Alla belopp är inklusive moms. `None` betyder "lämnas i vårt svar".
"""

from collections.abc import Callable

import pytest

from djpiggvar.prissattning.doman.berakna import berakna_prisforslag
from djpiggvar.prissattning.doman.kommuner import Kommunkoppling
from djpiggvar.prissattning.doman.modeller import Prisforfragan, Prisforslag
from djpiggvar.prissattning.doman.regler import Prisregler

Fraga = Callable[..., Prisforfragan]
LINKOPING = "58222"
NORRKOPING = "60222"
MOLNDAL = "43130"
GOTEBORG = "41105"
STOCKHOLM = "11120"
OKAND = "99999"


@pytest.fixture
def rakna(regler: Prisregler, kommuner: Kommunkoppling, fraga: Fraga) -> Callable[..., Prisforslag]:
    def _rakna(**andringar: object) -> Prisforslag:
        return berakna_prisforslag(regler, kommuner, fraga(**andringar))

    return _rakna


def _rader(forslag: Prisforslag) -> list[tuple[str, str, int | None]]:
    return [(rad.typ, rad.id, rad.belopp_inkl_moms) for rad in forslag.rader]


# --- Regel 1: grundpaketet ----------------------------------------------------------


def test_regel_1_grundpaketet_finns_alltid_forst(rakna: Callable[..., Prisforslag]) -> None:
    rad = rakna().rader[0]
    assert (rad.typ, rad.id, rad.text_id, rad.antal) == (
        "grundpaket",
        "grundpaket",
        "prisrader.grundpaket",
        1,
    )
    assert (rad.belopp_exkl_moms, rad.belopp_inkl_moms) == (3200, 4000)


# --- Regel 2: extra timmar 0–9 -------------------------------------------------------


@pytest.mark.parametrize("extra", range(10))
def test_regel_2_extra_timmar(rakna: Callable[..., Prisforslag], extra: int) -> None:
    forslag = rakna(timmar=3 + extra)
    extrarader = [rad for rad in forslag.rader if rad.typ == "extra_timmar"]
    if extra == 0:
        assert extrarader == []
    else:
        (rad,) = extrarader
        assert (rad.antal, rad.text_id) == (extra, "prisrader.extra_timmar")
        assert (rad.belopp_exkl_moms, rad.belopp_inkl_moms) == (extra * 800, extra * 1000)
    assert forslag.summa_inkl_moms == 4000 + extra * 1000


# --- Regel 3: tillval ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("tillval", "belopp"),
    [
        ({"toppar"}, [("toppar", 1250)]),
        ({"toppar", "baslada"}, [("toppar", 1250), ("baslada", 625)]),
        ({"discoljus"}, [("discoljus", 625)]),
        ({"stroboskop"}, [("stroboskop", 625)]),
        ({"mikrofon"}, [("mikrofon", 625)]),
        ({"mixer"}, [("mixer", 625)]),
        ({"silent_disco"}, [("silent_disco", None)]),
        ({"rokmaskin"}, [("rokmaskin", None)]),
    ],
)
def test_regel_3_varje_tillval_far_en_rad(
    rakna: Callable[..., Prisforslag], tillval: set[str], belopp: list[tuple[str, int | None]]
) -> None:
    forslag = rakna(tillval=frozenset(tillval))
    rader = [(rad.id, rad.belopp_inkl_moms) for rad in forslag.rader if rad.typ == "tillval"]
    assert rader == belopp
    assert all(rad.text_id == f"prisrader.{rad.id}" for rad in forslag.rader[1:])


def test_regel_3_tillvalen_kommer_i_konfigurationens_ordning(
    rakna: Callable[..., Prisforslag],
) -> None:
    forslag = rakna(tillval=frozenset({"mixer", "toppar", "silent_disco", "discoljus"}))
    assert [rad.id for rad in forslag.rader if rad.typ == "tillval"] == [
        "toppar",
        "discoljus",
        "mixer",
        "silent_disco",
    ]


def test_regel_3_alla_tillval_med_pris(rakna: Callable[..., Prisforslag]) -> None:
    alla = frozenset({"toppar", "baslada", "discoljus", "stroboskop", "mikrofon", "mixer"})
    forslag = rakna(tillval=alla)
    assert forslag.summa_inkl_moms == 4000 + 1250 + 5 * 625
    assert not forslag.kraver_kompletterande_offert


# --- Regel 4: resa per zon ---------------------------------------------------------


@pytest.mark.parametrize(
    ("postnummer", "tillval", "resa"),
    [
        (LINKOPING, set(), None),
        (LINKOPING, {"toppar"}, None),
        (NORRKOPING, set(), ("ostergotland", "prisrader.resa_ostergotland", 1250)),
        (NORRKOPING, {"toppar"}, ("ostergotland", "prisrader.resa_ostergotland", 1250)),
        (MOLNDAL, set(), ("goteborgsregionen", "prisrader.resa_goteborgsregionen", 0)),
        (MOLNDAL, {"mixer"}, ("goteborgsregionen", "prisrader.frakt_goteborgsregionen", 2500)),
        (GOTEBORG, {"toppar"}, ("goteborgsregionen", "prisrader.frakt_goteborgsregionen", 2500)),
        (
            GOTEBORG,
            {"silent_disco"},
            ("goteborgsregionen", "prisrader.frakt_goteborgsregionen", 2500),
        ),
        (
            GOTEBORG,
            {"rokmaskin"},
            ("goteborgsregionen", "prisrader.frakt_goteborgsregionen", 2500),
        ),
        (STOCKHOLM, set(), ("ovriga_sverige", "prisrader.resa_ovriga", None)),
        (STOCKHOLM, {"toppar"}, ("ovriga_sverige", "prisrader.resa_ovriga", None)),
        (OKAND, set(), ("ovriga_sverige", "prisrader.resa_ovriga", None)),
    ],
)
def test_regel_4_resa_per_zon(
    rakna: Callable[..., Prisforslag],
    postnummer: str,
    tillval: set[str],
    resa: tuple[str, str, int | None] | None,
) -> None:
    forslag = rakna(postnummer=postnummer, tillval=frozenset(tillval))
    resor = [
        (rad.id, rad.text_id, rad.belopp_inkl_moms) for rad in forslag.rader if rad.typ == "resa"
    ]
    assert resor == ([resa] if resa else [])
    if resa:
        assert forslag.rader[-1].typ == "resa"


def test_regel_4_linkoping_saknar_resarad(rakna: Callable[..., Prisforslag]) -> None:
    forslag = rakna(postnummer=LINKOPING)
    assert [rad.typ for rad in forslag.rader] == ["grundpaket"]
    assert (forslag.zon, forslag.kommunkod) == ("linkoping", "0580")


def test_regel_4_extra_timmar_raknas_inte_som_tillval(rakna: Callable[..., Prisforslag]) -> None:
    forslag = rakna(timmar=8, postnummer=MOLNDAL)
    assert _rader(forslag)[-1] == ("resa", "goteborgsregionen", 0)


def test_regel_4_goteborgsregionen_utan_tillval_har_en_rad_med_0_kr(
    rakna: Callable[..., Prisforslag],
) -> None:
    forslag = rakna(postnummer=MOLNDAL)
    assert _rader(forslag) == [("grundpaket", "grundpaket", 4000), ("resa", "goteborgsregionen", 0)]
    assert not forslag.exklusive_resa


def test_regel_4_zon_och_kommunkod_foljer_med(rakna: Callable[..., Prisforslag]) -> None:
    forslag = rakna(postnummer="602 22")
    assert (forslag.zon, forslag.kommunkod) == ("ostergotland", "0581")


# --- Regel 5: moms, summor och märkningar --------------------------------------------


def test_regel_5_summor_och_moms(rakna: Callable[..., Prisforslag]) -> None:
    forslag = rakna(timmar=5, tillval=frozenset({"toppar", "baslada"}), postnummer=NORRKOPING)
    assert forslag.summa_exkl_moms == 3200 + 1600 + 1000 + 500 + 1000
    assert forslag.summa_inkl_moms == 4000 + 2000 + 1250 + 625 + 1250
    assert forslag.moms == forslag.summa_inkl_moms - forslag.summa_exkl_moms


def test_regel_5_rader_utan_belopp_raknas_inte(rakna: Callable[..., Prisforslag]) -> None:
    forslag = rakna(tillval=frozenset({"silent_disco", "toppar"}), postnummer=STOCKHOLM)
    assert forslag.summa_exkl_moms == 4200
    assert forslag.summa_inkl_moms == 5250
    assert forslag.exklusive_resa
    assert forslag.exklusive_tillval == ("silent_disco",)
    assert forslag.kraver_kompletterande_offert


def test_regel_5_utan_luckor_behovs_ingen_kompletterande_offert(
    rakna: Callable[..., Prisforslag],
) -> None:
    forslag = rakna(postnummer=NORRKOPING, tillval=frozenset({"toppar"}))
    assert not forslag.exklusive_resa
    assert forslag.exklusive_tillval == ()
    assert not forslag.kraver_kompletterande_offert


def test_prisversionen_foljer_med(rakna: Callable[..., Prisforslag], regler: Prisregler) -> None:
    assert rakna().prisversion == regler.prisversion
