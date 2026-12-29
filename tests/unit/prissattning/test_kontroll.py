"""Kontrollen av prisförfrågan mot prisreglerna (data-model §3).

US1-8, US1-9 och US1-10 prövas i test_acceptans_us1.py. Här finns resten av reglerna.
"""

from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

import pytest

from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.prissattning.doman.kommuner import Kommunkoppling
from djpiggvar.prissattning.doman.kontroll import (
    FELTEXTER,
    kontrollera_forfragan,
    senaste_datum,
)
from djpiggvar.prissattning.doman.modeller import Faltfel, Prisforfragan
from djpiggvar.prissattning.doman.regler import Prisregler

Fraga = Callable[..., Prisforfragan]
Kontroll = Callable[[Prisforfragan], tuple[Faltfel, ...]]
PROJEKTROT = Path(__file__).resolve().parents[3]


@pytest.fixture
def kontrollera(regler: Prisregler, kommuner: Kommunkoppling, idag: date) -> Kontroll:
    return lambda forfragan: kontrollera_forfragan(regler, kommuner, forfragan, idag)


def test_giltig_forfragan_har_inga_fel(kontrollera: Kontroll, fraga: Fraga) -> None:
    assert kontrollera(fraga()) == ()


def test_okand_eventtyp(kontrollera: Kontroll, fraga: Fraga) -> None:
    assert kontrollera(fraga(eventtyp="kalas")) == (Faltfel("eventtyp", "fel.eventtyp_okand"),)


def test_datum_i_dag_ar_giltigt(kontrollera: Kontroll, fraga: Fraga, idag: date) -> None:
    assert kontrollera(fraga(datum=idag)) == ()


def test_datum_24_manader_fram_ar_giltigt(kontrollera: Kontroll, fraga: Fraga, idag: date) -> None:
    assert kontrollera(fraga(datum=senaste_datum(idag))) == ()


def test_datum_mer_an_24_manader_fram(kontrollera: Kontroll, fraga: Fraga, idag: date) -> None:
    datum = senaste_datum(idag) + timedelta(days=1)
    assert kontrollera(fraga(datum=datum)) == (Faltfel("datum", "fel.datum_for_langt_fram"),)


@pytest.mark.parametrize(
    ("idag", "senast"),
    [
        (date(2027, 3, 1), date(2029, 3, 1)),
        (date(2028, 2, 29), date(2030, 2, 28)),  # skottdagen finns inte om två år
        (date(2027, 4, 29), date(2029, 4, 29)),  # den 29:e i en annan månad flyttas inte
        (date(2027, 2, 15), date(2029, 2, 15)),  # inte heller en annan dag i februari
        (date(2027, 12, 31), date(2029, 12, 31)),
    ],
)
def test_senaste_datum_ar_samma_dag_tva_ar_senare(idag: date, senast: date) -> None:
    assert senaste_datum(idag) == senast


@pytest.mark.parametrize("timmar", [2, 13, 0])
def test_timmar_utanfor_granserna(kontrollera: Kontroll, fraga: Fraga, timmar: int) -> None:
    assert kontrollera(fraga(timmar=timmar)) == (Faltfel("timmar", "fel.timmar_utanfor"),)


@pytest.mark.parametrize("timmar", [3, 12])
def test_timmar_pa_granserna_ar_giltiga(kontrollera: Kontroll, fraga: Fraga, timmar: int) -> None:
    assert kontrollera(fraga(timmar=timmar)) == ()


def test_postnummer_som_inte_ar_fem_siffror(kontrollera: Kontroll, fraga: Fraga) -> None:
    assert kontrollera(fraga(postnummer="5822")) == (
        Faltfel("postnummer", "fel.postnummer_ogiltigt"),
    )


def test_postnummer_med_blanksteg_ar_giltigt(kontrollera: Kontroll, fraga: Fraga) -> None:
    assert kontrollera(fraga(postnummer=" 582 22 ")) == ()


def test_okant_tillval(kontrollera: Kontroll, fraga: Fraga) -> None:
    assert kontrollera(fraga(tillval=frozenset({"konfettikanon"}))) == (
        Faltfel("tillval", "fel.tillval_okant"),
    )


def test_baslada_med_toppar_ar_giltigt(kontrollera: Kontroll, fraga: Fraga) -> None:
    assert kontrollera(fraga(tillval=frozenset({"toppar", "baslada"}))) == ()


def test_alla_fel_rapporteras_samtidigt_i_faltordning(
    kontrollera: Kontroll, fraga: Fraga, idag: date
) -> None:
    forfragan = fraga(
        eventtyp="kalas",
        datum=idag - timedelta(days=1),
        timmar=20,
        postnummer="123 45",
        tillval=frozenset({"baslada"}),
    )
    assert [fel.falt for fel in kontrollera(forfragan)] == [
        "eventtyp",
        "datum",
        "timmar",
        "postnummer",
        "tillval",
    ]


def test_feltexterna_listas_for_valideringen() -> None:
    assert "fel.postnummer_finns_inte" in FELTEXTER
    assert "fel.datum_passerat" in FELTEXTER


def test_feltexterna_finns_i_sprakfilen() -> None:
    sprak = Sprakfil.las(PROJEKTROT / "content" / "sv" / "ui.toml")
    assert [text_id for text_id in FELTEXTER if not sprak.har(text_id)] == []
