"""Skriptet som gör om GeoNames postnummer till data/postnummer.json (research R8, T038)."""

import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import bygg_postnummer as skript

OKAND = "okänd"


KOMMUNNAMN = {"0580": "Linköping", "0581": "Norrköping", "1480": "Göteborg", "0180": "Stockholm"}


def _rad(postnummer: str, ort: str, lan: str, kommunkod: str = "", lankod: str = "E") -> str:
    """En rad i GeoNames format: land, postnummer, ort, län, länskod, kommunens namn, kommunkod,
    två tomma kolumner, latitud, longitud och noggrannhet, separerade med tabb."""
    falt = [
        "SE",
        postnummer,
        ort,
        lan,
        lankod,
        KOMMUNNAMN.get(kommunkod, ""),
        kommunkod,
        "",
        "",
        "58.4",
        "15.6",
        "4",
    ]
    return "\t".join(falt)


OG = "Östergötland"
VG = "Västra Götaland"
GEONAMES = "\n".join(
    [
        _rad("582 22", "Linköping", OG, "0580"),
        _rad("582 23", "Linköping", OG),
        _rad("602 22", "Norrköping", OG, "0581"),
        _rad("590 10", "Boxholm", OG),
        _rad("411 05", "Göteborg", VG, "1480", lankod="O"),
        _rad("411 06", "Göteborg", VG, lankod="O"),
        _rad("411 07", "Göteborg", VG, lankod="28"),
        _rad("438 00", "Landvetter", VG, "1401", lankod="O"),
        _rad("438 01", "Landvetter", VG, "1481", lankod="O"),
        _rad("438 02", "Landvetter", VG, lankod="O"),
        _rad("111 20", "Stockholm", "Stockholm", "0180", lankod="AB"),
        _rad("111 99", "Göteborg", "Stockholm", lankod="AB"),
    ]
)


@pytest.fixture
def poster() -> list[skript.Post]:
    return skript.las_geonames(GEONAMES)


def test_raderna_lases_med_normaliserat_postnummer(poster: list[skript.Post]) -> None:
    assert poster[0] == skript.Post("58222", "Linköping", "Östergötland", "0580", "Linköping")
    assert poster[1].kommunkod is None


def test_kommunkoden_anvands_nar_den_finns(poster: list[skript.Post]) -> None:
    koppling = skript.koppla(poster, tillagg={})
    assert koppling["58222"] == "0580"
    assert koppling["11120"] == "0180"


def test_kommunernas_namn_kommer_fran_geonames(poster: list[skript.Post]) -> None:
    namn = skript.kommunnamn(poster)
    assert namn["0580"] == "Linköping"
    assert namn["0581"] == "Norrköping"
    assert namn["1480"] == "Göteborg"
    assert list(namn) == sorted(namn)


def test_kommuner_utan_namn_i_geonames_tas_inte_med(poster: list[skript.Post]) -> None:
    assert "1401" not in skript.kommunnamn(poster)  # bara med i tilläggen, utan namn


def test_kommunkoder_utan_namn_rapporteras(poster: list[skript.Post]) -> None:
    koppling = skript.koppla(poster, tillagg={"59010": "0560"})
    assert skript.kommunkoder_utan_namn(koppling, skript.kommunnamn(poster)) == [
        "0560",
        "1401",
        "1481",
    ]


def test_ortnamnet_inom_samma_lan_fyller_i_luckor(poster: list[skript.Post]) -> None:
    koppling = skript.koppla(poster, tillagg={})
    assert koppling["58223"] == "0580"
    assert koppling["41106"] == "1480"
    assert koppling["41107"] == "1480"  # länet räknas på namnet, inte på koden


def test_ortnamnet_i_ett_annat_lan_raknas_inte(poster: list[skript.Post]) -> None:
    assert skript.koppla(poster, tillagg={})["11199"] == OKAND


def test_ort_med_flera_kommuner_loses_inte(poster: list[skript.Post]) -> None:
    assert skript.koppla(poster, tillagg={})["43802"] == OKAND


def test_ort_utan_nagon_kand_kommun_blir_okand(poster: list[skript.Post]) -> None:
    assert skript.koppla(poster, tillagg={})["59010"] == OKAND


def test_manuella_tillagg_gar_fore(poster: list[skript.Post]) -> None:
    koppling = skript.koppla(poster, tillagg={"59010": "0560", "43802": "1401", "58222": "0581"})
    assert koppling["59010"] == "0560"
    assert koppling["43802"] == "1401"
    assert koppling["58222"] == "0581"


def test_rapporten_listar_olosta_postnummer_i_ostergotland_och_vastra_gotaland(
    poster: list[skript.Post],
) -> None:
    koppling = skript.koppla(poster, tillagg={})
    rader = skript.rapport(poster, koppling)
    assert any("590 10" in rad and "Boxholm" in rad for rad in rader)
    assert any("438 02" in rad and "Landvetter" in rad for rad in rader)
    assert not any("111 99" in rad for rad in rader)  # Stockholms län ingår inte
    assert not any("582 23" in rad for rad in rader)  # löst via ortnamnet


def test_tillaggen_lases_och_kontrolleras(tmp_path: Path) -> None:
    fil = tmp_path / "tillagg.toml"
    fil.write_text('[postnummer]\n"590 10" = "0560"\n', encoding="utf-8")
    assert skript.las_tillagg(fil) == {"59010": "0560"}
    fil.write_text('[postnummer]\n"59010" = "560"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="59010"):
        skript.las_tillagg(fil)


def test_skriptet_skriver_filen_fran_en_zip(tmp_path: Path) -> None:
    arkiv = tmp_path / "SE.zip"
    with zipfile.ZipFile(arkiv, "w") as zip_:
        zip_.writestr("SE.txt", GEONAMES)
    tillagg = tmp_path / "tillagg.toml"
    tillagg.write_text('[postnummer]\n"59010" = "0560"\n', encoding="utf-8")
    ut = tmp_path / "postnummer.json"
    skript.main([str(arkiv), "--tillagg", str(tillagg), "--ut", str(ut), "--hamtad", "2026-12-12"])
    data = json.loads(ut.read_text(encoding="utf-8"))
    assert data["kalla"].startswith("GeoNames")
    assert data["hamtad"] == "2026-12-12"
    assert data["antal"] == len(data["postnummer"]) == 12
    assert data["postnummer"]["59010"] == "0560"
    assert list(data["postnummer"]) == sorted(data["postnummer"])
    assert data["kommuner"] == {
        "0180": "Stockholm",
        "0580": "Linköping",
        "0581": "Norrköping",
        "1480": "Göteborg",
    }


def test_skriptet_las_en_textfil(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    text = tmp_path / "SE.txt"
    text.write_text(GEONAMES, encoding="utf-8")
    tillagg = tmp_path / "tom.toml"
    tillagg.write_text("[postnummer]\n", encoding="utf-8")
    ut = tmp_path / "postnummer.json"
    skript.main([str(text), "--tillagg", str(tillagg), "--ut", str(ut)])
    assert json.loads(ut.read_text(encoding="utf-8"))["postnummer"]["59010"] == OKAND
    assert "590 10" in capsys.readouterr().out
