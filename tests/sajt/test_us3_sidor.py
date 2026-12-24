"""Eventtypsidorna, Om oss, Vanliga frågor, Kontakt, Integritet, Bokningsvillkor,
områdessidorna, Utrustning och startsidans prisavsnitt (US3-1, US3-2, US3-4–US3-7, US3-13,
FR-022 och FR-052, contracts/sajt.md)."""

import html
import json
import re
import shutil
import subprocess
import tomllib
from collections.abc import Callable
from datetime import date
from functools import partial
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.gemensamt.adaptrar.mallar import datum
from djpiggvar.ingangar.bygg import Skripten, kor_bygget
from djpiggvar.prissattning import las_prisregler

ROT = Path(__file__).resolve().parents[2]
INNEHALL = ROT / "tests" / "data" / "innehall"
EVENTTYPER = INNEHALL / "eventtyp.json"
SIDFOTENS_MALL = ROT / "templates" / "delar" / "sidfot.html.j2"
UI = tomllib.loads((ROT / "content" / "sv" / "ui.toml").read_text(encoding="utf-8"))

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
UTRUSTNING = "/utrustning/"
"""Sidan Utrustning med id:t `utrustning` i sida.json (spec revision 16, research R55)."""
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
@pytest.mark.parametrize("adress", [OM_OSS, VANLIGA_FRAGOR, UTRUSTNING])
def test_us3_s1_sidan_finns(adress: str, html_sidor: dict[str, str]) -> None:
    assert adress.strip("/") + "/index.html" in html_sidor


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("adress", [OM_OSS, VANLIGA_FRAGOR, UTRUSTNING])
def test_us3_s1_sidans_rubrik_och_text_finns_i_html_utan_javascript(
    adress: str, html_sidor: dict[str, str]
) -> None:
    """Rubriken, ingressen och sektionerna ur `sida`-dokumentet med sidans id (T335)."""
    sida = _sida(html_sidor, adress)
    dokument = _sidans_dokument(adress.strip("/"))

    saknas = [text for text in _texter_pa_sidan(dokument) if text not in sida]

    assert saknas == []


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("adress", [OM_OSS, VANLIGA_FRAGOR, UTRUSTNING])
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


# --- Kontakt, Integritet, Bokningsvillkor och områdessidorna (T343, skiva C, research R54) -----

START = "/"
PRIS_OCH_BOKA = "/pris-och-boka/"
KONTAKT = "/kontakt/"
INTEGRITET = "/integritet/"
BOKNINGSVILLKOR = "/bokningsvillkor/"
OMRADEN = {
    "linkoping-och-ostergotland": "/dj-linkoping-och-ostergotland/",
    "goteborgsregionen": "/dj-goteborg/",
}
"""Områdets id i CMS:et (contracts/innehallsmodell.md, `omrade`) och adressen i
contracts/sajt.md. Två områdessidor sedan 2026-12-23 (FR-046, research R54 punkt 10)."""
OSTERGOTLAND = OMRADEN["linkoping-och-ostergotland"]
UTGANGNA_OMRADESSIDOR = ["/dj-linkoping/", "/dj-norrkoping/", "/dj-ostergotland/"]
"""Sidorna för Linköping, Norrköping och Östergötland utgår (research R54 punkt 10)."""
RESAN_I_LINKOPING_INGAR = "Resan till en fest i Linköping ingår i priset."
"""Texten `omrade.resa_ingar` i content/sv/ui.toml med orten Linköping (research R54 punkt 10)."""
SKIVA_C = [KONTAKT, INTEGRITET, BOKNINGSVILLKOR, *OMRADEN.values()]
ALLA_ADRESSER = [
    START,
    PRIS_OCH_BOKA,
    *ADRESSER.values(),
    OM_OSS,
    VANLIGA_FRAGOR,
    UTRUSTNING,
    *SKIVA_C,
]
"""Sidorna i contracts/sajt.md utom DJ-sidorna, som hör till US4 (research R54 punkt 1)."""

BOLAGET = "Exempelbolaget AB"
ORGANISATIONSNUMMER = "556677-8899"
EPOST = "djpiggvar@exempel.se"
FORETAGSUPPGIFTER = [
    "Företagsuppgifter",
    BOLAGET,
    "DJ Piggvar är ett varumärke hos Exempelbolaget AB",
    ORGANISATIONSNUMMER,
    "SE556677889901",
    "godkänt för F-skatt",
    "Exempelgatan 1",
    "582 22",
    EPOST,
    "013-00 00 00",
    "faktura@exempel.se",
]
"""Kontakts avsnitt "Företagsuppgifter" med uppgifterna i FR-042 ur tests/data/foretag.toml.
Varumärket med meningen `mejl.sidfot_varumarke` i content/sv/ui.toml, eftersom uppgifterna
visas likadant överallt (FR-044). Telefonen visas eftersom testdatan har ett nummer
(contracts/sajt.md: "telefon (om det finns)"). Ingen fakturaadress, eftersom testdatan
inte har någon som skiljer sig från postadressen."""
UPPGIFTER_PA_INTEGRITET = [
    "personuppgiftsansvarig",
    BOLAGET,
    EPOST,
    "rättslig grund",
    "Amazon Web Services",
    "Drift av sajten, lagring av förfrågningar och utskick av mejl",
    "Sverige (eu-north-1)",
    "Sanity",
    "Redigeringsverktyg för DJ:arnas presentationer och omdömen",
    "Belgien (EU)",
    "12 månader",
    "raderas automatiskt inom några dagar",
    "Integritetsskyddsmyndigheten",
]
"""FR-043 och contracts/sajt.md (*Kontakt och Integritet*): den personuppgiftsansvarige med
kontaktuppgifter, den rättsliga grunden, personuppgiftsbiträdena i tests/data/foretag.toml,
lagringstiderna (förfrågningar 12 månader efter eventet, IP-hashar raderas automatiskt inom
några dagar) och rätten att klaga hos IMY."""
AMNEN_I_FR048 = ["bindande", "betalning", "avbokning", "ångerrätt", "ansvar"]
MUSIKLICENSER_I_FR048 = [
    "Stim",
    "SAMI",
    "hyr lokalen av",
    "ansvarar för",
    "betalar",
    "pris omfattar inte",
]
"""Tillägget i FR-048 (research R54 punkt 9): stycket om musiklicenser säger att kunden, eller
den som kunden hyr lokalen av, ansvarar för och betalar licenserna (Stim och SAMI), och att
DJ Piggvars pris inte omfattar dem. Texten skrivs i ni-form, som resten av villkoren."""
LANKAR_OM_MUSIKLICENSER = ['href="https://www.stim.se/"', 'href="https://www.sami.se/"']
"""Stycket hänvisar till Stim och SAMI i stället för att säga vilka fester som är undantagna
(research R54 punkt 9)."""
VILLKOR_I_R54 = ["14 dagar", "50 %", "30 dagar"]
"""Ägarens beslut i research R54 punkt 2: avbokning utan kostnad till 14 dagar före eventet,
50 % av det överenskomna priset vid senare avbokning och 30 dagars betalningstid."""
IMY = 'href="https://www.imy.se'
BOKNINGSVILLKOREN_GALLER_FRAN = date(2026, 12, 23)
"""Stycket om musiklicenser är ett nytt villkor, så villkoren gäller från dagen då ägaren
godkände dem (research R54 punkt 11)."""
META_BESKRIVNING = re.compile(r'<meta\s+name="description"\s+content="([^"]*)"')
SIDOR_MED_PRISER = {START, PRIS_OCH_BOKA, VANLIGA_FRAGOR, UTRUSTNING, *OMRADEN.values()}
"""Sidor med priser från prisreglerna, som dateras med det senaste av dokumentets datum och
prisreglernas senaste ändring (research R26, R54 punkt 5). Utrustning visar priserna från
prisreglerna (US3-13), och Start har prisavsnittet (FR-022)."""


def _fil(adress: str) -> str:
    """Filen i dist/ för adressen: `/` ger `index.html`, `/kontakt/` ger `kontakt/index.html`."""
    return (adress.strip("/") + "/index.html").lstrip("/")


def _las_json(filnamn: str) -> Any:
    return json.loads((INNEHALL / filnamn).read_text(encoding="utf-8"))


def _omraden() -> dict[str, dict]:
    return {d["id"]: d for d in _las_json("omrade.json")}


def _bokningsvillkor() -> dict:
    return _las_json("bokningsvillkor.json")


def _huvudtext(html_sidor: dict[str, str], adress: str) -> str:
    """Den läsbara texten i sidans `<main>`."""
    return _lasbar_text(_huvudinnehall(html_sidor[_fil(adress)]))


def _rik_text(text: dict) -> list[str]:
    """Delarna av en text med begränsad rik text mellan platshållarna, som läsbar text."""
    return [_lasbar_text(del_) for del_ in PLATSHALLARE.split(text["sv"]) if del_.strip()]


def _omradets_texter(omrade: str) -> list[str]:
    """Rubriken, ingressen, sektionerna och `lokalt` i områdets dokument."""
    dokument = _omraden()[omrade]
    texter = [_lasbar_text(text) for text in _texter_pa_sidan(dokument)]
    return texter + _rik_text(dokument.get("lokalt", {"sv": ""}))


def _kronor(belopp: int) -> str:
    return f"{belopp:,}".replace(",", " ") + " kr"


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("adress", SKIVA_C)
def test_us3_s1_sidan_i_skiva_c_finns(adress: str, html_sidor: dict[str, str]) -> None:
    assert _fil(adress) in html_sidor


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("adress", [KONTAKT, INTEGRITET])
def test_us3_s1_kontakt_och_integritet_har_sidans_text_i_html_utan_javascript(
    adress: str, html_sidor: dict[str, str]
) -> None:
    """Rubriken, ingressen och sektionerna ur `sida`-dokumentet med sidans id."""
    sida = _sida(html_sidor, adress)
    dokument = _sidans_dokument(adress.strip("/"))

    saknas = [text for text in _texter_pa_sidan(dokument) if text not in sida]

    assert f"<title>{dokument['titel']['sv']}</title>" in sida
    assert saknas == []


@pytest.mark.scenario("001", "us3_s1")
def test_us3_s1_bokningsvillkorens_text_finns_i_html_utan_javascript(
    html_sidor: dict[str, str],
) -> None:
    sida = _huvudtext(html_sidor, BOKNINGSVILLKOR)

    saknas = [text for text in _rik_text(_bokningsvillkor()["text"]) if text not in sida]

    assert saknas == []


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("omrade", OMRADEN)
def test_us3_s1_omradessidans_text_finns_i_html_utan_javascript(
    omrade: str, html_sidor: dict[str, str]
) -> None:
    sida = _huvudtext(html_sidor, OMRADEN[omrade])

    saknas = [text for text in _omradets_texter(omrade) if text not in sida]

    assert saknas == []


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("adress", UTGANGNA_OMRADESSIDOR)
def test_us3_s1_utgangna_omradessidor_byggs_inte(adress: str, html_sidor: dict[str, str]) -> None:
    assert _fil(adress) not in html_sidor


def _sidfot(sida: str) -> str:
    traff = re.search(r"<footer\b.*?</footer>", sida, re.DOTALL)
    assert traff, "sidan saknar <footer>"
    return traff.group(0)


@pytest.mark.scenario("001", "us3_s5")
@pytest.mark.parametrize("adress", ALLA_ADRESSER)
def test_us3_s5_sidfoten_namner_bolaget_och_lankar_till_kontakt(
    adress: str, html_sidor: dict[str, str]
) -> None:
    """FR-041, med texterna `sidfot.drivs_av` och `sidfot.organisationsnummer` i ui.toml."""
    sidfot = _sidfot(html_sidor[_fil(adress)])

    assert "DJ Piggvar drivs av Exempelbolaget AB" in _lasbar_text(sidfot)
    assert f"Org.nr {ORGANISATIONSNUMMER}" in _lasbar_text(sidfot)
    assert f'href="{KONTAKT}"' in sidfot


def _omradets_rubrik(omrade: str) -> str:
    return str(_omraden()[omrade]["rubrik"]["sv"])


def _sprakfilens_texter(tabell: dict[str, Any]) -> set[str]:
    """Varje text i content/sv/ui.toml, också i undertabellerna."""
    texter = {varde for varde in tabell.values() if isinstance(varde, str)}
    undertabeller = [varde for varde in tabell.values() if isinstance(varde, dict)]
    return texter.union(*(_sprakfilens_texter(under) for under in undertabeller))


@pytest.mark.parametrize("omrade", OMRADEN)
def test_sidfotens_lank_till_omradessidan_star_inte_som_fri_text_i_mallen(omrade: str) -> None:
    """T351, CLAUDE.md regel 5: länktexten kommer från områdets rubrik eller från ui.toml.
    Mallen används också av sidor som renderas utanför bygget, så det är mallen som prövas."""
    assert _omradets_rubrik(omrade) not in SIDFOTENS_MALL.read_text(encoding="utf-8")


@pytest.mark.parametrize("omrade", OMRADEN)
def test_sidfotens_lank_till_omradessidan_har_text_fran_kallan(
    omrade: str, html_sidor: dict[str, str]
) -> None:
    """T351: texten är områdets rubrik i CMS:et eller en text i content/sv/ui.toml."""
    kallans_texter = {_omradets_rubrik(omrade)} | _sprakfilens_texter(UI)
    lanktexter = _lanktexter(_sidfot(html_sidor[_fil(START)]), OMRADEN[omrade])

    assert lanktexter, f"sidfoten länkar inte till {OMRADEN[omrade]}"
    assert [text for text in lanktexter if text not in kallans_texter] == []


@pytest.mark.scenario("001", "us3_s5")
@pytest.mark.parametrize("uppgift", FORETAGSUPPGIFTER)
def test_us3_s5_kontakt_visar_foretagsuppgiften(uppgift: str, html_sidor: dict[str, str]) -> None:
    assert uppgift in _huvudtext(html_sidor, KONTAKT)


@pytest.mark.parametrize("uppgift", UPPGIFTER_PA_INTEGRITET)
def test_fr_043_integritet_visar_uppgiften(uppgift: str, html_sidor: dict[str, str]) -> None:
    assert uppgift.lower() in _huvudtext(html_sidor, INTEGRITET).lower()


def test_fr_043_integritet_lankar_till_imy(html_sidor: dict[str, str]) -> None:
    assert IMY in _huvudinnehall(html_sidor[_fil(INTEGRITET)])


def _stycken_och_listpunkter(sida: str) -> list[str]:
    """Texten i varje `<p>` och `<li>` i sidans `<main>`. Lagringstiderna är en lista."""
    delar = re.findall(r"<(p|li)\b[^>]*>(.*?)</\1>", _huvudinnehall(sida), re.DOTALL)
    return [_lasbar_text(text) for _, text in delar]


def _stycken_om_ip_hashen(sida: str) -> list[str]:
    return [stycke for stycke in _stycken_och_listpunkter(sida) if "IP-adress" in stycke]


def test_fr_043_integritet_lovar_inte_att_ip_hashen_raderas_efter_24_timmar(
    html_sidor: dict[str, str],
) -> None:
    """Räknarens fönster är högst ett dygn och DynamoDB raderar en utgången post med en
    fördröjning, så IP-hashen raderas inom några dagar, inte efter 24 timmar
    (contracts/sajt.md, *Kontakt och Integritet*, agentgranskningen av #182)."""
    stycken = _stycken_om_ip_hashen(html_sidor[_fil(INTEGRITET)])

    assert stycken != []
    assert [stycke for stycke in stycken if "24 timmar" in stycke] == []


@pytest.mark.parametrize("amne", AMNEN_I_FR048)
def test_fr_048_bokningsvillkor_beskriver_amnet(amne: str, html_sidor: dict[str, str]) -> None:
    assert amne in _huvudtext(html_sidor, BOKNINGSVILLKOR).lower()


def _stycken_om_musiklicenser(sida: str) -> list[str]:
    """Texten i varje `<p>` i sidans `<main>` som nämner musiklicenser."""
    return [stycke for stycke in _stycken(sida) if "musiklicens" in stycke.lower()]


@pytest.mark.parametrize("uppgift", MUSIKLICENSER_I_FR048)
def test_fr_048_bokningsvillkoren_sager_vem_som_betalar_musiklicenserna(
    uppgift: str, html_sidor: dict[str, str]
) -> None:
    stycken = _stycken_om_musiklicenser(html_sidor[_fil(BOKNINGSVILLKOR)])

    assert [stycke for stycke in stycken if uppgift in stycke] != []


@pytest.mark.parametrize("lank", LANKAR_OM_MUSIKLICENSER)
def test_fr_048_bokningsvillkoren_lankar_till_stim_och_sami(
    lank: str, html_sidor: dict[str, str]
) -> None:
    assert lank in _huvudinnehall(html_sidor[_fil(BOKNINGSVILLKOR)])


@pytest.mark.parametrize("villkor", VILLKOR_I_R54)
def test_fr_048_bokningsvillkoren_foljer_agarens_beslut(
    villkor: str, html_sidor: dict[str, str]
) -> None:
    assert villkor in _huvudtext(html_sidor, BOKNINGSVILLKOR)


def _datumets_former(dag: date) -> list[str]:
    """Datumet som sajten skriver det ("mån 2 nov 2026") och i ISO-form."""
    return [datum(dag), dag.isoformat()]


def test_fr_048_bokningsvillkor_visar_datumet_villkoren_galler_fran(
    html_sidor: dict[str, str],
) -> None:
    sida = _huvudtext(html_sidor, BOKNINGSVILLKOR)
    galler_fran = date.fromisoformat(_bokningsvillkor()["galler_fran"])

    assert "gäller från" in sida.lower()
    assert [form for form in _datumets_former(galler_fran) if form in sida] != []


def test_fr_048_bokningsvillkoren_galler_fran_2026_12_23(html_sidor: dict[str, str]) -> None:
    sida = _huvudtext(html_sidor, BOKNINGSVILLKOR)

    assert datum(BOKNINGSVILLKOREN_GALLER_FRAN) in sida


def _meta_beskrivning(sida: str) -> str:
    """Innehållet i sidans `<meta name="description">`, tomt om den saknas."""
    traff = META_BESKRIVNING.search(sida)
    return html.unescape(traff.group(1)) if traff else ""


def test_fr_048_bokningsvillkorens_metabeskrivning_namner_musiklicenser(
    html_sidor: dict[str, str],
) -> None:
    """Sökresultatet visar att villkoren tar upp musiklicenser (FR-048, research R54 punkt 9)."""
    beskrivning = _meta_beskrivning(html_sidor[_fil(BOKNINGSVILLKOR)])

    assert "musiklicens" in beskrivning.lower()


def _svarets_html(html_sidor: dict[str, str], fraga: str) -> str:
    """HTML:en för frågan på Vanliga frågor, från frågan till nästa fråga."""
    sida = html.unescape(_huvudinnehall(html_sidor[_fil(VANLIGA_FRAGOR)]))
    delar = [del_ for del_ in sida.split("<details")[1:] if fraga in del_]
    assert len(delar) == 1, f"frågan finns inte en gång på sidan: {fraga}"
    return delar[0]


@pytest.mark.parametrize("amne", ["betalning", "avbokning"])
def test_fr_048_svaret_om_betalning_och_avbokning_lankar_till_bokningsvillkor(
    amne: str, html_sidor: dict[str, str]
) -> None:
    """Ägarens beslut i #175, FR-048 (tillägg 2026-12-23)."""
    fragor = [f["fraga"]["sv"] for f in _fragor() if f["amne"] == amne]

    utan_lank = [
        f for f in fragor if f'href="{BOKNINGSVILLKOR}"' not in _svarets_html(html_sidor, f)
    ]

    assert fragor, f"ingen fråga har ämnet {amne}"
    assert utan_lank == []


def _resekostnader(prisexempel: Callable, omrade: str) -> list[str]:
    """Resekostnaderna till området enligt kalkylatorn, utan tillval och med tillval som
    kräver frakt (toppar), som inte är 0 kr."""
    forslag = [prisexempel(omrade), prisexempel(omrade, frozenset({"toppar"}))]
    belopp = [rad.belopp_inkl_moms for f in forslag for rad in f.rader if rad.typ == "resa"]
    return sorted({_kronor(b) for b in belopp if b})


@pytest.mark.scenario("001", "us3_s6")
@pytest.mark.parametrize("omrade", OMRADEN)
def test_us3_s6_omradessidan_visar_prisexemplet_som_kalkylatorn_ger(
    omrade: str, html_sidor: dict[str, str], prisexempel: Callable
) -> None:
    """Grundpaketet och 4 timmar plus resa, inklusive moms (research R26, T092)."""
    sida = _huvudtext(html_sidor, OMRADEN[omrade])

    assert _kronor(prisexempel(omrade).summa_inkl_moms) in sida
    assert "moms" in sida


@pytest.mark.scenario("001", "us3_s6")
@pytest.mark.parametrize("omrade", OMRADEN)
def test_us3_s6_omradessidan_visar_resekostnaden_som_kalkylatorn_ger(
    omrade: str, html_sidor: dict[str, str], prisexempel: Callable
) -> None:
    sida = _huvudtext(html_sidor, OMRADEN[omrade])

    saknas = [belopp for belopp in _resekostnader(prisexempel, omrade) if belopp not in sida]

    assert saknas == []


RESA_I_HELA_OSTERGOTLAND = re.compile(
    r"\bresan?\b[^.:!?]*\b(?:i|inom|till) (?:hela )?östergötland\b", re.IGNORECASE
)
"""En mening om resan som gäller hela Östergötland, till exempel "Resan till en fest i
Östergötland kostar …". "Övriga Östergötland" (prismodell.zon_ostergotland i
content/sv/ui.toml) räknas inte."""


def _stycken(sida: str) -> list[str]:
    """Texten i varje `<p>` i sidans `<main>`. Prisraderna är inte stycken, så kalkylatorns
    rad "Resa inom Östergötland" (US1-3) räknas inte."""
    stycken = re.findall(r"<p\b[^>]*>(.*?)</p>", _huvudinnehall(sida), re.DOTALL)
    return [_lasbar_text(stycke) for stycke in stycken]


def _stycken_om_resa_i_hela_ostergotland(sida: str) -> list[str]:
    return [stycke for stycke in _stycken(sida) if RESA_I_HELA_OSTERGOTLAND.search(stycke)]


@pytest.mark.scenario("001", "us3_s6")
def test_us3_s6_ostergotlands_omradessida_sager_inte_att_resan_till_linkoping_kostar(
    html_sidor: dict[str, str], prisexempel: Callable
) -> None:
    """Linköping ligger i Östergötland, och kalkylatorn räknar resan dit till 0 kr (zonen
    linkoping i config/prisregler.toml). Östergötlands sida får därför inte säga att resan
    till en fest i Östergötland kostar något (förgranskningen av #182)."""
    sida = html_sidor[_fil(OSTERGOTLAND)]

    assert _resekostnader(prisexempel, "linkoping") == []
    assert _stycken_om_resa_i_hela_ostergotland(sida) == []


@pytest.mark.scenario("001", "us3_s6")
def test_us3_s6_ostergotlands_omradessida_sager_att_resan_i_linkoping_ingar(
    html_sidor: dict[str, str],
) -> None:
    """Prisexemplet gäller övriga Östergötland, och sidan säger att resan i Linköping ingår
    (zonen `linkoping` i config/prisregler.toml, research R54 punkt 8 och 10)."""
    assert RESAN_I_LINKOPING_INGAR in _huvudtext(html_sidor, OSTERGOTLAND)


DJ_BANKENS_EGNA_HOGTALARE = re.compile(r"DJ-bänk\w*\b[^.!?]*\begna högtalare", re.IGNORECASE)
"""En mening som säger att DJ-bänken har egna högtalare. DJ-bänken har inga (research R54
punkt 10). En mening om lokalens egna högtalare, där DJ-bänken nämns efteråt, räknas inte."""


@pytest.mark.parametrize("adress", OMRADEN.values())
def test_omradessidan_sager_inte_att_dj_banken_har_egna_hogtalare(
    adress: str, html_sidor: dict[str, str]
) -> None:
    stycken = _stycken(html_sidor[_fil(adress)])

    assert [stycke for stycke in stycken if DJ_BANKENS_EGNA_HOGTALARE.search(stycke)] == []


@pytest.mark.scenario("001", "us3_s6")
@pytest.mark.parametrize("omrade", OMRADEN)
def test_us3_s6_omradessidan_har_egen_text(omrade: str, html_sidor: dict[str, str]) -> None:
    sida = _huvudtext(html_sidor, OMRADEN[omrade])
    ingresser = {id_: _lasbar_text(d["ingress"]["sv"]) for id_, d in _omraden().items()}

    andras = [text for id_, text in ingresser.items() if id_ != omrade and text in sida]

    assert ingresser[omrade] in sida
    assert andras == []


@pytest.mark.scenario("001", "us3_s6")
@pytest.mark.parametrize("omrade", OMRADEN)
def test_us3_s6_omradessidan_lankar_till_kalkylatorn(
    omrade: str, html_sidor: dict[str, str]
) -> None:
    assert f'href="{PRIS_OCH_BOKA}' in _huvudinnehall(html_sidor[_fil(OMRADEN[omrade])])


@pytest.mark.scenario("001", "us3_s6")
@pytest.mark.parametrize("omrade", OMRADEN)
def test_us3_s6_startsidan_lankar_till_omradessidan(
    omrade: str, html_sidor: dict[str, str]
) -> None:
    """I startsidans innehåll, inte bara i sidfoten (contracts/sajt.md, *Områdessidor*)."""
    assert f'href="{OMRADEN[omrade]}"' in _huvudinnehall(html_sidor["index.html"])


# --- Datering (FR-052, research R26, R54 punkt 5 och 7) -------------------------------------


def _prisreglernas_datum() -> date:
    """Datumet för den senaste commiten som ändrade config/prisregler.toml (research R54
    punkt 5)."""
    utdata = subprocess.run(
        ["git", "log", "-1", "--format=%cs", "--", "config/prisregler.toml"],
        cwd=ROT,
        capture_output=True,
        text=True,
        check=True,
    )
    return date.fromisoformat(utdata.stdout.strip())


def _eventtypens_dokument(eventtyp: str) -> dict:
    return _dokument()[eventtyp]


def _omradets_dokument(omrade: str) -> dict:
    return _omraden()[omrade]


def _dokumentet_for_adressen(adress: str) -> dict:
    """Dokumentet som sidan dateras från (research R54 punkt 7)."""
    kallor: dict[str, Callable[[], dict]] = {
        START: partial(_sidans_dokument, "start"),
        PRIS_OCH_BOKA: partial(_sidans_dokument, "pris-och-boka"),
        OM_OSS: partial(_sidans_dokument, "om-oss"),
        VANLIGA_FRAGOR: partial(_sidans_dokument, "vanliga-fragor"),
        UTRUSTNING: partial(_sidans_dokument, "utrustning"),
        KONTAKT: partial(_sidans_dokument, "kontakt"),
        INTEGRITET: partial(_sidans_dokument, "integritet"),
        BOKNINGSVILLKOR: _bokningsvillkor,
        **{a: partial(_eventtypens_dokument, id_) for id_, a in ADRESSER.items()},
        **{a: partial(_omradets_dokument, id_) for id_, a in OMRADEN.items()},
    }
    return kallor[adress]()


def _godtagna_datum(adress: str) -> set[date]:
    """En sida med priser dateras med det senaste av dokumentets datum och prisreglernas
    (research R26). För de andra sidorna godtas båda läsningarna av research R54 punkt 5."""
    uppdaterad = date.fromisoformat(_dokumentet_for_adressen(adress)["uppdaterad"])
    senaste = max(uppdaterad, _prisreglernas_datum())
    return {senaste} if adress in SIDOR_MED_PRISER else {uppdaterad, senaste}


@pytest.mark.parametrize("adress", ALLA_ADRESSER)
def test_fr_052_sidan_visar_nar_den_senast_uppdaterades(
    adress: str, html_sidor: dict[str, str]
) -> None:
    """Texten `sidfot.senast_uppdaterad` i ui.toml, "Senast uppdaterad {datum}"."""
    sida = _lasbar_text(html_sidor[_fil(adress)])
    texter = [f"Senast uppdaterad {datum(dag)}" for dag in _godtagna_datum(adress)]

    assert [text for text in texter if text in sida] != [], texter


def test_fr_052_404_sidan_dateras_inte(html_sidor: dict[str, str]) -> None:
    """404-sidan dateras inte och finns inte i sitemap (research R54 punkt 7)."""
    assert "Senast uppdaterad" not in html_sidor["404.html"]


# --- Startsidans prisavsnitt (T345, FR-022, contracts/innehallsmodell.md, `sida`) ---------------
# Prisavsnittet har samma form som prismodellen på Pris och boka (tests/sajt/test_pris_och_boka.py):
# en `<section>` med `aria-labelledby="prismodell"`. Klubbens villkor är texten från första gången
# ordet klubb står i avsnittet (tests/sajt/test_prismodell_klubb.py). Beloppen är specens:
# grundpaket 4 000 kr (US1-1), en extra timme 1 000 kr (US1-15), resa i Östergötland 1 250 kr
# (US1-3), frakt till Göteborgsregionen 2 500 kr (US1-5) och klubbens resa 625 kr (US1-15).

SERVICEOMRADET = ["Linköping", "Östergötland", "Göteborgsregionen", "Övriga Sverige"]
"""Serviceområdet i FR-022."""
ALLMANNA_BELOPP = ["4 000 kr", "1 000 kr", "1 250 kr", "2 500 kr"]


def _startsidans_prisavsnitt(html_sidor: dict[str, str]) -> str:
    start = html.unescape(html_sidor["index.html"])
    traff = re.search(r'<section[^>]*aria-labelledby="prismodell".*?</section>', start, re.DOTALL)
    assert traff, "startsidan saknar prisavsnittet"
    return _lasbar_text(traff.group(0))


def _klubbens_start(prisavsnitt: str) -> int:
    traff = re.search(r"(?i)klubb", prisavsnitt)
    assert traff, "prisavsnittet nämner inte klubb"
    return traff.start()


@pytest.mark.parametrize("ort", SERVICEOMRADET)
def test_fr_022_startsidans_prisavsnitt_beskriver_serviceomradet(
    ort: str, html_sidor: dict[str, str]
) -> None:
    assert ort in _startsidans_prisavsnitt(html_sidor)


@pytest.mark.parametrize("belopp", ALLMANNA_BELOPP)
def test_fr_022_startsidans_prisavsnitt_visar_prismodellens_belopp(
    belopp: str, html_sidor: dict[str, str]
) -> None:
    prisavsnitt = _startsidans_prisavsnitt(html_sidor)

    assert belopp in prisavsnitt[: _klubbens_start(prisavsnitt)]


def test_fr_022_startsidans_prisavsnitt_beskriver_klubbens_villkor(
    html_sidor: dict[str, str],
) -> None:
    """Klubbens grundpaket är DJ och 4 timmar för 4 000 kr, utan tillval, och resan till
    övriga Östergötland och Göteborgsregionen kostar 625 kr (FR-060, US1-14, US1-15)."""
    prisavsnitt = _startsidans_prisavsnitt(html_sidor)
    klubbens_del = prisavsnitt[_klubbens_start(prisavsnitt) :]

    assert "4 000 kr" in klubbens_del
    assert re.search(r"\b4 timmar", klubbens_del)
    assert re.search(r"(?i)inga tillval", klubbens_del)
    assert "625 kr" in klubbens_del


# --- Utrustning (T345, US3-13, FR-050, spec revision 16, research R55) --------------------------
# Grundpaketet först och sedan tillvalen i prisreglernas ordning, som designsystemets Equipment
# (design-system/components/Equipment/README.md): ett kort `.dp-equip__item` per del. Priserna
# är specens: grundpaket 4 000 kr (US1-1), toppar 1 250 kr och baslåda 625 kr (US1-2).
# Discoljus, stroboskop, mikrofon och mixer kostar 500 kr exkl. moms i config/prisregler.toml,
# som baslådan, alltså 625 kr. Silent disco och rökmaskin har inget pris (US1-7, US1-13) och
# visar `pris.pa_forfragan` i content/sv/ui.toml.

UTRUSTNINGENS_ORDNING = [
    "grundpaket",
    "toppar",
    "baslada",
    "discoljus",
    "stroboskop",
    "mikrofon",
    "mixer",
    "silent_disco",
    "rokmaskin",
]
PRISER_PA_UTRUSTNING = {
    "grundpaket": "4 000 kr",
    "toppar": "1 250 kr",
    "baslada": "625 kr",
    "discoljus": "625 kr",
    "stroboskop": "625 kr",
    "mikrofon": "625 kr",
    "mixer": "625 kr",
}
UTAN_PRIS = ["silent_disco", "rokmaskin"]
INKL_MOMS = "inkl. moms"
"""`pris.inkl_moms` i content/sv/ui.toml."""
PA_FORFRAGAN = "pris på förfrågan"
"""`pris.pa_forfragan` i content/sv/ui.toml, "Pris på förfrågan", jämförd utan versaler."""
KRAVER = [
    (tillval.id, kravt)
    for tillval in las_prisregler(ROT / "config" / "prisregler.toml").tillval
    for kravt in tillval.kraver
]
"""Tillvalen som kräver ett annat, ur prisreglerna: baslådan kräver toppar (US1-8). Equipment
skriver ut beroendet: "Kräver toppar"."""


def _beskrivning(tillval_id: str) -> str:
    """Den första fasta delen av beskrivningen i tillval_text.json, före en platshållare."""
    texter = _las_json("tillval_text.json")
    text = next((t for t in texter if t["tillval_id"] == tillval_id), None)
    assert text is not None, f"tillval_text.json saknar en text för {tillval_id}"
    return _lasbar_text(PLATSHALLARE.split(text["beskrivning"]["sv"])[0])


def _korten(sida: str) -> list[str]:
    """HTML:en för varje kort på sidan Utrustning, i sidans ordning."""
    return _huvudinnehall(sida).split("dp-equip__item")[1:]


def _kortets_plats(sida: str, tillval_id: str) -> int:
    """Platsen för det första kortet med beskrivningen, -1 om inget kort har den."""
    texter = [_lasbar_text(kort) for kort in _korten(sida)]
    beskrivning = _beskrivning(tillval_id)
    return next((i for i, text in enumerate(texter) if beskrivning in text), -1)


def _kortet_for(sida: str, tillval_id: str) -> str:
    plats = _kortets_plats(sida, tillval_id)
    assert plats >= 0, f"inget kort på Utrustning har beskrivningen för {tillval_id}"
    return _korten(sida)[plats]


def _kortets_text(html_sidor: dict[str, str], tillval_id: str) -> str:
    return _lasbar_text(_kortet_for(_sida(html_sidor, UTRUSTNING), tillval_id))


@pytest.mark.scenario("001", "us3_s13")
def test_us3_s13_grundpaketet_och_tillvalen_star_i_kalkylatorns_ordning(
    html_sidor: dict[str, str],
) -> None:
    sida = _sida(html_sidor, UTRUSTNING)

    platser = [_kortets_plats(sida, tillval_id) for tillval_id in UTRUSTNINGENS_ORDNING]

    assert platser == list(range(len(UTRUSTNINGENS_ORDNING)))


@pytest.mark.scenario("001", "us3_s13")
@pytest.mark.parametrize(("tillval_id", "pris"), PRISER_PA_UTRUSTNING.items())
def test_us3_s13_kortet_visar_priset_inklusive_moms(
    tillval_id: str, pris: str, html_sidor: dict[str, str]
) -> None:
    kort = _kortets_text(html_sidor, tillval_id)

    assert pris in kort
    assert INKL_MOMS in kort


@pytest.mark.scenario("001", "us3_s13")
@pytest.mark.parametrize("tillval_id", UTAN_PRIS)
def test_us3_s13_tillval_utan_pris_visar_pris_pa_forfragan(
    tillval_id: str, html_sidor: dict[str, str]
) -> None:
    kort = _kortets_text(html_sidor, tillval_id)

    assert PA_FORFRAGAN in kort.lower()
    assert re.search(r"\d kr", kort) is None


@pytest.mark.scenario("001", "us3_s13")
@pytest.mark.parametrize(("tillval_id", "kravt"), KRAVER)
def test_us3_s13_kortet_visar_vad_tillvalet_kraver(
    tillval_id: str, kravt: str, html_sidor: dict[str, str]
) -> None:
    assert re.search(rf"(?i)kräver {kravt}", _kortets_text(html_sidor, tillval_id))


@pytest.mark.scenario("001", "us3_s13")
def test_us3_s13_grundpaketets_timmar_fylls_i_fran_prisreglerna(
    html_sidor: dict[str, str],
) -> None:
    """`{pris:timmar}` i grundpaketets beskrivning blir grundpaketets 3 timmar (FR-002)."""
    assert "3 timmars spelning" in _kortets_text(html_sidor, "grundpaket")


def _med_foto_for_topparna(katalog: Path) -> None:
    fil = katalog / "tillval_text.json"
    texter = json.loads(fil.read_text(encoding="utf-8"))
    toppar = next(text for text in texter if text["tillval_id"] == "toppar")
    toppar["foto"] = {"fil": "start-hero", "alt": {"sv": "Provfoto av toppar"}}
    fil.write_text(json.dumps(texter), encoding="utf-8")


def _utrustning_med_foto_for_topparna(tmp_path: Path) -> str:
    """Bygger med ett foto för topparna och returnerar sidan Utrustning."""
    katalog = tmp_path / "innehall"
    shutil.copytree(INNEHALL, katalog)
    _med_foto_for_topparna(katalog)
    kor_bygget(
        utkatalog=tmp_path / "dist",
        innehall_katalog=katalog,
        foretag_fil=ROT / "tests" / "data" / "foretag.toml",
        skripten=Skripten(kompilera_js=False),
    )
    return (tmp_path / "dist" / "utrustning" / "index.html").read_text(encoding="utf-8")


@pytest.mark.scenario("001", "us3_s13")
def test_us3_s13_kortet_visar_fotot_nar_det_finns(tmp_path: Path) -> None:
    kort = _kortet_for(html.unescape(_utrustning_med_foto_for_topparna(tmp_path)), "toppar")

    assert "<picture" in kort
    assert 'alt="Provfoto av toppar"' in kort


def _huvudmenyn(sida: str) -> str:
    traff = re.search(r'<nav class="dp-nav".*?</nav>', sida, re.DOTALL)
    assert traff, "sidan saknar huvudmenyn"
    return traff.group(0)


@pytest.mark.parametrize("adress", ALLA_ADRESSER)
def test_fr_050_huvudmenyn_lankar_till_utrustning(adress: str, html_sidor: dict[str, str]) -> None:
    """Länktexten är "Utrustning" (ägarens val, research R55)."""
    huvudmenyn = _huvudmenyn(html_sidor[_fil(adress)])

    assert "Utrustning" in _lanktexter(huvudmenyn, UTRUSTNING)
