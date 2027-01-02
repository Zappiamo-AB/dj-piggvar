"""Strukturerad data (JSON-LD) för sidorna (research R12 och R26, contracts/sajt.md).

Varje sida har en `@graph` med verksamheten (`EntertainmentBusiness`), sidan själv (`WebPage`
eller en undertyp som `FAQPage`) med `dateModified` och brödsmulor (`BreadcrumbList`, inte på
startsidan), och sidans egna objekt, till exempel `Service` med priser. Tjänsterna pekar på
verksamheten med `@id`, så att den bara beskrivs en gång. Inga omdömen märks upp (R12).
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Any

from djpiggvar.foretaget import Foretagsuppgifter
from djpiggvar.gemensamt.adaptrar.klocka import STOCKHOLM

SCHEMA_ORG = "https://schema.org"
VERKSAMHETENS_ID = "/#verksamheten"
LOGOTYP = "/bilder/dj-piggvar-logotyp.png"
LAND = "SE"
VALUTA = "SEK"

Objekt = dict[str, Any]


@dataclass(frozen=True)
class Serviceomrade:
    """Ett område där verksamheten har pris. `typ` är `City` eller `AdministrativeArea`."""

    typ: str
    namn: str


@dataclass(frozen=True)
class Verksamhet:
    """Det som beskriver verksamheten: företagsuppgifterna, områdena, prisnivån och bilden.
    `bild` är hela adressen till startsidans bakgrundsbild eller logotypen."""

    foretag: Foretagsuppgifter
    bas_url: str
    omraden: tuple[Serviceomrade, ...]
    prisniva: str
    bild: str


@dataclass(frozen=True)
class Brodsmula:
    namn: str
    url: str


@dataclass(frozen=True)
class Webbsida:
    """Sidan själv. `falt` är typens egna egenskaper, som `mainEntity` för `FAQPage`."""

    typ: str
    namn: str
    beskrivning: str
    url: str
    andrad: date
    brodsmulor: tuple[Brodsmula, ...] = ()
    falt: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Pris:
    """Ett pris i kronor inklusive moms, med namnet på det som kostar."""

    namn: str
    belopp: int


@dataclass(frozen=True)
class Tjanst:
    """En tjänst (`Service`). `omrade` och `priser` finns på områdessidorna och Pris och boka."""

    namn: str
    tjanstetyp: str
    priser: tuple[Pris, ...] = ()
    omrade: Serviceomrade | None = None


@dataclass(frozen=True)
class Person:
    """En DJ som `Person` (research R12): på DJ-sidan i `ProfilePage` och på Om oss i
    `AboutPage`. `bild` är hela adressen till DJ:ns foto, eller `None` utan foto."""

    namn: str
    beskrivning: str
    url: str
    genrer: tuple[str, ...] = ()
    sociala_lankar: tuple[str, ...] = ()
    bild: str | None = None


@dataclass(frozen=True)
class FragaOchSvar:
    """En vanlig fråga med svaret färdigt att visa, med priserna ifyllda."""

    fraga: str
    svar: str


def graf(objekt: Sequence[Objekt]) -> Objekt:
    return {"@context": SCHEMA_ORG, "@graph": list(objekt)}


def verksamheten(verksamhet: Verksamhet) -> Objekt:
    """`EntertainmentBusiness` med företagsuppgifterna (FR-044) och serviceområdet."""
    foretag = verksamhet.foretag
    objekt: Objekt = {
        "@type": "EntertainmentBusiness",
        "@id": verksamhet.bas_url + VERKSAMHETENS_ID,
        "name": foretag.varumarke,
        "legalName": foretag.bolagsnamn,
        "url": verksamhet.bas_url + "/",
        "logo": verksamhet.bas_url + LOGOTYP,
        "image": verksamhet.bild,
        "email": foretag.epost,
        "vatID": foretag.momsregistreringsnummer,
        "taxID": str(foretag.organisationsnummer),
        "address": _adress(foretag),
        "areaServed": [_omrade(omrade) for omrade in verksamhet.omraden],
        "priceRange": verksamhet.prisniva,
    }
    if foretag.telefon is not None:
        objekt["telephone"] = foretag.telefon
    return objekt


def webbplatsen(namn: str, url: str) -> Objekt:
    return {"@type": "WebSite", "name": namn, "url": url}


def webbsida(sida: Webbsida) -> Objekt:
    """Sidan med `dateModified`, samma datum som sidan och sitemap visar (FR-052)."""
    objekt: Objekt = {
        "@type": sida.typ,
        "name": sida.namn,
        "description": sida.beskrivning,
        "url": sida.url,
        "dateModified": _tidpunkt(sida.andrad),
        **sida.falt,
    }
    if sida.brodsmulor:
        objekt["breadcrumb"] = _brodsmulor(sida.brodsmulor)
    return objekt


def tjanst(uppgifter: Tjanst, bas_url: str) -> Objekt:
    """`Service` som verksamheten utför, med område och priser när de finns."""
    objekt: Objekt = {
        "@type": "Service",
        "name": uppgifter.namn,
        "serviceType": uppgifter.tjanstetyp,
        "provider": {"@id": bas_url + VERKSAMHETENS_ID},
    }
    if uppgifter.omrade is not None:
        objekt["areaServed"] = _omrade(uppgifter.omrade)
    if uppgifter.priser:
        objekt["offers"] = [_erbjudande(pris) for pris in uppgifter.priser]
    return objekt


def person(uppgifter: Person, bas_url: str) -> Objekt:
    """`Person` med genrerna som `knowsAbout`, de sociala länkarna som `sameAs` och
    verksamheten som `worksFor` (research R12). `image` finns bara när DJ:n har ett foto."""
    objekt: Objekt = {
        "@type": "Person",
        "name": uppgifter.namn,
        "description": uppgifter.beskrivning,
        "url": uppgifter.url,
        "knowsAbout": list(uppgifter.genrer),
        "worksFor": {"@id": bas_url + VERKSAMHETENS_ID},
    }
    if uppgifter.sociala_lankar:
        objekt["sameAs"] = list(uppgifter.sociala_lankar)
    if uppgifter.bild is not None:
        objekt["image"] = uppgifter.bild
    return objekt


def fragor_och_svar(fragor: Sequence[FragaOchSvar]) -> Objekt:
    """Egenskaperna för `FAQPage`: en `Question` per fråga."""
    return {"mainEntity": [_fraga(fraga) for fraga in fragor]}


def som_skript(data: Objekt) -> str:
    """JSON-texten för ett `<script type="application/ld+json">`-block. Tecknet `<` skrivs
    som `\\u003c`, så att en text i innehållet inte kan avsluta blocket."""
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def _tidpunkt(dag: date) -> str:
    """Dagen klockan 00.00 i svensk tid, med tidszon. Google godtar inte ett datum utan
    klockslag, men klockslaget är inte tiden för ändringen (research R12)."""
    return datetime.combine(dag, time(0, 0), STOCKHOLM).isoformat()


def _adress(foretag: Foretagsuppgifter) -> Objekt:
    adress = foretag.postadress
    return {
        "@type": "PostalAddress",
        "streetAddress": adress.gata,
        "postalCode": adress.postnummer,
        "addressLocality": adress.ort,
        "addressCountry": LAND,
    }


def _omrade(omrade: Serviceomrade) -> Objekt:
    return {"@type": omrade.typ, "name": omrade.namn}


def _brodsmulor(brodsmulor: tuple[Brodsmula, ...]) -> Objekt:
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": plats, "name": smula.namn, "item": smula.url}
            for plats, smula in enumerate(brodsmulor, start=1)
        ],
    }


def _erbjudande(pris: Pris) -> Objekt:
    return {
        "@type": "Offer",
        "name": pris.namn,
        "priceSpecification": {
            "@type": "PriceSpecification",
            "price": pris.belopp,
            "priceCurrency": VALUTA,
            "valueAddedTaxIncluded": True,
        },
    }


def _fraga(fraga: FragaOchSvar) -> Objekt:
    return {
        "@type": "Question",
        "name": fraga.fraga,
        "acceptedAnswer": {"@type": "Answer", "text": fraga.svar},
    }
