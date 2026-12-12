"""Prisreglerna: valideringen av hela filen (data-model §1, research R9, T033)."""

import copy
import json
import tomllib
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.prissattning.adaptrar.toml_prisregler import (
    TomlPrisregelKalla,
    las_prisregler,
    prisregler_fran_data,
)
from djpiggvar.prissattning.doman.kommuner import OKAND_KOMMUN
from djpiggvar.prissattning.doman.regler import FelIPrisreglerna, Prisregler

PROJEKTROT = Path(__file__).resolve().parents[3]
PRISREGLER = PROJEKTROT / "config" / "prisregler.toml"
SCHEMA = (
    PROJEKTROT / "specs" / "001-webbplats-pris-bokning" / "contracts" / "prisregler.schema.json"
)


@pytest.fixture
def data() -> dict[str, Any]:
    """En egen kopia av de riktiga prisreglerna som testet får ändra i."""
    return copy.deepcopy(tomllib.loads(PRISREGLER.read_text(encoding="utf-8")))


def _tillval(data: dict[str, Any], tillvals_id: str) -> dict[str, Any]:
    return next(t for t in data["tillval"] if t["id"] == tillvals_id)


def _zon(data: dict[str, Any], zon_id: str) -> dict[str, Any]:
    return next(z for z in data["zoner"] if z["id"] == zon_id)


def _underkanns(data: dict[str, Any], orsak: str) -> None:
    with pytest.raises(FelIPrisreglerna, match=orsak):
        prisregler_fran_data(data, prisversion="test")


# --- Den riktiga filen ---------------------------------------------------------


def test_de_riktiga_prisreglerna_ar_giltiga(regler: Prisregler) -> None:
    assert regler.momssats_procent == 25
    assert regler.grundpaket.pris == 4000
    assert [t.id for t in regler.tillval][:2] == ["toppar", "baslada"]
    assert [z.id for z in regler.zoner][-1] == "ovriga_sverige"


def test_alla_text_id_i_prisreglerna_finns_i_sprakfilen(regler: Prisregler) -> None:
    sprak = Sprakfil.las(PROJEKTROT / "content" / "sv" / "ui.toml")
    assert regler.saknade_text_id(sprak.har) == []


def test_ett_text_id_som_saknas_i_sprakfilen_rapporteras(regler: Prisregler) -> None:
    def finns_utom_toppar(text_id: str) -> bool:
        return text_id != "prisrader.toppar"

    assert regler.saknade_text_id(finns_utom_toppar) == ["prisrader.toppar"]


def test_text_id_omfattar_rader_tillval_krav_och_zoner(regler: Prisregler) -> None:
    text_id = regler.text_id()
    assert {
        "prisrader.grundpaket",
        "prisrader.extra_timmar",
        "prisrader.ingar_dj",
        "prisrader.silent_disco",
        "fel.kraver.baslada",
        "prisrader.resa_ovriga",
        "prisrader.frakt_goteborgsregionen",
    } <= text_id


# --- Delbarhet med momsen (R9) --------------------------------------------------


@pytest.mark.parametrize(
    ("andra", "orsak"),
    [
        (lambda d: d["grundpaket"].update(pris=4001), "grundpaket"),
        (lambda d: d["timmar"].update(pris_per_extra_timme=999), "pris_per_extra_timme"),
        (lambda d: _tillval(d, "mixer").update(pris=501), "mixer"),
        (lambda d: _zon(d, "ostergotland").update(pris=1003), "ostergotland"),
        (lambda d: _zon(d, "goteborgsregionen").update(pris_med_utrustning=2001), "goteborgs"),
    ],
)
def test_pris_som_inte_ger_hela_kronor_med_moms_underkanns(
    data: dict[str, Any], andra: Any, orsak: str
) -> None:
    andra(data)
    _underkanns(data, orsak)


def test_inkl_moms_raknar_hela_kronor(regler: Prisregler) -> None:
    assert regler.inkl_moms(4000) == 5000
    assert regler.inkl_moms(500) == 625
    assert regler.inkl_moms(0) == 0


# --- Fält för fält ------------------------------------------------------------


def test_annan_valuta_an_sek_underkanns(data: dict[str, Any]) -> None:
    data["valuta"] = "EUR"
    _underkanns(data, "valuta")


@pytest.mark.parametrize("momssats", [-1, 101])
def test_momssats_utanfor_0_till_100_underkanns(data: dict[str, Any], momssats: int) -> None:
    data["momssats_procent"] = momssats
    _underkanns(data, "momssats_procent")


def test_grundpaket_utan_pris_underkanns(data: dict[str, Any]) -> None:
    data["grundpaket"]["pris"] = 0
    _underkanns(data, "grundpaket")


def test_timmar_min_maste_vara_ingaende_timmar(data: dict[str, Any]) -> None:
    data["timmar"]["min"] = 2
    _underkanns(data, "timmar.min")


def test_timmar_max_far_inte_vara_mindre_an_min(data: dict[str, Any]) -> None:
    data["timmar"]["max"] = 2
    _underkanns(data, "timmar.max")


def test_negativt_pris_underkanns(data: dict[str, Any]) -> None:
    _tillval(data, "mixer")["pris"] = -500
    _underkanns(data, "mixer")


def test_tillval_med_samma_id_underkanns(data: dict[str, Any]) -> None:
    data["tillval"].append({"id": "toppar", "pris": 1000, "utloser_frakt": True})
    _underkanns(data, "toppar")


def test_eventtyp_som_finns_tva_ganger_underkanns(data: dict[str, Any]) -> None:
    data["eventtyper"].append("brollop")
    _underkanns(data, "brollop")


# --- Kräver: finns och saknar cykler -------------------------------------------


def test_kraver_ett_tillval_som_inte_finns_underkanns(data: dict[str, Any]) -> None:
    _tillval(data, "baslada")["kraver"] = ["subwoofer"]
    _underkanns(data, "subwoofer")


def test_tillval_som_kraver_sig_sjalvt_underkanns(data: dict[str, Any]) -> None:
    _tillval(data, "mixer")["kraver"] = ["mixer"]
    _underkanns(data, "cykel")


def test_cykel_mellan_tva_tillval_underkanns(data: dict[str, Any]) -> None:
    _tillval(data, "toppar")["kraver"] = ["baslada"]
    _underkanns(data, "cykel")


def test_kedja_av_krav_utan_cykel_godkanns(data: dict[str, Any]) -> None:
    _tillval(data, "stroboskop")["kraver"] = ["discoljus"]
    _tillval(data, "discoljus")["kraver"] = ["toppar"]
    prisregler_fran_data(data, prisversion="test")


# --- Zoner ----------------------------------------------------------------------


def test_kommunkod_i_tva_zoner_underkanns(data: dict[str, Any]) -> None:
    _zon(data, "ostergotland")["kommuner"].append("0580")
    _underkanns(data, "0580")


def test_sista_zonen_maste_ha_tom_lista(data: dict[str, Any]) -> None:
    _zon(data, "ovriga_sverige")["kommuner"] = ["0180"]
    _underkanns(data, "sista zonen")


def test_bara_den_sista_zonen_far_ha_tom_lista(data: dict[str, Any]) -> None:
    _zon(data, "linkoping")["kommuner"] = []
    _underkanns(data, "linkoping")


def test_pris_med_utrustning_kraver_egen_radtext(data: dict[str, Any]) -> None:
    del _zon(data, "goteborgsregionen")["rad_text_id_med_utrustning"]
    _underkanns(data, "rad_text_id_med_utrustning")


def test_zon_hittas_via_kommunkod(regler: Prisregler) -> None:
    assert regler.zon_for("0580").id == "linkoping"
    assert regler.zon_for("1481").id == "goteborgsregionen"
    assert regler.zon_for("0180").id == "ovriga_sverige"
    assert regler.zon_for(OKAND_KOMMUN).id == "ovriga_sverige"


# --- Filens form (kontraktet) ----------------------------------------------------


def test_okand_nyckel_underkanns(data: dict[str, Any]) -> None:
    data["rabatt"] = 10
    _underkanns(data, "rabatt")


def test_nyckel_som_saknas_underkanns(data: dict[str, Any]) -> None:
    del data["timmar"]["max"]
    _underkanns(data, "timmar.max")


def test_okand_nyckel_i_tillval_underkanns(data: dict[str, Any]) -> None:
    _tillval(data, "mixer")["farg"] = "svart"
    _underkanns(data, "farg")


@pytest.mark.parametrize("fel_typ", ["1000", 1000.0, True])
def test_pris_som_inte_ar_heltal_underkanns(data: dict[str, Any], fel_typ: object) -> None:
    _tillval(data, "toppar")["pris"] = fel_typ
    _underkanns(data, "pris")


def test_lista_som_inte_ar_lista_underkanns(data: dict[str, Any]) -> None:
    data["eventtyper"] = "brollop"
    _underkanns(data, "eventtyper")


def test_tillval_som_inte_ar_en_lista_underkanns(data: dict[str, Any]) -> None:
    data["tillval"] = {"id": "toppar"}
    _underkanns(data, "tillval")


def test_tabell_som_inte_ar_tabell_underkanns(data: dict[str, Any]) -> None:
    data["grundpaket"] = 4000
    _underkanns(data, "grundpaket")


def test_sant_eller_falskt_som_text_underkanns(data: dict[str, Any]) -> None:
    _tillval(data, "toppar")["utloser_frakt"] = "ja"
    _underkanns(data, "utloser_frakt")


@pytest.mark.parametrize("fel_text", ["", 5])
def test_text_som_ar_tom_eller_inte_text_underkanns(data: dict[str, Any], fel_text: object) -> None:
    _zon(data, "ostergotland")["rad_text_id"] = fel_text
    _underkanns(data, "rad_text_id")


def test_kontraktets_exempel_godkanns() -> None:
    exempel = json.loads(SCHEMA.read_text(encoding="utf-8"))["examples"][0]
    regler = prisregler_fran_data(exempel, prisversion="exempel")
    assert regler.grundpaket.pris == 4000


def _schemadelar() -> list[tuple[str, dict[str, Any]]]:
    """Varje objekt i schemat: ("" för filen, "grundpaket", "timmar", "tillval", "zoner")."""
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    egenskaper = schema["properties"]
    return [
        ("", schema),
        ("grundpaket", egenskaper["grundpaket"]),
        ("timmar", egenskaper["timmar"]),
        ("tillval", egenskaper["tillval"]["items"]),
        ("zoner", egenskaper["zoner"]["items"]),
    ]


def _objekt_i_exemplet(exempel: dict[str, Any], del_: str) -> dict[str, Any]:
    """Objektet i exemplet som schemadelen beskriver (första posten för listor)."""
    if not del_:
        return exempel
    varde = exempel[del_]
    return varde[0] if isinstance(varde, list) else varde


def _fel_i_exemplet(del_: str, andra: Any, orsak: str) -> None:
    exempel = json.loads(SCHEMA.read_text(encoding="utf-8"))["examples"][0]
    andra(_objekt_i_exemplet(exempel, del_))
    with pytest.raises(FelIPrisreglerna, match=orsak):
        prisregler_fran_data(exempel, prisversion="x")


@pytest.mark.parametrize(("del_", "schemadel"), _schemadelar())
def test_inlasningen_kraver_samma_falt_som_kontraktet(del_: str, schemadel: dict[str, Any]) -> None:
    """Varje obligatoriskt fält i schemat saknas en gång, och då underkänns filen."""
    for falt in schemadel["required"]:
        _fel_i_exemplet(del_, lambda objekt, falt=falt: objekt.pop(falt), falt)


@pytest.mark.parametrize(("del_", "schemadel"), _schemadelar())
def test_inlasningen_nekar_falt_som_kontraktet_inte_har(
    del_: str, schemadel: dict[str, Any]
) -> None:
    """additionalProperties: false gäller i varje del av schemat."""
    assert schemadel["additionalProperties"] is False
    _fel_i_exemplet(del_, lambda objekt: objekt.update(okant_falt=1), "okant_falt")


# --- Prisversion (R9) -------------------------------------------------------------


def test_prisversion_ar_12_tecken_och_foljer_innehallet(tmp_path: Path) -> None:
    text = PRISREGLER.read_text(encoding="utf-8")
    forsta = tmp_path / "a.toml"
    andra = tmp_path / "b.toml"
    forsta.write_text(text, encoding="utf-8")
    andra.write_text(text, encoding="utf-8")
    assert len(las_prisregler(forsta).prisversion) == 12
    assert las_prisregler(forsta).prisversion == las_prisregler(andra).prisversion


def test_prisversion_andras_nar_filen_andras(tmp_path: Path) -> None:
    text = PRISREGLER.read_text(encoding="utf-8")
    fil = tmp_path / "prisregler.toml"
    fil.write_text(text, encoding="utf-8")
    fore = las_prisregler(fil).prisversion
    fil.write_text(text.replace("pris = 4000", "pris = 4400"), encoding="utf-8")
    assert las_prisregler(fil).prisversion != fore


def test_fil_som_inte_ar_toml_underkanns(tmp_path: Path) -> None:
    fil = tmp_path / "prisregler.toml"
    fil.write_text("pris = ", encoding="utf-8")
    with pytest.raises(FelIPrisreglerna, match="TOML"):
        las_prisregler(fil)


def test_kallan_laser_filen_en_gang(tmp_path: Path) -> None:
    fil = tmp_path / "prisregler.toml"
    fil.write_text(PRISREGLER.read_text(encoding="utf-8"), encoding="utf-8")
    kalla = TomlPrisregelKalla(fil)
    fil.write_text("trasig", encoding="utf-8")
    assert kalla.prisregler().grundpaket.pris == 4000
