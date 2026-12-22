"""Eventtypreglerna i prisreglerna: formen och valideringen (T326, FR-060, research R52).

Formen står i data-model §1 *Eventtypregler* och i `contracts/prisregler.schema.json`
(`eventtypregler`). Eventtypreglerna följer samma regler som de allmänna: priserna går jämnt
upp med momsen, kommunkoderna är unika inom eventtypens zoner, den sista zonen har en tom
lista och text-id:na finns i språkfilen.
"""

import copy
import json
import tomllib
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.prissattning.adaptrar.toml_prisregler import prisregler_fran_data
from djpiggvar.prissattning.doman.regler import FelIPrisreglerna, Prisregler

PROJEKTROT = Path(__file__).resolve().parents[3]
PRISREGLER = PROJEKTROT / "config" / "prisregler.toml"
SPRAKFIL = PROJEKTROT / "content" / "sv" / "ui.toml"
SCHEMA = (
    PROJEKTROT / "specs" / "001-webbplats-pris-bokning" / "contracts" / "prisregler.schema.json"
)


def _klubbregler() -> dict[str, Any]:
    """En giltig post för klubb, med zonerna i data-model §1 (ett urval av kommunerna)."""
    return {
        "eventtyp": "klubb",
        "grundpaket": {"pris": 3200, "ingaende_timmar": 4, "ingar": ["prisrader.ingar_dj"]},
        "med_tillval": False,
        "zoner": [
            {
                "id": "linkoping",
                "kommuner": ["0580"],
                "pris": 0,
                "rad_text_id": "prisrader.resa_linkoping",
                "visa_rad": False,
            },
            {
                "id": "goteborg_och_molndal",
                "kommuner": ["1480", "1481"],
                "pris": 0,
                "rad_text_id": "prisrader.resa_goteborgsregionen",
            },
            {
                "id": "ostergotland_och_goteborgsregionen",
                "kommuner": ["0581", "1384"],
                "pris": 500,
                "rad_text_id": "prisrader.resa_ostergotland",
            },
            {"id": "ovriga_sverige", "kommuner": [], "rad_text_id": "prisrader.resa_ovriga"},
        ],
    }


@pytest.fixture
def data() -> dict[str, Any]:
    """En egen kopia av de riktiga prisreglerna med en post för klubb, som testet får ändra i."""
    data = copy.deepcopy(tomllib.loads(PRISREGLER.read_text(encoding="utf-8")))
    data["eventtypregler"] = [_klubbregler()]
    return data


def _klubb(data: dict[str, Any]) -> dict[str, Any]:
    return data["eventtypregler"][0]


def _klubbzon(data: dict[str, Any], index: int) -> dict[str, Any]:
    return _klubb(data)["zoner"][index]


def _las(data: dict[str, Any]) -> Prisregler:
    return prisregler_fran_data(data, prisversion="test")


def _underkanns(data: dict[str, Any], orsak: str) -> None:
    with pytest.raises(FelIPrisreglerna, match=orsak):
        _las(data)


def _schemats_eventtypregler() -> dict[str, Any]:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    return schema["properties"]["eventtypregler"]["items"]


# --- Giltiga eventtypregler --------------------------------------------------------------


def test_eventtypregler_for_klubb_godkanns(data: dict[str, Any]) -> None:
    klubb = _las(data).eventtypregler[0]
    assert klubb.eventtyp == "klubb"
    assert klubb.med_tillval is False
    assert klubb.grundpaket.ingaende_timmar == 4


def test_eventtypregler_ar_valfria(data: dict[str, Any]) -> None:
    del data["eventtypregler"]
    assert _las(data).eventtypregler == ()


def test_de_riktiga_prisreglerna_har_klubbens_regler(regler: Prisregler) -> None:
    """FR-002, FR-003 och FR-060: DJ och 4 timmar utan DJ-bänk för 3 200 kr, inga tillval."""
    [klubb] = [e for e in regler.eventtypregler if e.eventtyp == "klubb"]
    assert klubb.grundpaket.pris == 3200
    assert klubb.grundpaket.ingaende_timmar == 4
    assert klubb.grundpaket.ingar == ("prisrader.ingar_dj",)
    assert klubb.med_tillval is False


# --- Valideringen ------------------------------------------------------------------------


def test_okand_eventtyp_underkanns(data: dict[str, Any]) -> None:
    _klubb(data)["eventtyp"] = "kalas"
    _underkanns(data, "kalas")


def test_tva_poster_for_samma_eventtyp_underkanns(data: dict[str, Any]) -> None:
    data["eventtypregler"].append(_klubbregler())
    _underkanns(data, "klubb")


@pytest.mark.parametrize("timmar", [2, 13])
def test_ingaende_timmar_utanfor_timmarna_underkanns(data: dict[str, Any], timmar: int) -> None:
    _klubb(data)["grundpaket"]["ingaende_timmar"] = timmar
    _underkanns(data, "ingaende_timmar")


@pytest.mark.parametrize("timmar", [3, 12])
def test_ingaende_timmar_pa_granserna_godkanns(data: dict[str, Any], timmar: int) -> None:
    _klubb(data)["grundpaket"]["ingaende_timmar"] = timmar
    assert _las(data).eventtypregler[0].grundpaket.ingaende_timmar == timmar


@pytest.mark.parametrize(
    ("andra", "orsak"),
    [
        (lambda d: _klubb(d)["grundpaket"].update(pris=3201), "hela kronor"),
        (lambda d: _klubbzon(d, 2).update(pris=501), "hela kronor"),
        (lambda d: _klubbzon(d, 2).update(pris=-500), "negativt"),
        (lambda d: _klubb(d)["grundpaket"].update(pris=0), "grundpaket"),
    ],
    ids=["grundpaket_moms", "zon_moms", "zon_negativ", "grundpaket_noll"],
)
def test_pris_i_eventtypreglerna_valideras_som_de_allmanna(
    data: dict[str, Any], andra: Any, orsak: str
) -> None:
    andra(data)
    _underkanns(data, orsak)


def test_kommunkod_i_tva_av_eventtypens_zoner_underkanns(data: dict[str, Any]) -> None:
    _klubbzon(data, 2)["kommuner"].append("0580")
    _underkanns(data, "0580")


def test_eventtypens_sista_zon_maste_ha_tom_lista(data: dict[str, Any]) -> None:
    _klubbzon(data, -1)["kommuner"] = ["0180"]
    _underkanns(data, "sista zonen")


def test_bara_eventtypens_sista_zon_far_ha_tom_lista(data: dict[str, Any]) -> None:
    _klubbzon(data, 0)["kommuner"] = []
    _underkanns(data, "linkoping")


@pytest.mark.parametrize(
    ("andra", "saknat_text_id"),
    [
        (
            lambda d: _klubbzon(d, 1).update(rad_text_id="prisrader.resa_finns_inte"),
            "prisrader.resa_finns_inte",
        ),
        (
            lambda d: _klubb(d)["grundpaket"].update(ingar=["prisrader.ingar_finns_inte"]),
            "prisrader.ingar_finns_inte",
        ),
    ],
    ids=["zonens_radtext", "grundpaketets_innehall"],
)
def test_text_id_som_saknas_i_sprakfilen_rapporteras(
    data: dict[str, Any], andra: Any, saknat_text_id: str
) -> None:
    andra(data)
    saknade = _las(data).saknade_text_id(Sprakfil.las(SPRAKFIL).har)
    assert saknade == [saknat_text_id]


# --- Formen enligt kontraktet ------------------------------------------------------------


def test_eventtypregler_som_inte_ar_en_lista_underkanns(data: dict[str, Any]) -> None:
    data["eventtypregler"] = _klubbregler()
    _underkanns(data, "eventtypregler måste vara en lista")


def test_med_tillval_som_text_underkanns(data: dict[str, Any]) -> None:
    _klubb(data)["med_tillval"] = "nej"
    _underkanns(data, "med_tillval")


def test_pris_med_utrustning_i_eventtypens_zon_underkanns(data: dict[str, Any]) -> None:
    """Kontraktet: eventtypens zoner har inget `pris_med_utrustning`."""
    _klubbzon(data, 1)["pris_med_utrustning"] = 2000
    _underkanns(data, "pris_med_utrustning")


@pytest.mark.parametrize("falt", _schemats_eventtypregler()["required"])
def test_inlasningen_kraver_samma_falt_som_kontraktet(data: dict[str, Any], falt: str) -> None:
    del _klubb(data)[falt]
    _underkanns(data, f"{falt} saknas")


@pytest.mark.parametrize(
    "falt", _schemats_eventtypregler()["properties"]["zoner"]["items"]["required"]
)
def test_inlasningen_kraver_samma_falt_i_zonerna_som_kontraktet(
    data: dict[str, Any], falt: str
) -> None:
    del _klubbzon(data, 1)[falt]
    _underkanns(data, f"{falt} saknas")


@pytest.mark.parametrize(
    "objekt",
    [_klubb, lambda d: _klubbzon(d, 1)],
    ids=["eventtypregler", "zon"],
)
def test_inlasningen_nekar_falt_som_kontraktet_inte_har(data: dict[str, Any], objekt: Any) -> None:
    objekt(data)["okant_falt"] = 1
    _underkanns(data, "okant_falt")
