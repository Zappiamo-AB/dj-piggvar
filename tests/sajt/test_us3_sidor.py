"""Eventtypsidorna, Om oss, Vanliga frågor, Kontakt, Integritet, Bokningsvillkor,
områdessidorna och Utrustning (US3-1, US3-2, US3-4–US3-7, US3-13 och FR-052,
contracts/sajt.md)."""

import html
import json
import os
import re
import shutil
import subprocess
from collections.abc import Callable, Iterable
from datetime import date
from functools import partial
from pathlib import Path
from typing import Any

import pytest
from platshallarna import (
    DRIVS_AV,
    F_SKATT,
    F_SKATTENS_PLATSHALLARE,
    FORETAGET,
    PLATSHALLARE,
    SVARSTIDEN,
    SVARSTIDENS_PLATSHALLARE,
    antal_i_texten,
    ifylld,
)
from sajtkatalog import (
    TESTDATANS_INNEHALL,
    innehallets_katalog,
    las_innehallet,
    las_ogonblicksbilden,
    som_text,
    stycken_som_text,
)

from djpiggvar.gemensamt.adaptrar.mallar import datum
from djpiggvar.ingangar.bygg import Skripten, kor_bygget
from djpiggvar.prissattning import las_prisregler

ROT = Path(__file__).resolve().parents[2]
INNEHALL = TESTDATANS_INNEHALL
"""Ögonblicksbilden, som testerna med en egen katalog bygger från. Testerna av den gemensamma
katalogen jämför med innehållet som den byggdes med (`las_innehallet`, T383 (a))."""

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

# Allt som liknar en platshållare, också med fel form, till exempel `{Pris:timmar}`.
LIKNAR_PLATSHALLARE = re.compile(r"\{\s*(?:pris|kontakt|foretag)\s*[:.]", re.IGNORECASE)


def _dokument() -> dict[str, dict]:
    return {d["id"]: d for d in las_innehallet(os.environ, "eventtyp")}


def _delar_som_text(text: str) -> list[str]:
    """Varje stycke i texten som text, uppdelat i sina `<p>` och med platshållarna ifyllda. Rik
    text från Sanity är HTML, ögonblicksbildens text är oformaterad, och båda jämförs likadant
    (T390)."""
    return stycken_som_text(ifylld(text))


def _en_rad(text: dict) -> str:
    """Ett språkfält utan rik text, som en titel eller en rubrik, med platshållarna ifyllda."""
    return som_text(ifylld(text["sv"]))


def _ingresserna(dokumenten: Iterable[dict]) -> list[str]:
    """Ingresserna som finns. Ingressen är valfri (contracts/innehallsmodell.md, `sida`)."""
    texter = [_en_rad(dokument.get("ingress") or {"sv": ""}) for dokument in dokumenten]
    return [text for text in texter if text]


def _andras_ingresser(dokumenten: dict[str, dict], id_: str) -> list[str]:
    """Ingresserna i de andra dokumenten av samma typ."""
    return _ingresserna(dokument for andra, dokument in dokumenten.items() if andra != id_)


def _titeln(sidan: str) -> str:
    """Texten i sidans `<title>`."""
    traff = re.search(r"<title>(.*?)</title>", sidan, re.DOTALL)
    assert traff, "sidan saknar <title>"
    return som_text(traff.group(1))


def _texter_pa_sidan(dokument: dict) -> list[str]:
    """Rubriken, ingressen, sektionsrubrikerna och alla stycken i en eventtyp eller en sida,
    som text med platshållarna ifyllda (`_delar_som_text`)."""
    sektioner = dokument.get("sektioner", [])
    sektionsrubriker = [sektion["rubrik"]["sv"] for sektion in sektioner]
    stycken = [stycke["sv"] for sektion in sektioner for stycke in sektion["stycken"]]
    texter = [dokument["rubrik"]["sv"], *sektionsrubriker, *stycken]
    return _ingresserna([dokument]) + [del_ for text in texter for del_ in _delar_som_text(text)]


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("eventtyp", ADRESSER)
def test_us3_s1_eventtypsidans_innehall_finns_i_html_utan_javascript(
    eventtyp: str, html_sidor: dict[str, str]
) -> None:
    sida = som_text(html_sidor[_fil(ADRESSER[eventtyp])])

    saknas = [text for text in _texter_pa_sidan(_dokument()[eventtyp]) if text not in sida]

    assert saknas == []


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("eventtyp", ADRESSER)
def test_us3_s1_startsidan_visar_eventtypens_kort_text_utan_javascript(
    eventtyp: str, html_sidor: dict[str, str]
) -> None:
    start = som_text(html_sidor["index.html"])

    assert _en_rad(_dokument()[eventtyp]["kort_text"]) in start


@pytest.mark.scenario("001", "us3_s4")
@pytest.mark.parametrize("eventtyp", ADRESSER)
def test_us3_s4_eventtypsidan_lankar_till_kalkylatorn_med_eventtypen_forvald(
    eventtyp: str, html_sidor: dict[str, str]
) -> None:
    sida = html_sidor[_fil(ADRESSER[eventtyp])]

    assert f'href="{KALKYLATORN}{eventtyp}"' in sida


@pytest.mark.scenario("001", "us3_s4")
@pytest.mark.parametrize("eventtyp", ADRESSER)
def test_us3_s4_varje_eventtypsida_har_egen_text(eventtyp: str, html_sidor: dict[str, str]) -> None:
    sida = som_text(html_sidor[_fil(ADRESSER[eventtyp])])

    egna = _texter_pa_sidan(_dokument()[eventtyp])
    andras = [text for text in _andras_ingresser(_dokument(), eventtyp) if text in sida]

    assert [text for text in egna if text not in sida] == []
    assert andras == []


@pytest.mark.scenario("001", "us3_s4")
@pytest.mark.parametrize("eventtyp", ADRESSER)
def test_us3_s4_startsidan_lankar_till_eventtypsidan(
    eventtyp: str, html_sidor: dict[str, str]
) -> None:
    assert _lanktexter(html_sidor[_fil(START)], ADRESSER[eventtyp]) != []


def _lanktexter(sida: str, adress: str) -> list[str]:
    """Texten i varje länk på sidan som går till adressen, utan taggar och extra mellanslag."""
    lankar = re.findall(rf'<a href="{re.escape(adress)}"[^>]*>(.*?)</a>', sida, re.DOTALL)
    return [som_text(lank) for lank in lankar]


@pytest.mark.scenario("001", "us3_s4")
@pytest.mark.parametrize("eventtyp", ADRESSER)
def test_us3_s4_startsidans_lank_har_eventtypsidans_rubrik_som_text(
    eventtyp: str, html_sidor: dict[str, str]
) -> None:
    rubrik = _en_rad(_dokument()[eventtyp]["rubrik"])

    assert rubrik in _lanktexter(html_sidor["index.html"], ADRESSER[eventtyp])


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
    return list(las_innehallet(os.environ, "fraga"))


def _sidans_dokument(sid_id: str) -> dict:
    """Dokumentet med id:t i sida.json (contracts/innehallsmodell.md, `sida`)."""
    return next(sida for sida in las_innehallet(os.environ, "sida") if sida["id"] == sid_id)


def _huvudinnehall(sida: str) -> str:
    """Sidans `<main>`, utan sidhuvudet och sidfoten som står på varje sida."""
    traff = re.search(r"<main\b.*?</main>", sida, re.DOTALL)
    assert traff, "sidan saknar <main>"
    return traff.group(0)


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
    sidor = _av_typ(html_sidor[_fil(VANLIGA_FRAGOR)], "FAQPage")
    assert len(sidor) == 1
    return sidor[0]["mainEntity"]


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("adress", [OM_OSS, VANLIGA_FRAGOR, UTRUSTNING])
def test_us3_s1_sidan_finns(adress: str, html_sidor: dict[str, str]) -> None:
    assert _fil(adress) in html_sidor


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("adress", [OM_OSS, VANLIGA_FRAGOR, UTRUSTNING])
def test_us3_s1_sidans_rubrik_och_text_finns_i_html_utan_javascript(
    adress: str, html_sidor: dict[str, str]
) -> None:
    """Rubriken, ingressen och sektionerna ur `sida`-dokumentet med sidans id (T335)."""
    sida = som_text(html_sidor[_fil(adress)])
    dokument = _sidans_dokument(adress.strip("/"))

    saknas = [text for text in _texter_pa_sidan(dokument) if text not in sida]

    assert saknas == []


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("adress", [OM_OSS, VANLIGA_FRAGOR, UTRUSTNING])
def test_us3_s1_sidans_titel_kommer_fran_sidans_dokument(
    adress: str, html_sidor: dict[str, str]
) -> None:
    titel = _en_rad(_sidans_dokument(adress.strip("/"))["titel"])

    assert _titeln(html_sidor[_fil(adress)]) == titel


@pytest.mark.scenario("001", "us3_s1")
def test_us3_s1_fragorna_och_svaren_finns_i_html_utan_javascript(
    html_sidor: dict[str, str],
) -> None:
    sida = som_text(html_sidor[_fil(VANLIGA_FRAGOR)])
    texter = [_en_rad(f["fraga"]) for f in _fragor()]
    texter += [del_ for f in _fragor() for del_ in _delar_som_text(f["svar"]["sv"])]

    saknas = [text for text in texter if text not in sida]

    assert saknas == []


@pytest.mark.scenario("001", "us3_s7")
@pytest.mark.parametrize("amne", AMNEN_I_FR047)
def test_us3_s7_varje_amne_i_fr047_besvaras_pa_vanliga_fragor(
    amne: str, html_sidor: dict[str, str]
) -> None:
    sida = som_text(html_sidor[_fil(VANLIGA_FRAGOR)])
    fragor = [_en_rad(f["fraga"]) for f in _fragor() if f["amne"] == amne]

    assert fragor, f"ingen fråga har ämnet {amne}"
    assert [fraga for fraga in fragor if fraga not in sida] == []


@pytest.mark.scenario("001", "us3_s7")
def test_us3_s7_inga_platshallare_star_kvar_pa_vanliga_fragor(
    html_sidor: dict[str, str],
) -> None:
    sida = html_sidor[_fil(VANLIGA_FRAGOR)]

    assert PLATSHALLARE.findall(sida) == []


@pytest.mark.scenario("001", "us3_s2")
def test_us3_s2_faqpage_har_en_question_per_fraga(html_sidor: dict[str, str]) -> None:
    fragor = _fragorna_i_faqpage(html_sidor)

    assert [fraga["@type"] for fraga in fragor] == ["Question"] * len(_fragor())
    assert sorted(som_text(fraga["name"]) for fraga in fragor) == sorted(
        _en_rad(f["fraga"]) for f in _fragor()
    )


@pytest.mark.scenario("001", "us3_s2")
def test_us3_s2_varje_question_har_ett_svar_med_ifyllda_priser(
    html_sidor: dict[str, str],
) -> None:
    svar = [fraga["acceptedAnswer"] for fraga in _fragorna_i_faqpage(html_sidor)]

    assert {s["@type"] for s in svar} == {"Answer"}
    assert [s for s in svar if not s["text"].strip() or PLATSHALLARE.search(s["text"])] == []


@pytest.mark.scenario("001", "us3_s2")
def test_us3_s2_om_oss_ar_en_aboutpage(html_sidor: dict[str, str]) -> None:
    sida = html_sidor[_fil(OM_OSS)]

    assert len(_av_typ(sida, "AboutPage")) == 1


# --- Platshållarna i all redaktionell text (T339, T340, contracts/innehallsmodell.md) ----------


@pytest.mark.scenario("001", "us3_s1")
def test_us3_s1_ingen_platshallare_star_kvar_pa_nagon_sida(html_sidor: dict[str, str]) -> None:
    """Varken i texten, i `<title>`, i meta-beskrivningen eller i JSON-LD."""
    kvar = {sida: LIKNAR_PLATSHALLARE.findall(text) for sida, text in html_sidor.items()}

    assert {sida: traffar for sida, traffar in kvar.items() if traffar} == {}


# Platshållarna är redigerarens val, så testerna kräver värdet på sidorna vars innehåll har dem.
# Ögonblicksbilden har dem på alla sidorna nedan, vilket test_platshallarna.py kräver.


def _synliga_falt(dokument: dict) -> list[Any]:
    """Fälten som visas i sidans `<main>`, alltså inte titeln och meta-beskrivningen."""
    return [dokument.get(falt) for falt in ("rubrik", "ingress", "sektioner")]


def _krav_platshallaren(platshallare: str, dokument: Any) -> int:
    """Antalet i dokumentet. Testet hoppas över när redigeraren inte har använt den."""
    antal = antal_i_texten(platshallare, dokument)
    if antal == 0:
        pytest.skip(f"innehållet använder inte {platshallare}")
    return antal


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("eventtyp", ADRESSER)
def test_us3_s1_eventtypsidan_visar_svarstiden_fran_sprakfilen(
    eventtyp: str, html_sidor: dict[str, str]
) -> None:
    dokument = _dokument()[eventtyp]
    _krav_platshallaren(SVARSTIDENS_PLATSHALLARE, _synliga_falt(dokument))

    assert SVARSTIDEN in _huvudtext(html_sidor, ADRESSER[eventtyp])


@pytest.mark.scenario("001", "us3_s1")
def test_us3_s1_om_oss_visar_f_skatt_fran_foretagsuppgifterna(html_sidor: dict[str, str]) -> None:
    dokument = _sidans_dokument("om-oss")
    antal = _krav_platshallaren(F_SKATTENS_PLATSHALLARE, _synliga_falt(dokument))
    huvudinnehall = _huvudtext(html_sidor, OM_OSS)

    assert F_SKATT in huvudinnehall
    # Sidfoten säger "drivs av" på varje sida (FR-041), så bara Om oss egen text räknas.
    assert huvudinnehall.count(DRIVS_AV) == antal, "meningen om bolaget ska inte upprepas"


@pytest.mark.scenario("001", "us3_s7")
@pytest.mark.parametrize(
    ("platshallare", "varde"),
    [(SVARSTIDENS_PLATSHALLARE, SVARSTIDEN), (F_SKATTENS_PLATSHALLARE, F_SKATT)],
    ids=["svarstiden", "f_skatt"],
)
def test_us3_s7_vanliga_fragor_visar_svarstiden_och_f_skatt_ifyllda(
    platshallare: str, varde: str, html_sidor: dict[str, str]
) -> None:
    _krav_platshallaren(platshallare, _fragor())

    assert varde in _huvudtext(html_sidor, VANLIGA_FRAGOR)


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

BOLAGET = FORETAGET["bolagsnamn"]
ORGANISATIONSNUMMER = FORETAGET["organisationsnummer"]
EPOST = FORETAGET["epost"]
TELEFON = [FORETAGET["telefon"]] if "telefon" in FORETAGET else []
FORETAGSUPPGIFTER = [
    "Företagsuppgifter",
    BOLAGET,
    f"{FORETAGET['varumarke']} är ett varumärke hos {BOLAGET}",
    ORGANISATIONSNUMMER,
    FORETAGET["momsregistreringsnummer"],
    "godkänt för F-skatt",
    FORETAGET["postadress"]["gata"],
    FORETAGET["postadress"]["postnummer"],
    EPOST,
    *TELEFON,
    FORETAGET["faktura_epost"],
]
"""Kontakts avsnitt "Företagsuppgifter" med uppgifterna i FR-042 ur företagsuppgifterna.
Varumärket med meningen `mejl.sidfot_varumarke` i content/sv/ui.toml, eftersom uppgifterna
visas likadant överallt (FR-044). Telefonen visas bara när filen har ett nummer
(contracts/sajt.md: "telefon (om det finns)"). Ingen fakturaadress, eftersom varken testdatan
eller config/foretag.toml har någon som skiljer sig från postadressen."""
PERSONUPPGIFTSBITRADEN = [
    uppgift
    for bitrade in FORETAGET["personuppgiftsbitraden"]
    for uppgift in (bitrade["namn"], bitrade["syfte"], bitrade["land"])
]
UPPGIFTER_PA_INTEGRITET = [
    "personuppgiftsansvarig",
    BOLAGET,
    EPOST,
    *PERSONUPPGIFTSBITRADEN,
    "12 månader",
    "raderas automatiskt inom några dagar",
    "Integritetsskyddsmyndigheten",
]
"""FR-043 och contracts/sajt.md (*Kontakt och Integritet*): den personuppgiftsansvarige med
kontaktuppgifter, den rättsliga grunden, personuppgiftsbiträdena i företagsuppgifterna,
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
META_BESKRIVNING = re.compile(r'<meta\s+name="description"\s+content="([^"]*)"')
SIDOR_MED_PRISER = {PRIS_OCH_BOKA, VANLIGA_FRAGOR, UTRUSTNING, *OMRADEN.values()}
"""Sidor med priser från prisreglerna, som dateras med det senaste av dokumentets datum och
prisreglernas senaste ändring (research R26, R54 punkt 5). Utrustning visar priserna från
prisreglerna (US3-13)."""
SIDOR_UTAN_PRISREGLERNAS_DATUM = {START}
"""Startsidan har inget prisavsnitt och dateras efter sitt dokument och faktan, inte efter
prisreglerna (T460, research R64)."""


def _fil(adress: str) -> str:
    """Filen i dist/ för adressen: `/` ger `index.html`, `/kontakt/` ger `kontakt/index.html`."""
    return (adress.strip("/") + "/index.html").lstrip("/")


def _las_json(typ: str) -> Any:
    """Dokumenten av typen i innehållet som sajten byggdes med (`sajtkatalog.py`)."""
    return las_innehallet(os.environ, typ)


def _omraden() -> dict[str, dict]:
    return {d["id"]: d for d in _las_json("omrade")}


def _bokningsvillkor() -> dict:
    return _las_json("bokningsvillkor")


def _huvudtext(html_sidor: dict[str, str], adress: str) -> str:
    """Den läsbara texten i sidans `<main>`."""
    return som_text(_huvudinnehall(html_sidor[_fil(adress)]))


def _rik_text(text: dict) -> list[str]:
    """Delarna av en text med begränsad rik text mellan platshållarna, som läsbar text."""
    return _delar_som_text(text["sv"])


def _omradets_texter(omrade: str) -> list[str]:
    """Rubriken, ingressen, sektionerna och `lokalt` i områdets dokument."""
    dokument = _omraden()[omrade]
    return _texter_pa_sidan(dokument) + _rik_text(dokument.get("lokalt", {"sv": ""}))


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
    dokument = _sidans_dokument(adress.strip("/"))

    sidans_text = som_text(html_sidor[_fil(adress)])

    saknas = [text for text in _texter_pa_sidan(dokument) if text not in sidans_text]

    assert _titeln(html_sidor[_fil(adress)]) == _en_rad(dokument["titel"])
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

    assert DRIVS_AV in som_text(sidfot)
    assert f"Org.nr {ORGANISATIONSNUMMER}" in som_text(sidfot)
    assert f'href="{KONTAKT}"' in sidfot


@pytest.mark.scenario("001", "us3_s5")
@pytest.mark.parametrize("uppgift", FORETAGSUPPGIFTER)
def test_us3_s5_kontakt_visar_foretagsuppgiften(uppgift: str, html_sidor: dict[str, str]) -> None:
    assert uppgift in _huvudtext(html_sidor, KONTAKT)


@pytest.mark.parametrize("uppgift", UPPGIFTER_PA_INTEGRITET)
def test_fr_043_integritet_visar_uppgiften(uppgift: str, html_sidor: dict[str, str]) -> None:
    assert uppgift.lower() in _huvudtext(html_sidor, INTEGRITET).lower()


def test_fr_043_integritet_anger_den_rattsliga_grunden(html_sidor: dict[str, str]) -> None:
    """Redigeraren väljer avsnittets rubrik (T411), så grunden får anges med orden eller med
    artikel 6 i dataskyddsförordningen."""
    sida = _huvudtext(html_sidor, INTEGRITET)

    assert re.search(r"(?i)rättslig grund|artikel 6\b", sida)


def test_fr_043_integritet_lankar_till_imy(html_sidor: dict[str, str]) -> None:
    assert IMY in _huvudinnehall(html_sidor[_fil(INTEGRITET)])


def _stycken_och_listpunkter(sida: str) -> list[str]:
    """Texten i varje `<p>` och `<li>` i sidans `<main>`. Lagringstiderna är en lista."""
    delar = re.findall(r"<(p|li)\b[^>]*>(.*?)</\1>", _huvudinnehall(sida), re.DOTALL)
    return [som_text(text) for _, text in delar]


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


def _fragan_i(detaljen: str) -> str:
    """Frågan i ett `<details>`, alltså texten i dess `<summary>`."""
    traff = re.search(r"<summary\b[^>]*>(.*?)</summary>", detaljen, re.DOTALL)
    assert traff, "frågan har ingen <summary>"
    return som_text(traff.group(1))


def _svarets_html(html_sidor: dict[str, str], fraga: str) -> str:
    """HTML:en för frågan på Vanliga frågor, från frågan till nästa fråga."""
    sida = _huvudinnehall(html_sidor[_fil(VANLIGA_FRAGOR)])
    delar = [del_ for del_ in sida.split("<details")[1:] if _fragan_i(del_) == fraga]
    assert len(delar) == 1, f"frågan finns inte en gång på sidan: {fraga}"
    return delar[0]


@pytest.mark.parametrize("amne", ["betalning", "avbokning"])
def test_fr_048_svaret_om_betalning_och_avbokning_lankar_till_bokningsvillkor(
    amne: str, html_sidor: dict[str, str]
) -> None:
    """Ägarens beslut i #175, FR-048 (tillägg 2026-12-23)."""
    fragor = [_en_rad(f["fraga"]) for f in _fragor() if f["amne"] == amne]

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
    return [som_text(stycke) for stycke in stycken]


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

    egna = _texter_pa_sidan(_omraden()[omrade])
    andras = [text for text in _andras_ingresser(_omraden(), omrade) if text in sida]

    assert [text for text in egna if text not in sida] == []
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


def _faktan() -> list[dict]:
    """Fakta när den har något att visa, annars ingenting. Dokumentet är valfritt (R55)."""
    if not (innehallets_katalog(os.environ) / "fakta.json").is_file():
        return []
    fakta = _las_json("fakta")
    return [fakta] if fakta and (fakta.get("siffror") or fakta.get("kunder")) else []


def _tillvalstexterna() -> list[dict]:
    return list(_las_json("tillval_text"))


def _tillvalen_utan_grundpaketet() -> list[dict]:
    return [text for text in _tillvalstexterna() if text["tillval_id"] != "grundpaket"]


DELARNA_SOM_DATERAR: dict[str, Callable[[], list[dict]]] = {
    START: _faktan,
    OM_OSS: _faktan,
    UTRUSTNING: _tillvalstexterna,
    PRIS_OCH_BOKA: _tillvalen_utan_grundpaketet,
}
"""Sidorna som också dateras efter fakta eller tillvalstexterna de visar (T355,
contracts/innehallsmodell.md, `fakta` och `tillval_text`)."""


def _innehallets_datum(adress: str) -> date:
    """Det senaste datumet av sidans dokument och delarna som sidan visar."""
    delarna = DELARNA_SOM_DATERAR.get(adress, list)()
    dokumenten = [_dokumentet_for_adressen(adress), *delarna]
    return max(date.fromisoformat(dokument["uppdaterad"]) for dokument in dokumenten)


def _godtagna_datum(adress: str) -> set[date]:
    """En sida med priser dateras med det senaste av innehållets datum och prisreglernas
    (research R26), och startsidan bara med innehållets (research R64). För de andra sidorna
    godtas båda läsningarna av research R54 punkt 5."""
    uppdaterad = _innehallets_datum(adress)
    if adress in SIDOR_UTAN_PRISREGLERNAS_DATUM:
        return {uppdaterad}
    senaste = max(uppdaterad, _prisreglernas_datum())
    return {senaste} if adress in SIDOR_MED_PRISER else {uppdaterad, senaste}


@pytest.mark.parametrize("adress", ALLA_ADRESSER)
def test_fr_052_sidan_visar_nar_den_senast_uppdaterades(
    adress: str, html_sidor: dict[str, str]
) -> None:
    """Texten `sidfot.senast_uppdaterad` i ui.toml, "Senast uppdaterad {datum}"."""
    sida = som_text(html_sidor[_fil(adress)])
    texter = [f"Senast uppdaterad {datum(dag)}" for dag in _godtagna_datum(adress)]

    assert [text for text in texter if text in sida] != [], texter


def test_fr_052_404_sidan_dateras_inte(html_sidor: dict[str, str]) -> None:
    """404-sidan dateras inte och finns inte i sitemap (research R54 punkt 7)."""
    assert "Senast uppdaterad" not in html_sidor["404.html"]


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


def _beskrivning(tillval_id: str, texter: list[dict]) -> str:
    """Beskrivningen i tillval_text.json, med platshållarna ifyllda."""
    text = next((t for t in texter if t["tillval_id"] == tillval_id), None)
    assert text is not None, f"tillval_text.json saknar en text för {tillval_id}"
    return _en_rad(text["beskrivning"])


def _korten(sida: str) -> list[str]:
    """HTML:en för varje kort på sidan Utrustning, i sidans ordning."""
    return _huvudinnehall(sida).split("dp-equip__item")[1:]


def _kortets_beskrivning(kort: str) -> str:
    """Kortets första `dp-equip__desc`. En andra säger vad tillvalet kräver."""
    traff = re.search(r'<p class="dp-equip__desc">(.*?)</p>', kort, re.DOTALL)
    return som_text(traff.group(1)) if traff else ""


def _kortets_plats(sida: str, tillval_id: str, texter: list[dict]) -> int:
    """Platsen för kortet med beskrivningen i `texter`, -1 om inget kort har den."""
    beskrivningarna = [_kortets_beskrivning(kort) for kort in _korten(sida)]
    beskrivning = _beskrivning(tillval_id, texter)
    return beskrivningarna.index(beskrivning) if beskrivning in beskrivningarna else -1


def _kortet_for(sida: str, tillval_id: str, texter: list[dict]) -> str:
    plats = _kortets_plats(sida, tillval_id, texter)
    assert plats >= 0, f"inget kort på Utrustning har beskrivningen för {tillval_id}"
    return _korten(sida)[plats]


def _kortet(html_sidor: dict[str, str], tillval_id: str) -> str:
    return _kortet_for(html_sidor[_fil(UTRUSTNING)], tillval_id, _tillvalstexterna())


def _kortets_text(html_sidor: dict[str, str], tillval_id: str) -> str:
    return som_text(_kortet(html_sidor, tillval_id))


def _kortets_pris(html_sidor: dict[str, str], tillval_id: str) -> str:
    """Kortets prisrad. Beskrivningen får också nämna ett pris, med en platshållare."""
    prisraden = _kortet(html_sidor, tillval_id).partition('class="dp-equip__price">')[2]
    return som_text(prisraden.partition("</article>")[0])


@pytest.mark.scenario("001", "us3_s13")
def test_us3_s13_grundpaketet_och_tillvalen_star_i_kalkylatorns_ordning(
    html_sidor: dict[str, str],
) -> None:
    sida = html_sidor[_fil(UTRUSTNING)]

    platser = [
        _kortets_plats(sida, tillval_id, _tillvalstexterna())
        for tillval_id in UTRUSTNINGENS_ORDNING
    ]

    assert platser == list(range(len(UTRUSTNINGENS_ORDNING)))


@pytest.mark.scenario("001", "us3_s13")
@pytest.mark.parametrize(("tillval_id", "pris"), PRISER_PA_UTRUSTNING.items())
def test_us3_s13_kortet_visar_priset_inklusive_moms(
    tillval_id: str, pris: str, html_sidor: dict[str, str]
) -> None:
    prisraden = _kortets_pris(html_sidor, tillval_id)

    assert pris in prisraden
    assert INKL_MOMS in prisraden


@pytest.mark.scenario("001", "us3_s13")
@pytest.mark.parametrize("tillval_id", UTAN_PRIS)
def test_us3_s13_tillval_utan_pris_visar_pris_pa_forfragan(
    tillval_id: str, html_sidor: dict[str, str]
) -> None:
    prisraden = _kortets_pris(html_sidor, tillval_id)

    assert PA_FORFRAGAN in prisraden.lower()
    assert re.search(r"\d kr", prisraden) is None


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
    """`{pris:timmar}` i grundpaketets beskrivning blir grundpaketets 3 timmar (FR-002).
    Redigeraren väljer meningen runt timmarna, som i ögonblicksbilden är "3 timmars spelning"."""
    text = next(t for t in _tillvalstexterna() if t["tillval_id"] == "grundpaket")
    _krav_platshallaren("{pris:timmar}", text)

    assert _en_rad(text["beskrivning"]) in _kortets_text(html_sidor, "grundpaket")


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
    """Sidan byggs från ögonblicksbilden, så kortet har dess beskrivning av topparna."""
    texter = las_ogonblicksbilden("tillval_text")

    kort = _kortet_for(_utrustning_med_foto_for_topparna(tmp_path), "toppar", texter)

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
