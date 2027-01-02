"""Valideringen av den strukturerade datan (US3-2, research R12, T083 och T095).

Tre kontroller per sida (research R12): varje JSON-LD-block går att tolka, varje typ och
egenskap finns i schema.org-vokabulären, och egenskaperna i tabellen nedan finns per typ.
Vokabulären är låst i tests/data/, så att testet går utan nät och inte ändras av en ny
version av schema.org (research R54 punkt 6).
"""

import hashlib
import html
import json
import os
import re
from collections.abc import Callable, Iterator
from datetime import date, datetime, time
from functools import cache
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from sajtkatalog import djarnas_adresser, las_foretaget, las_innehallet

from djpiggvar.gemensamt.adaptrar.mallar import datum
from djpiggvar.ingangar.sokvagar import BAS_URL

ROT = Path(__file__).resolve().parents[2]
VOKABULAREN = ROT / "tests" / "data" / "schemaorg-current-https.jsonld"
VOKABULARENS_VERSION = "30.1"
"""schema.org version 30.1, hämtad 2026-12-23 från
https://schema.org/version/latest/schemaorg-current-https.jsonld (research R54 punkt 6)."""
VOKABULARENS_SHA256 = "0a4b8c4c910fc831ec8695196510973390906a5ee34dc6b862dfec4d21a12f74"

JSON_LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.DOTALL)

EVENTTYPSIDOR = {
    "brollop": "/brollop/",
    "foretagsfest": "/foretagsfest/",
    "fodelsedag": "/fodelsedag/",
    "student": "/studentfest/",
    "klubb": "/klubb/",
    "privatfest": "/privatfest/",
}
OMRADEN = {
    "linkoping-och-ostergotland": "/dj-linkoping-och-ostergotland/",
    "goteborgsregionen": "/dj-goteborg/",
}
"""Områdessidorna sedan 2026-12-23 (FR-046, research R54 punkt 10)."""
START = "/"
PRIS_OCH_BOKA = "/pris-och-boka/"
KONTAKT = "/kontakt/"
UTRUSTNING = "/utrustning/"
"""Sidan Utrustning (spec revision 16, research R55)."""
DJ_SIDORNA = djarnas_adresser(os.environ)
"""DJ-sidan för varje DJ i innehållet som sajten byggdes med (US4-4, T411, FR-021: varje sida,
även sidor som skapas i redigeringsverktyget, har relevant strukturerad data)."""
UTOM_START = [
    PRIS_OCH_BOKA,
    *EVENTTYPSIDOR.values(),
    *OMRADEN.values(),
    UTRUSTNING,
    "/bokningsvillkor/",
    "/om-oss/",
    "/vanliga-fragor/",
    KONTAKT,
    "/integritet/",
    *DJ_SIDORNA,
]
ALLA_ADRESSER = [START, *UTOM_START]
"""Sidorna i contracts/sajt.md (research R54 punkt 1), med DJ-sidorna i innehållet."""

KRAVDA_EGENSKAPER = {
    "EntertainmentBusiness": (
        "name",
        "url",
        "logo",
        "image",
        "email",
        "address",
        "areaServed",
        "priceRange",
        "legalName",
        "vatID",
        "taxID",
    ),
    "PostalAddress": ("streetAddress", "postalCode", "addressLocality", "addressCountry"),
    "WebSite": ("name", "url"),
    "BreadcrumbList": ("itemListElement",),
    "ListItem": ("position", "name"),
    "FAQPage": ("mainEntity",),
    "Question": ("name", "acceptedAnswer"),
    "Answer": ("text",),
    "PriceSpecification": ("price", "priceCurrency", "valueAddedTaxIncluded"),
}
"""Egenskaper som Google kräver eller rekommenderar per typ, och de som research R12 och T095
anger för verksamheten (research R12 punkt 3)."""

FORETAGET = las_foretaget(os.environ)
ADRESSEN = FORETAGET["postadress"]
FORETAGSUPPGIFTER = [
    pytest.param(("legalName",), FORETAGET["bolagsnamn"], id="legalName"),
    pytest.param(("vatID",), FORETAGET["momsregistreringsnummer"], id="vatID"),
    pytest.param(("taxID",), FORETAGET["organisationsnummer"], id="taxID"),
    pytest.param(("email",), FORETAGET["epost"], id="email"),
    pytest.param(("address", "streetAddress"), ADRESSEN["gata"], id="streetAddress"),
    pytest.param(("address", "postalCode"), ADRESSEN["postnummer"], id="postalCode"),
    pytest.param(("address", "addressLocality"), ADRESSEN["ort"], id="addressLocality"),
]
"""Verksamhetens uppgifter ur filen som sajten byggdes med, `tests/data/foretag.toml` eller
`config/foretag.toml` (`sajtkatalog.py`, research R12, FR-044)."""

PRISER_PA_PRIS_OCH_BOKA = [4000, 1000, 1250, 625]
"""Grundpaketet 4 000 kr, en extra timme 1 000 kr, toppar 1 250 kr och baslåda 625 kr,
inklusive moms (US1-1, US1-2)."""
PRISER_PA_UTRUSTNING = [4000, 1250, 625]
"""Grundpaketet 4 000 kr, toppar 1 250 kr och baslåda 625 kr, inklusive moms (US1-1, US1-2)."""
LOGOTYPEN = "/bilder/dj-piggvar-logotyp.png"
SVENSK_TID = ZoneInfo("Europe/Stockholm")
OMDOMEN = {"Review", "AggregateRating", "review", "aggregateRating"}


@cache
def _vokabularen() -> dict[str, set[str]]:
    """Typerna och egenskaperna i schema.org-vokabulären, utan prefixet `schema:`."""
    noder = json.loads(VOKABULAREN.read_text(encoding="utf-8"))["@graph"]
    return {
        "typer": {_namn(nod) for nod in noder if "rdfs:Class" in _typer(nod)},
        "egenskaper": {_namn(nod) for nod in noder if "rdf:Property" in _typer(nod)},
    }


def _namn(nod: dict[str, Any]) -> str:
    return str(nod["@id"]).removeprefix("schema:")


def _typer(objekt: dict[str, Any]) -> list[str]:
    typ = objekt.get("@type", [])
    return typ if isinstance(typ, list) else [typ]


def _fil(adress: str) -> str:
    return (adress.strip("/") + "/index.html").lstrip("/")


def _block(html_sidor: dict[str, str], adress: str) -> list[str]:
    return JSON_LD.findall(html_sidor[_fil(adress)])


def _toppobjekt(html_sidor: dict[str, str], adress: str) -> list[dict[str, Any]]:
    """Objekten i sidans JSON-LD-block, också de i en `@graph`."""
    objekt: list[dict[str, Any]] = []
    for block in _block(html_sidor, adress):
        data = json.loads(block)
        objekt.extend(data if isinstance(data, list) else data.get("@graph", [data]))
    return objekt


def _under(varde: Any) -> Iterator[dict[str, Any]]:
    """Alla objekt i ett värde och i objekten inuti det, på alla nivåer."""
    if isinstance(varde, dict):
        yield varde
        yield from _under(list(varde.values()))
    elif isinstance(varde, list):
        for del_ in varde:
            yield from _under(del_)


def _alla_objekt(html_sidor: dict[str, str], adress: str) -> list[dict[str, Any]]:
    return list(_under(_toppobjekt(html_sidor, adress)))


def _av_typ(html_sidor: dict[str, str], adress: str, typ: str) -> list[dict[str, Any]]:
    return [objekt for objekt in _alla_objekt(html_sidor, adress) if typ in _typer(objekt)]


def _som_lista(varde: Any) -> list[Any]:
    return varde if isinstance(varde, list) else [varde]


def _saknade_egenskaper(objekt: dict[str, Any]) -> list[str]:
    kravda = [e for typ in _typer(objekt) for e in KRAVDA_EGENSKAPER.get(typ, ())]
    return [f"{_typer(objekt)}.{egenskap}" for egenskap in kravda if egenskap not in objekt]


def _belopp(varde: Any) -> int:
    return int(float(str(varde)))


def _priser(html_sidor: dict[str, str], adress: str) -> set[int]:
    specifikationer = _av_typ(html_sidor, adress, "PriceSpecification")
    return {_belopp(spec["price"]) for spec in specifikationer if "price" in spec}


def test_vokabularen_ar_last_till_en_version() -> None:
    """Filen byts bara med en ny version och en ny kontrollsumma här (research R54 punkt 6)."""
    summa = hashlib.sha256(VOKABULAREN.read_bytes()).hexdigest()

    assert summa == VOKABULARENS_SHA256, f"inte schema.org {VOKABULARENS_VERSION}"


@pytest.mark.scenario("001", "us3_s2")
@pytest.mark.parametrize("adress", ALLA_ADRESSER)
def test_us3_s2_sidan_har_jsonld_som_gar_att_tolka(adress: str, html_sidor: dict[str, str]) -> None:
    block = _block(html_sidor, adress)

    assert block, "sidan har inget JSON-LD-block"
    assert [json.loads(text) for text in block]


@pytest.mark.scenario("001", "us3_s2")
@pytest.mark.parametrize("adress", ALLA_ADRESSER)
def test_us3_s2_alla_typer_finns_i_vokabularen(adress: str, html_sidor: dict[str, str]) -> None:
    typer = {typ for objekt in _alla_objekt(html_sidor, adress) for typ in _typer(objekt)}

    assert sorted(typer - _vokabularen()["typer"]) == []


@pytest.mark.scenario("001", "us3_s2")
@pytest.mark.parametrize("adress", ALLA_ADRESSER)
def test_us3_s2_alla_egenskaper_finns_i_vokabularen(
    adress: str, html_sidor: dict[str, str]
) -> None:
    egenskaper = {nyckel for objekt in _alla_objekt(html_sidor, adress) for nyckel in objekt}
    utan_at = {egenskap for egenskap in egenskaper if not egenskap.startswith("@")}

    assert sorted(utan_at - _vokabularen()["egenskaper"]) == []


@pytest.mark.scenario("001", "us3_s2")
@pytest.mark.parametrize("adress", ALLA_ADRESSER)
def test_us3_s2_egenskaperna_som_kravs_per_typ_finns(
    adress: str, html_sidor: dict[str, str]
) -> None:
    objekt = _alla_objekt(html_sidor, adress)

    assert [saknas for o in objekt for saknas in _saknade_egenskaper(o)] == []


@pytest.mark.scenario("001", "us3_s2")
@pytest.mark.parametrize("adress", ALLA_ADRESSER)
def test_us3_s2_sidan_beskriver_verksamheten(adress: str, html_sidor: dict[str, str]) -> None:
    assert _av_typ(html_sidor, adress, "EntertainmentBusiness") != []


@pytest.mark.scenario("001", "us3_s2")
@pytest.mark.parametrize(("sokvag", "varde"), FORETAGSUPPGIFTER)
def test_us3_s2_verksamheten_har_foretagsuppgiften(
    sokvag: tuple[str, ...], varde: str, html_sidor: dict[str, str]
) -> None:
    verksamheten = _av_typ(html_sidor, START, "EntertainmentBusiness")
    assert len(verksamheten) == 1

    nod: Any = verksamheten[0]
    for steg in sokvag:
        nod = nod[steg]

    assert nod == varde


@pytest.mark.scenario("001", "us3_s2")
def test_us3_s2_startsidan_har_website_och_inga_brodsmulor(html_sidor: dict[str, str]) -> None:
    assert _av_typ(html_sidor, START, "WebSite") != []
    assert _av_typ(html_sidor, START, "BreadcrumbList") == []


@pytest.mark.scenario("001", "us3_s2")
@pytest.mark.parametrize("adress", UTOM_START)
def test_us3_s2_sidan_har_brodsmulor(adress: str, html_sidor: dict[str, str]) -> None:
    assert len(_av_typ(html_sidor, adress, "BreadcrumbList")) == 1


@pytest.mark.scenario("001", "us3_s2")
@pytest.mark.parametrize("eventtyp", EVENTTYPSIDOR)
def test_us3_s2_eventtypsidan_har_en_tjanst_med_eventtypen(
    eventtyp: str, html_sidor: dict[str, str]
) -> None:
    """`Service` med `serviceType` för eventtypen och `provider` (research R12)."""
    tjanster = _av_typ(html_sidor, EVENTTYPSIDOR[eventtyp], "Service")

    assert [t for t in tjanster if t.get("serviceType") and t.get("provider")] != []


@pytest.mark.scenario("001", "us3_s2")
def test_us3_s2_pris_och_boka_har_en_tjanst_med_priserna(html_sidor: dict[str, str]) -> None:
    tjanster = _av_typ(html_sidor, PRIS_OCH_BOKA, "Service")

    assert [t for t in tjanster if t.get("offers")] != []
    assert set(PRISER_PA_PRIS_OCH_BOKA) <= _priser(html_sidor, PRIS_OCH_BOKA)


@pytest.mark.scenario("001", "us3_s2")
def test_us3_s2_utrustning_har_en_tjanst_med_priserna(html_sidor: dict[str, str]) -> None:
    """`Service` med `offers` (contracts/sajt.md, research R12)."""
    tjanster = _av_typ(html_sidor, UTRUSTNING, "Service")

    assert [t for t in tjanster if t.get("offers")] != []
    assert set(PRISER_PA_UTRUSTNING) <= _priser(html_sidor, UTRUSTNING)


def _i_kronor_inklusive_moms(specifikation: dict[str, Any]) -> bool:
    valuta = specifikation.get("priceCurrency")
    return valuta == "SEK" and specifikation.get("valueAddedTaxIncluded") is True


@pytest.mark.scenario("001", "us3_s2")
@pytest.mark.parametrize("adress", [PRIS_OCH_BOKA, UTRUSTNING, *OMRADEN.values()])
def test_us3_s2_priserna_ar_i_kronor_inklusive_moms(
    adress: str, html_sidor: dict[str, str]
) -> None:
    """`PriceSpecification` med `priceCurrency: SEK` och `valueAddedTaxIncluded: true` (R12)."""
    specifikationer = _av_typ(html_sidor, adress, "PriceSpecification")
    andra = [s for s in specifikationer if not _i_kronor_inklusive_moms(s)]

    assert specifikationer != []
    assert andra == []


def _serviceomraden(tjanst: dict[str, Any]) -> list[str]:
    """Typerna för tjänstens `areaServed`, till exempel `City`."""
    omraden = _som_lista(tjanst.get("areaServed", []))
    return [typ for omrade in omraden if isinstance(omrade, dict) for typ in _typer(omrade)]


@pytest.mark.scenario("001", "us3_s2")
@pytest.mark.parametrize("omrade", OMRADEN)
def test_us3_s2_omradessidan_har_en_tjanst_med_serviceomrade_och_pris(
    omrade: str, html_sidor: dict[str, str], prisexempel: Callable
) -> None:
    """`Service` med `areaServed` (`City` eller `AdministrativeArea`) och `offers` med
    prisexemplet (research R26, T095)."""
    adress = OMRADEN[omrade]
    tjanster = _av_typ(html_sidor, adress, "Service")
    med_omrade = [t for t in tjanster if {"City", "AdministrativeArea"} & set(_serviceomraden(t))]

    assert [t for t in med_omrade if t.get("offers")] != []
    assert prisexempel(omrade).summa_inkl_moms in _priser(html_sidor, adress)


@pytest.mark.scenario("001", "us3_s2")
def test_us3_s2_kontakt_ar_en_contactpage(html_sidor: dict[str, str]) -> None:
    assert len(_av_typ(html_sidor, KONTAKT, "ContactPage")) == 1


@pytest.mark.scenario("001", "us3_s2")
@pytest.mark.parametrize("adress", ALLA_ADRESSER)
def test_us3_s2_inga_omdomen_marks_upp(adress: str, html_sidor: dict[str, str]) -> None:
    """Omdömen om den egna verksamheten märks inte upp (research R12)."""
    objekt = _alla_objekt(html_sidor, adress)
    namn = {typ for o in objekt for typ in _typer(o)} | {nyckel for o in objekt for nyckel in o}

    assert sorted(namn & OMDOMEN) == []


def _startsidans_bild() -> dict[str, Any] | None:
    """Startsidans bakgrundsbild i innehållet som sajten byggdes med, eller `None`."""
    start = next(sida for sida in las_innehallet(os.environ, "sida") if sida["id"] == "start")
    bilden: dict[str, Any] | None = start.get("bild")
    return bilden


def _verksamhetens_forvantade_bild(html_sidor: dict[str, str]) -> str:
    """Sökvägen till JPEG-reserven som startsidan visar, eller till logotypen utan bild."""
    bilden = _startsidans_bild()
    if bilden is None:
        return LOGOTYPEN
    monster = rf'<img [^>]*src="(/bilder/{re.escape(bilden["fil"])}-\d+\.jpg)"'
    traff = re.search(monster, html_sidor[_fil(START)])
    assert traff, "startsidan visar inte bakgrundsbilden"
    return traff.group(1)


@pytest.mark.scenario("001", "us3_s2")
@pytest.mark.parametrize("adress", ALLA_ADRESSER)
def test_us3_s2_verksamhetens_bild_ar_startsidans_bild_eller_logotypen(
    adress: str, html_sidor: dict[str, str]
) -> None:
    """Hel adress till startsidans bakgrundsbild, annars till logotypen (research R12,
    *Ändring 2027-01-02*, T459)."""
    (verksamheten,) = _av_typ(html_sidor, adress, "EntertainmentBusiness")

    assert verksamheten.get("image") == BAS_URL + _verksamhetens_forvantade_bild(html_sidor)


@pytest.mark.scenario("001", "us3_s2")
def test_us3_s2_verksamhetens_bild_finns_i_dist(dist: Path, html_sidor: dict[str, str]) -> None:
    (verksamheten,) = _av_typ(html_sidor, START, "EntertainmentBusiness")
    bilden = verksamheten.get("image", "")

    assert bilden.startswith(f"{BAS_URL}/bilder/")
    assert (dist / bilden.removeprefix(f"{BAS_URL}/")).is_file()


def _andringsdatum(html_sidor: dict[str, str], adress: str) -> set[str]:
    objekt = _alla_objekt(html_sidor, adress)
    return {str(o["dateModified"]) for o in objekt if "dateModified" in o}


def _sidans_text(html_sidor: dict[str, str], adress: str) -> str:
    """Sidans text utan taggar, där "Senast uppdaterad <datum>" står."""
    text = re.sub(r"<[^>]+>", " ", html.unescape(html_sidor[_fil(adress)]))
    return " ".join(text.replace("\u00a0", " ").split())


@pytest.mark.scenario("001", "us3_s2")
@pytest.mark.parametrize("adress", ALLA_ADRESSER)
def test_us3_s2_datemodified_ar_datumet_som_sidan_visar(
    adress: str, html_sidor: dict[str, str]
) -> None:
    """FR-052: samma datum i den strukturerade datan som på sidan."""
    andringsdatum = _andringsdatum(html_sidor, adress)
    assert len(andringsdatum) == 1, andringsdatum

    dag = date.fromisoformat(andringsdatum.pop()[:10])

    assert f"Senast uppdaterad {datum(dag)}" in _sidans_text(html_sidor, adress)


@pytest.mark.scenario("001", "us3_s2")
@pytest.mark.parametrize("adress", ALLA_ADRESSER)
def test_us3_s2_datemodified_ar_midnatt_i_svensk_tid_med_tidszon(
    adress: str, html_sidor: dict[str, str]
) -> None:
    """Google godtar inte ett datum utan klockslag (research R12, *Ändring 2027-01-02*, T459).
    Vinter- och sommartid prövas med fasta värden i test_bygg_strukturerad_data.py."""
    (tidpunkten,) = _andringsdatum(html_sidor, adress)
    dag = date.fromisoformat(tidpunkten[:10])

    assert tidpunkten == datetime.combine(dag, time(0, 0), SVENSK_TID).isoformat()
