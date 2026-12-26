"""Omdirigeringarna för DJ-sidor som har försvunnit (US4-7, research R21).

Bygget jämför den nya sitemapen med den som är driftsatt. En DJ-sida som fanns i den driftsatta
men inte i den nya leds med 301 till Om oss. Omdirigeringarna ligger i en CloudFront
KeyValueStore med adressens sökväg som nyckel, till exempel `/dj/stig/`, och läggs bara
till. En omdirigering tas bort bara när sidan finns igen, alltså när en DJ publiceras igen med
samma slug (research R21, ändringen 2026-12-26 punkt 2).
"""

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from urllib.parse import urlsplit

DJ_SIDORNA = "/dj/"
"""Början på sökvägen till en DJ-sida (contracts/sajt.md)."""
SITEMAP_NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


@dataclass(frozen=True)
class Andring:
    """Sökvägarna som ska läggas till i och tas bort ur KeyValueStore."""

    lagg_till: frozenset[str]
    ta_bort: frozenset[str]


def omdirigeringar(*, befintliga: frozenset[str], foregaende: str | None, ny: str) -> Andring:
    """Ändringen av omdirigeringarna. `befintliga` är nycklarna som redan finns i
    KeyValueStore, `foregaende` den driftsatta sitemapen, eller `None` när den saknas, och `ny`
    den nya sitemapen. Utan driftsatt sitemap läggs ingen omdirigering till."""
    nya_sidor = _sokvagar(ny)
    gamla_dj_sidor = _dj_sidor(_sokvagar(foregaende)) if foregaende is not None else set()
    forsvunna = gamla_dj_sidor - nya_sidor
    return Andring(
        lagg_till=frozenset(forsvunna - befintliga),
        ta_bort=frozenset(befintliga & nya_sidor),
    )


def _sokvagar(sitemap: str) -> set[str]:
    """Sökvägen för varje adress i sitemapen, utan värden, så att nyckeln är densamma i
    produktionen och i testmiljön."""
    urlset = ET.fromstring(sitemap)
    adresser = [
        url.findtext("s:loc", "", SITEMAP_NS) for url in urlset.findall("s:url", SITEMAP_NS)
    ]
    return {urlsplit(adress.strip()).path for adress in adresser}


def _dj_sidor(sokvagar: set[str]) -> set[str]:
    return {sokvag for sokvag in sokvagar if sokvag.startswith(DJ_SIDORNA)}
