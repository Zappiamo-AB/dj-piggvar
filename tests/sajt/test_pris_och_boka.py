"""Prismodellen och sidfotens områden (FR-022, FR-046, spec revision 3, issue #43)."""

import json
import re
import shutil
from pathlib import Path

import pytest

from djpiggvar.ingangar.bygg import Skripten, kor_bygget

ROT = Path(__file__).resolve().parents[2]
INNEHALL = ROT / "tests" / "data" / "innehall"

PRIS_OCH_BOKA = "pris-och-boka/index.html"


def _del(html: str, monster: str) -> str:
    traff = re.search(monster, html, re.DOTALL)
    assert traff, monster
    return traff.group(0)


def _sidfot(html: str) -> str:
    return _del(html, r"<footer.*?</footer>")


def _prismodell(html: str) -> str:
    return _del(html, r'<section[^>]*aria-labelledby="prismodell".*?</section>')


def test_sidfoten_lankar_bara_till_ostergotland_och_goteborg_fr046(
    html_sidor: dict[str, str],
) -> None:
    for namn, html in html_sidor.items():
        sidfot = _sidfot(html)
        assert "/dj-ostergotland/" in sidfot, namn
        assert "/dj-goteborg/" in sidfot, namn
        assert "/dj-linkoping/" not in sidfot, namn
        assert "/dj-norrkoping/" not in sidfot, namn


def test_prismodellen_beskriver_grundpaketet_som_speltid(html_sidor: dict[str, str]) -> None:
    prismodell = _prismodell(html_sidor[PRIS_OCH_BOKA])
    assert (
        "Grundpaketet kostar 4 000 kr och innehåller DJ, DJ-bänk och 3 timmars spelning."
        in prismodell
    )
    assert "Varje timme utöver det kostar 1 000 kr." in prismodell


def test_prismodellen_upprepar_inte_tillvalen_fr022(html_sidor: dict[str, str]) -> None:
    prismodell = _prismodell(html_sidor[PRIS_OCH_BOKA])
    assert "Utrustning ni kan lägga till" not in prismodell
    assert "Discoljus" not in prismodell


def test_prismodellen_sager_att_klubb_saknar_djbank_och_tillval_fr022(
    html_sidor: dict[str, str],
) -> None:
    prismodell = _prismodell(html_sidor[PRIS_OCH_BOKA])
    assert (
        "För klubb ingår ingen DJ-bänk och inga tillval, eftersom klubben har egen utrustning."
        " Grundpaketet kostar detsamma."
    ) in prismodell


def test_prismodellen_visar_att_resan_ingar_i_linkoping(html_sidor: dict[str, str]) -> None:
    prismodell = _prismodell(html_sidor[PRIS_OCH_BOKA])
    assert "Linköpings kommun: resan ingår." in prismodell
    assert "Övriga Östergötland: resan kostar 1 250 kr." in prismodell


@pytest.mark.scenario("001", "us1_s11")
def test_us1_s11_eventtypslistan_borjar_med_en_tom_rad_och_ingen_ar_vald(
    html_sidor: dict[str, str],
) -> None:
    lista = _del(html_sidor[PRIS_OCH_BOKA], r'<select[^>]*id="eventtyp".*?</select>')
    val = re.findall(r"<option([^>]*)>([^<]*)</option>", lista)
    assert val[0] == (' value=""', "")
    assert all("selected" not in attribut for attribut, _ in val)
    assert len(val) > 1


def _tillvalsruta(html: str, tillval_id: str) -> str:
    return _del(
        html, rf'<label class="dp-option">(?:(?!</label>).)*value="{tillval_id}".*?</label>'
    )


@pytest.mark.scenario("001", "us1_s12")
def test_us1_s12_varje_tillval_visar_sin_beskrivning_fr050(html_sidor: dict[str, str]) -> None:
    html = html_sidor[PRIS_OCH_BOKA]
    assert '<span class="dp-option__note">Baslåda.</span>' in _tillvalsruta(html, "baslada")
    assert "Toppar, högtalarna som ger ljudet i lokalen." in _tillvalsruta(html, "toppar")
    assert "Rökmaskin. Den hyrs in och bekräftas" in _tillvalsruta(html, "rokmaskin")
    assert "Trådlös mikrofon och mygga (ett paket)." in _tillvalsruta(html, "mikrofon")


@pytest.mark.scenario("001", "us1_s12")
def test_us1_s12_tillvalet_med_foto_visar_fotot_med_alternativtext(tmp_path: Path) -> None:
    katalog = tmp_path / "innehall"
    shutil.copytree(INNEHALL, katalog)
    fil = katalog / "tillval_text.json"
    texter = json.loads(fil.read_text(encoding="utf-8"))
    for text in texter:
        if text["tillval_id"] == "toppar":
            text["foto"] = {"fil": "start-hero", "alt": {"sv": "Provfoto av toppar"}}
    fil.write_text(json.dumps(texter), encoding="utf-8")
    kor_bygget(
        utkatalog=tmp_path / "dist",
        innehall_katalog=katalog,
        foretag_fil=ROT / "tests" / "data" / "foretag.toml",
        skripten=Skripten(kompilera_js=False),
    )
    html = (tmp_path / "dist" / PRIS_OCH_BOKA).read_text(encoding="utf-8")
    ruta = _tillvalsruta(html, "toppar")
    assert "<picture" in ruta
    assert 'alt="Provfoto av toppar"' in ruta


@pytest.mark.scenario("001", "us1_s12")
def test_us1_s12_tillvalet_utan_foto_visar_bara_texten(html_sidor: dict[str, str]) -> None:
    ruta = _tillvalsruta(html_sidor[PRIS_OCH_BOKA], "rokmaskin")
    assert "<picture" not in ruta
    assert "<img" not in ruta
