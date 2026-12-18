"""Prismodellen och sidfotens områden (FR-022, FR-046, spec revision 3, issue #43)."""

import re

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


def test_prismodellen_visar_att_resan_ingar_i_linkoping(html_sidor: dict[str, str]) -> None:
    prismodell = _prismodell(html_sidor[PRIS_OCH_BOKA])
    assert "Linköpings kommun: resan ingår." in prismodell
    assert "Övriga Östergötland: resan kostar 1 250 kr." in prismodell


def test_us1_s11_eventtypslistan_borjar_med_en_tom_rad_och_ingen_ar_vald(
    html_sidor: dict[str, str],
) -> None:
    lista = _del(html_sidor[PRIS_OCH_BOKA], r'<select[^>]*id="eventtyp".*?</select>')
    val = re.findall(r"<option([^>]*)>([^<]*)</option>", lista)
    assert val[0] == (' value=""', "")
    assert all("selected" not in attribut for attribut, _ in val)
    assert len(val) > 1
