"""Kommunkopplingen: postnummer till kommunkod (data-model §2, research R8, T034)."""

import json
from pathlib import Path

import pytest

from djpiggvar.prissattning.adaptrar.json_kommuner import JsonKommunKalla, las_kommunkoppling
from djpiggvar.prissattning.doman.kommuner import (
    OKAND_KOMMUN,
    Kommunkoppling,
    OgiltigtPostnummer,
    OkantPostnummer,
    normalisera_postnummer,
)
from djpiggvar.prissattning.doman.regler import Prisregler


@pytest.mark.parametrize("skrivsatt", ["582 22", "58222", " 582 22 ", "582 22"])
def test_postnummer_med_och_utan_blanksteg_blir_samma(skrivsatt: str) -> None:
    assert normalisera_postnummer(skrivsatt) == "58222"


@pytest.mark.parametrize("fel", ["", "5822", "582223", "58a22", "582-22", "٥٨٢٢٢"])
def test_postnummer_som_inte_ar_fem_siffror_ar_ogiltigt(fel: str) -> None:
    with pytest.raises(OgiltigtPostnummer):
        normalisera_postnummer(fel)


@pytest.mark.parametrize("skrivsatt", ["582 22", "58222", " 582 22 "])
def test_alla_skrivsatt_ger_samma_kommun(kommuner: Kommunkoppling, skrivsatt: str) -> None:
    assert kommuner.kommunkod_for(skrivsatt) == "0580"


def test_okant_postnummer_ger_fel(kommuner: Kommunkoppling) -> None:
    assert not kommuner.har("12345")
    with pytest.raises(OkantPostnummer):
        kommuner.kommunkod_for("123 45")


def test_kanda_postnummer_finns(kommuner: Kommunkoppling) -> None:
    assert kommuner.har("582 22")
    assert not kommuner.har("582")


def test_kommunkoden_okand_ger_zonen_ovriga_sverige(
    kommuner: Kommunkoppling, regler: Prisregler
) -> None:
    kommunkod = kommuner.kommunkod_for("99999")
    assert kommunkod == OKAND_KOMMUN
    assert regler.zon_for(kommunkod).id == "ovriga_sverige"


def test_kommunkod_maste_vara_fyra_siffror_eller_okand() -> None:
    with pytest.raises(ValueError, match="58222"):
        Kommunkoppling({"58222": "580"})


def test_nyckeln_maste_vara_ett_normaliserat_postnummer() -> None:
    with pytest.raises(ValueError, match="582 22"):
        Kommunkoppling({"582 22": "0580"})


# --- Filen data/postnummer.json -------------------------------------------------


def test_filen_lases_med_kalla_datum_och_antal(tmp_path: Path) -> None:
    fil = tmp_path / "postnummer.json"
    fil.write_text(
        json.dumps(
            {
                "kalla": "GeoNames",
                "hamtad": "2026-12-12",
                "antal": 2,
                "postnummer": {"58222": "0580", "99999": OKAND_KOMMUN},
            }
        ),
        encoding="utf-8",
    )
    kommuner = las_kommunkoppling(fil)
    assert kommuner.kommunkod_for("582 22") == "0580"
    assert kommuner.kommunkod_for("99999") == OKAND_KOMMUN


def test_filen_underkanns_nar_antalet_inte_stammer(tmp_path: Path) -> None:
    fil = tmp_path / "postnummer.json"
    fil.write_text(
        json.dumps({"kalla": "x", "hamtad": "2026-12-12", "antal": 5, "postnummer": {}}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="antal"):
        las_kommunkoppling(fil)


def test_den_incheckade_filen_har_exemplen_i_research_r8() -> None:
    fil = Path(__file__).resolve().parents[3] / "data" / "postnummer.json"
    kommuner = JsonKommunKalla(fil).kommunkoppling()
    assert kommuner.kommunkod_for("582 22") == "0580"
    assert kommuner.kommunkod_for("602 22") == "0581"
    assert kommuner.kommunkod_for("431 30") == "1481"
    assert kommuner.kommunkod_for("411 05") == "1480"
    assert kommuner.kommunkod_for("111 20") == "0180"
