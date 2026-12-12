"""Indata till prisförslag från JSON och formulär (T048, data-model §3)."""

from datetime import date, time
from typing import Any

import pytest

from djpiggvar.prissattning import (
    INDATA_FELTEXTER,
    Faltfel,
    OgiltigPrisforfragan,
    Prisforfragan,
    las_prisforfragan,
)

GILTIG: dict[str, Any] = {
    "eventtyp": "brollop",
    "datum": "2027-06-12",
    "starttid": "20:00",
    "timmar": 5,
    "postnummer": " 582 22 ",
    "tillval": ["toppar", "baslada", "toppar"],
}


def _fel(data: dict[str, Any]) -> tuple[Faltfel, ...]:
    with pytest.raises(OgiltigPrisforfragan) as fangat:
        las_prisforfragan(data)
    return fangat.value.fel


def test_giltig_json_ger_prisforfragan_och_dubbletter_ignoreras() -> None:
    assert las_prisforfragan(GILTIG) == Prisforfragan(
        eventtyp="brollop",
        datum=date(2027, 6, 12),
        starttid=time(20, 0),
        timmar=5,
        postnummer="582 22",
        tillval=frozenset({"toppar", "baslada"}),
    )


def test_formularets_text_for_timmar_godtas_och_tillval_ar_valfritt() -> None:
    data = {**GILTIG, "timmar": "5"}
    del data["tillval"]
    forfragan = las_prisforfragan(data)
    assert forfragan.timmar == 5
    assert forfragan.tillval == frozenset()


def test_okanda_falt_ignoreras() -> None:
    assert las_prisforfragan({**GILTIG, "pris": 1}).timmar == 5


def test_alla_falt_som_saknas_far_ett_fel_i_faltens_ordning() -> None:
    assert _fel({}) == (
        Faltfel("eventtyp", "fel.eventtyp_okand"),
        Faltfel("datum", "fel.datum_ogiltigt"),
        Faltfel("starttid", "fel.starttid_ogiltig"),
        Faltfel("timmar", "fel.timmar_utanfor"),
        Faltfel("postnummer", "fel.postnummer_ogiltigt"),
    )


@pytest.mark.parametrize(
    ("falt", "varde"),
    [
        ("datum", "2027-02-30"),
        ("datum", ""),
        ("starttid", "24:00"),
        ("starttid", "8:00"),
        ("timmar", "tre"),
        ("timmar", 4.5),
        ("postnummer", "  "),
        ("tillval", "toppar"),
        ("eventtyp", ""),
    ],
)
def test_fel_format_ger_fel_for_faltet(falt: str, varde: object) -> None:
    assert [fel.falt for fel in _fel({**GILTIG, falt: varde})] == [falt]


def test_feltexterna_ar_ett_per_falt() -> None:
    assert len(INDATA_FELTEXTER) == 6
