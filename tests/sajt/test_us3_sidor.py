"""Eventtypsidorna, Om oss och Vanliga frågor (US3-1, US3-2, US3-4 och US3-7, contracts/sajt.md)."""

import html
import json
import re
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
INNEHALL = ROT / "tests" / "data" / "innehall"
EVENTTYPER = INNEHALL / "eventtyp.json"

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

# Platshållarna i redaktionell text (contracts/innehallsmodell.md, T339, T340).
PLATSHALLARE = re.compile(r"\{(?:pris|kontakt|foretag):[^}]*\}")
# Allt som liknar en platshållare, också med fel form, till exempel `{Pris:timmar}`.
LIKNAR_PLATSHALLARE = re.compile(r"\{\s*(?:pris|kontakt|foretag)\s*[:.]", re.IGNORECASE)
SVARSTID = "oftast inom 1–3 dagar"
"""FR-049, med `{kontakt:svarstid}` ifylld från `kontakt.svarstid` i content/sv/ui.toml."""
F_SKATT = "DJ Piggvar drivs av Exempelbolaget AB, som är godkänt för F-skatt."
"""`{foretag:f_skatt}` ifylld med varumärket och bolagsnamnet i tests/data/foretag.toml
(contracts/innehallsmodell.md, ägarens beslut 2026-12-22)."""


def _sida(html_sidor: dict[str, str], adress: str) -> str:
    return html.unescape(html_sidor[adress.strip("/") + "/index.html"])


def _dokument() -> dict[str, dict]:
    return {d["id"]: d for d in json.loads(EVENTTYPER.read_text(encoding="utf-8"))}


def _texter_pa_sidan(dokument: dict) -> list[str]:
    """Rubriken, ingressen, sektionsrubrikerna och alla stycken i en eventtyp eller en sida,
    delade vid platshållarna, eftersom sidan visar dem ifyllda."""
    sektioner = dokument.get("sektioner", [])
    sektionsrubriker = [sektion["rubrik"]["sv"] for sektion in sektioner]
    stycken = [stycke["sv"] for sektion in sektioner for stycke in sektion["stycken"]]
    ingress = [dokument["ingress"]["sv"]] if "ingress" in dokument else []
    texter = [dokument["rubrik"]["sv"], *ingress, *sektionsrubriker, *stycken]
    return [del_.strip() for text in texter for del_ in PLATSHALLARE.split(text) if del_.strip()]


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


# --- Om oss och Vanliga frågor (T338, FR-047, research R12 och R26) -----------------------------

OM_OSS = "/om-oss/"
VANLIGA_FRAGOR = "/vanliga-fragor/"
AMNEN_I_FR047 = [
    "ingar",
    "uppsattning",
    "speltid",
    "musik",
    "formote",
    "framforhallning",
    "svarstid",
    "betalning",
    "avbokning",
    "reserv",
    "resor",
    "onskelatar",
    "ljus_och_ljud",
    "publiken",
    "forfragan",
]
JSON_LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.DOTALL)


def _fragor() -> list[dict]:
    return json.loads((INNEHALL / "fraga.json").read_text(encoding="utf-8"))


def _sidans_dokument(sid_id: str) -> dict:
    """Dokumentet med id:t i sida.json (contracts/innehallsmodell.md, `sida`)."""
    sidor = json.loads((INNEHALL / "sida.json").read_text(encoding="utf-8"))
    return next(sida for sida in sidor if sida["id"] == sid_id)


def _lasbar_text(text: str) -> str:
    """Texten utan taggar, med ett vanligt mellanslag mellan orden."""
    utan_taggar = re.sub(r"<[^>]+>", " ", html.unescape(text))
    return " ".join(utan_taggar.replace("\u00a0", " ").split())


def _huvudinnehall(sida: str) -> str:
    """Sidans `<main>`, utan sidhuvudet och sidfoten som står på varje sida."""
    traff = re.search(r"<main\b.*?</main>", sida, re.DOTALL)
    assert traff, "sidan saknar <main>"
    return traff.group(0)


def _svarets_fasta_delar(fraga: dict) -> list[str]:
    """Delarna av svaret mellan platshållarna, som ska stå ordagrant på sidan."""
    delar = PLATSHALLARE.split(fraga["svar"]["sv"])
    return [_lasbar_text(del_) for del_ in delar if del_.strip()]


def _jsonld_objekt(sida: str) -> list[dict]:
    """Alla objekt i sidans JSON-LD-block, också de i en `@graph`."""
    objekt: list[dict] = []
    for block in JSON_LD.findall(sida):
        data = json.loads(block)
        objekt.extend(data if isinstance(data, list) else data.get("@graph", [data]))
    return objekt


def _av_typ(sida: str, typ: str) -> list[dict]:
    return [objekt for objekt in _jsonld_objekt(sida) if objekt.get("@type") == typ]


def _fragorna_i_faqpage(html_sidor: dict[str, str]) -> list[dict]:
    sidor = _av_typ(html_sidor[VANLIGA_FRAGOR.strip("/") + "/index.html"], "FAQPage")
    assert len(sidor) == 1
    return sidor[0]["mainEntity"]


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("adress", [OM_OSS, VANLIGA_FRAGOR])
def test_us3_s1_sidan_finns(adress: str, html_sidor: dict[str, str]) -> None:
    assert adress.strip("/") + "/index.html" in html_sidor


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("adress", [OM_OSS, VANLIGA_FRAGOR])
def test_us3_s1_sidans_rubrik_och_text_finns_i_html_utan_javascript(
    adress: str, html_sidor: dict[str, str]
) -> None:
    """Rubriken, ingressen och sektionerna ur `sida`-dokumentet med sidans id (T335)."""
    sida = _sida(html_sidor, adress)
    dokument = _sidans_dokument(adress.strip("/"))

    saknas = [text for text in _texter_pa_sidan(dokument) if text not in sida]

    assert saknas == []


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("adress", [OM_OSS, VANLIGA_FRAGOR])
def test_us3_s1_sidans_titel_kommer_fran_sidans_dokument(
    adress: str, html_sidor: dict[str, str]
) -> None:
    titel = _sidans_dokument(adress.strip("/"))["titel"]["sv"]

    assert f"<title>{titel}</title>" in _sida(html_sidor, adress)


@pytest.mark.scenario("001", "us3_s1")
def test_us3_s1_fragorna_och_svaren_finns_i_html_utan_javascript(
    html_sidor: dict[str, str],
) -> None:
    sida = _lasbar_text(html_sidor[VANLIGA_FRAGOR.strip("/") + "/index.html"])
    texter = [_lasbar_text(f["fraga"]["sv"]) for f in _fragor()]
    texter += [del_ for f in _fragor() for del_ in _svarets_fasta_delar(f)]

    saknas = [text for text in texter if text not in sida]

    assert saknas == []


@pytest.mark.scenario("001", "us3_s7")
@pytest.mark.parametrize("amne", AMNEN_I_FR047)
def test_us3_s7_varje_amne_i_fr047_besvaras_pa_vanliga_fragor(
    amne: str, html_sidor: dict[str, str]
) -> None:
    sida = _lasbar_text(html_sidor[VANLIGA_FRAGOR.strip("/") + "/index.html"])
    fragor = [_lasbar_text(f["fraga"]["sv"]) for f in _fragor() if f["amne"] == amne]

    assert fragor, f"ingen fråga har ämnet {amne}"
    assert [fraga for fraga in fragor if fraga not in sida] == []


@pytest.mark.scenario("001", "us3_s7")
def test_us3_s7_inga_platshallare_star_kvar_pa_vanliga_fragor(
    html_sidor: dict[str, str],
) -> None:
    sida = html_sidor[VANLIGA_FRAGOR.strip("/") + "/index.html"]

    assert PLATSHALLARE.findall(sida) == []


@pytest.mark.scenario("001", "us3_s2")
def test_us3_s2_faqpage_har_en_question_per_fraga(html_sidor: dict[str, str]) -> None:
    fragor = _fragorna_i_faqpage(html_sidor)

    assert [fraga["@type"] for fraga in fragor] == ["Question"] * len(_fragor())
    assert sorted(fraga["name"] for fraga in fragor) == sorted(f["fraga"]["sv"] for f in _fragor())


@pytest.mark.scenario("001", "us3_s2")
def test_us3_s2_varje_question_har_ett_svar_med_ifyllda_priser(
    html_sidor: dict[str, str],
) -> None:
    svar = [fraga["acceptedAnswer"] for fraga in _fragorna_i_faqpage(html_sidor)]

    assert {s["@type"] for s in svar} == {"Answer"}
    assert [s for s in svar if not s["text"].strip() or PLATSHALLARE.search(s["text"])] == []


@pytest.mark.scenario("001", "us3_s2")
def test_us3_s2_om_oss_ar_en_aboutpage(html_sidor: dict[str, str]) -> None:
    sida = html_sidor[OM_OSS.strip("/") + "/index.html"]

    assert len(_av_typ(sida, "AboutPage")) == 1


# --- Platshållarna i all redaktionell text (T339, T340, contracts/innehallsmodell.md) ----------


@pytest.mark.scenario("001", "us3_s1")
def test_us3_s1_ingen_platshallare_star_kvar_pa_nagon_sida(html_sidor: dict[str, str]) -> None:
    """Varken i texten, i `<title>`, i meta-beskrivningen eller i JSON-LD."""
    kvar = {sida: LIKNAR_PLATSHALLARE.findall(text) for sida, text in html_sidor.items()}

    assert {sida: traffar for sida, traffar in kvar.items() if traffar} == {}


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("eventtyp", ADRESSER)
def test_us3_s1_eventtypsidan_visar_svarstiden_fran_sprakfilen(
    eventtyp: str, html_sidor: dict[str, str]
) -> None:
    assert SVARSTID in _lasbar_text(_sida(html_sidor, ADRESSER[eventtyp]))


@pytest.mark.scenario("001", "us3_s1")
def test_us3_s1_om_oss_visar_f_skatt_fran_foretagsuppgifterna(html_sidor: dict[str, str]) -> None:
    huvudinnehall = _lasbar_text(_huvudinnehall(_sida(html_sidor, OM_OSS)))

    assert F_SKATT in huvudinnehall
    # Sidfoten säger "drivs av" på varje sida (FR-041), så bara Om oss egen text räknas.
    assert huvudinnehall.count("drivs av") == 1, "meningen om bolaget ska inte upprepas"


@pytest.mark.scenario("001", "us3_s7")
def test_us3_s7_vanliga_fragor_visar_svarstiden_och_f_skatt_ifyllda(
    html_sidor: dict[str, str],
) -> None:
    sida = _lasbar_text(_sida(html_sidor, VANLIGA_FRAGOR))

    assert f"Vi svarar {SVARSTID} på en förfrågan." in sida
    assert F_SKATT in sida
