"""Eventtypsidorna och startsidans länkar till dem (US3-1 och US3-4, contracts/sajt.md)."""

import html
import json
import re
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
EVENTTYPER = ROT / "tests" / "data" / "innehall" / "eventtyp.json"

# Eventtypens id i prisreglerna och adressen i contracts/sajt.md (student har adressen studentfest).
ADRESSER = {
    "brollop": "/brollop/",
    "foretagsfest": "/foretagsfest/",
    "fodelsedag": "/fodelsedag/",
    "student": "/studentfest/",
    "klubb": "/klubb/",
    "privatfest": "/privatfest/",
}
KALKYLATORN = "/pris-och-boka/?eventtyp="


def _sida(html_sidor: dict[str, str], adress: str) -> str:
    return html.unescape(html_sidor[adress.strip("/") + "/index.html"])


def _dokument() -> dict[str, dict]:
    return {d["id"]: d for d in json.loads(EVENTTYPER.read_text(encoding="utf-8"))}


def _texter_pa_sidan(dokument: dict) -> list[str]:
    """Rubriken, ingressen, sektionsrubrikerna och alla stycken i ett eventtypsdokument."""
    sektioner = dokument["sektioner"]
    sektionsrubriker = [sektion["rubrik"]["sv"] for sektion in sektioner]
    stycken = [stycke["sv"] for sektion in sektioner for stycke in sektion["stycken"]]
    return [dokument["rubrik"]["sv"], dokument["ingress"]["sv"], *sektionsrubriker, *stycken]


def _andra_eventtypers_ingresser(eventtyp: str) -> list[str]:
    return [d["ingress"]["sv"] for id_, d in _dokument().items() if id_ != eventtyp]


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("eventtyp", ADRESSER)
def test_us3_s1_eventtypsidans_innehall_finns_i_html_utan_javascript(
    eventtyp: str, html_sidor: dict[str, str]
) -> None:
    sida = _sida(html_sidor, ADRESSER[eventtyp])

    saknas = [text for text in _texter_pa_sidan(_dokument()[eventtyp]) if text not in sida]

    assert saknas == []


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("eventtyp", ADRESSER)
def test_us3_s1_startsidan_visar_eventtypens_kort_text_utan_javascript(
    eventtyp: str, html_sidor: dict[str, str]
) -> None:
    start = html.unescape(html_sidor["index.html"])

    assert _dokument()[eventtyp]["kort_text"]["sv"] in start


@pytest.mark.scenario("001", "us3_s4")
@pytest.mark.parametrize("eventtyp", ADRESSER)
def test_us3_s4_eventtypsidan_lankar_till_kalkylatorn_med_eventtypen_forvald(
    eventtyp: str, html_sidor: dict[str, str]
) -> None:
    sida = _sida(html_sidor, ADRESSER[eventtyp])

    assert f'href="{KALKYLATORN}{eventtyp}"' in sida


@pytest.mark.scenario("001", "us3_s4")
@pytest.mark.parametrize("eventtyp", ADRESSER)
def test_us3_s4_varje_eventtypsida_har_egen_text(eventtyp: str, html_sidor: dict[str, str]) -> None:
    sida = _sida(html_sidor, ADRESSER[eventtyp])

    andras = [text for text in _andra_eventtypers_ingresser(eventtyp) if text in sida]

    assert _dokument()[eventtyp]["ingress"]["sv"] in sida
    assert andras == []


@pytest.mark.scenario("001", "us3_s4")
@pytest.mark.parametrize("eventtyp", ADRESSER)
def test_us3_s4_startsidan_lankar_till_eventtypsidan(
    eventtyp: str, html_sidor: dict[str, str]
) -> None:
    start = html_sidor["index.html"]

    assert f'href="{ADRESSER[eventtyp]}"' in start


def _lanktexter(sida: str, adress: str) -> list[str]:
    """Texten i varje länk på sidan som går till adressen, utan taggar och extra mellanslag."""
    lankar = re.findall(rf'<a href="{re.escape(adress)}"[^>]*>(.*?)</a>', sida, re.DOTALL)
    return [" ".join(re.sub(r"<[^>]+>", " ", lank).split()) for lank in lankar]


@pytest.mark.scenario("001", "us3_s4")
@pytest.mark.parametrize("eventtyp", ADRESSER)
def test_us3_s4_startsidans_lank_har_eventtypsidans_rubrik_som_text(
    eventtyp: str, html_sidor: dict[str, str]
) -> None:
    start = html.unescape(html_sidor["index.html"])

    rubrik = _dokument()[eventtyp]["rubrik"]["sv"]

    assert rubrik in _lanktexter(start, ADRESSER[eventtyp])
