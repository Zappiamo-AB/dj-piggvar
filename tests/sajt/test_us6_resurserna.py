"""Sidorna hämtar bara filer från `/css/`, `/js/`, `/fonts/` och `/bilder/` (US6-3, T426, R62).

De fyra katalogerna svarar utan omdirigering på de gamla namnen (tests/infra/test_omskrivningen.py).
HTML-svaren från `/api/*` på ett gammalt namn hämtar sina filer därifrån. En fil i en annan katalog
skulle omdirigeras, och en fil med ett värdnamn i adressen ligger på ett annat namn än sidan. Båda
blockeras av innehållspolicyn `default-src 'self'`.
"""

import re
from collections.abc import Iterator
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urljoin

import pytest

from djpiggvar.ingangar import lambda_api

KATALOGERNA = ("/css/", "/js/", "/fonts/", "/bilder/")
SAJTEN = "https://sajten.exempel"
"""Ett påhittat namn som sidan visas på, som ett av de gamla namnen. En fil med sajtens riktiga
adress ligger alltså på ett annat namn."""
BILD_I_ADRESSEN = "data:image/"
"""Policyn tillåter `data:` för bilder (`INNEHALLSPOLICY` i infra/stackar/site_stack.py)."""
CSS_ADRESS = re.compile(r"""(?:url\(\s*["']?|@import\s+["'])([^"')]+)""")
LANKAR_SOM_INTE_HAMTAS = {"canonical", "alternate"}
SVG_ELEMENT_MED_HREF = {"use", "image"}

EVENTET = {
    "eventtyp": "privatfest",
    "datum": (date.today() + timedelta(days=60)).isoformat(),
    "starttid": "20:00",
    "timmar": "3",
    "postnummer": "582 22",
}
FORFRAGAN = {
    **EVENTET,
    "namn": "Testa Testsson",
    "epost": "testa@exempel.se",
    "telefon": "070-123 45 67",
    "kundtyp": "privat",
    "adress": "Storgatan 1, Linköping",
    "samtycke": "on",
}
FORMULAREN = [
    ("prisforslag", EVENTET, 200),
    ("prisforslag", {**EVENTET, "postnummer": "000 00"}, 422),
    ("forfragan", FORFRAGAN, 201),
    ("forfragan", FORFRAGAN, 409),
]
"""Formulären i ordning och svarets kod. Samma förfrågan en gång till ger frågan om dubbletten."""


class _Resurser(HTMLParser):
    """Samlar adresserna till det som webbläsaren hämtar för att visa sidan."""

    def __init__(self) -> None:
        super().__init__()
        self.adresser: list[str] = []

    def handle_starttag(self, tagg: str, attribut: list[tuple[str, str | None]]) -> None:
        a = {namn: varde or "" for namn, varde in attribut}
        self.adresser += [a[namn] for namn in ("src", "poster") if a.get(namn)]
        self.adresser += [
            del_.split()[0] for del_ in a.get("srcset", "").split(",") if del_.strip()
        ]
        self.adresser += CSS_ADRESS.findall(a.get("style", ""))
        if _hamtar_href(tagg, a):
            self.adresser.append(a["href"])


def _hamtar_href(tagg: str, attribut: dict[str, str]) -> bool:
    """Sant för stilmallar, ikoner och typsnitt i `<link>`, och för SVG som hämtar en fil."""
    if "href" not in attribut:
        return False
    if tagg == "link":
        return attribut.get("rel") not in LANKAR_SOM_INTE_HAMTAS
    return tagg in SVG_ELEMENT_MED_HREF


def _resurser(markup: str) -> list[str]:
    tolk = _Resurser()
    tolk.feed(markup)
    return tolk.adresser


def _hela_adresser(sidan: str, adresser: list[str]) -> list[str]:
    """Adresserna med värdnamn. `sidan` är sökvägen som en relativ adress räknas från. En adress
    som redan har ett värdnamn behåller det, också när det är sajtens egen `BAS_URL`."""
    return [urljoin(SAJTEN + sidan, adress) for adress in adresser]


def _otillatna(adresser: list[str]) -> list[str]:
    """Filerna på ett annat namn än sidans eller i en annan katalog. Bilder i `data:` är
    tillåtna. Det måste finnas någon fil att pröva."""
    filerna = {adress for adress in adresser if not adress.startswith(BILD_I_ADRESSEN)}
    assert filerna, "hittade inga filer"
    tillatna = tuple(SAJTEN + katalog for katalog in KATALOGERNA)
    return sorted(fil for fil in filerna if not fil.startswith(tillatna))


def _skicka(slutpunkt: str, uppgifter: dict[str, str]) -> dict[str, Any]:
    """Skickar formuläret till API:t som en webbläsare utan JavaScript."""
    sokvag = f"/api/{slutpunkt}"
    handelse = {
        "version": "2.0",
        "rawPath": sokvag,
        "headers": {
            "content-type": "application/x-www-form-urlencoded",
            "accept": "text/html",
            "cloudfront-viewer-address": "198.51.100.62:46532",
        },
        "requestContext": {"http": {"method": "POST", "path": sokvag}},
        "body": urlencode(uppgifter),
        "isBase64Encoded": False,
    }
    return lambda_api.hantera(handelse, None)


@pytest.fixture
def api_svaren(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[dict[str, Any]]]:
    """HTML-svaren från API:t, med förfrågningarna i minnet som på den lokala servern."""
    monkeypatch.delenv(lambda_api.TABELL, raising=False)
    monkeypatch.delenv(lambda_api.URSPRUNG, raising=False)
    _tom_minnet()
    yield [_skicka(slutpunkt, uppgifter) for slutpunkt, uppgifter, _ in FORMULAREN]
    _tom_minnet()


def _tom_minnet() -> None:
    lambda_api._begransning.cache_clear()
    lambda_api.forfragningsarkiv.cache_clear()


@pytest.mark.scenario("001", "us6_s3")
def test_us6_s3_de_byggda_sidorna_hamtar_bara_filer_fran_katalogerna(
    html_sidor: dict[str, str],
) -> None:
    adresser = [
        adress
        for namn, markup in html_sidor.items()
        for adress in _hela_adresser(f"/{namn}", _resurser(markup))
    ]

    assert _otillatna(adresser) == []


@pytest.mark.scenario("001", "us6_s3")
def test_us6_s3_stilmallarna_hamtar_bara_filer_fran_katalogerna(dist: Path) -> None:
    adresser = [
        adress
        for fil in sorted(dist.rglob("*.css"))
        for adress in _hela_adresser(
            f"/{fil.relative_to(dist)}", CSS_ADRESS.findall(fil.read_text(encoding="utf-8"))
        )
    ]

    assert _otillatna(adresser) == []


@pytest.mark.scenario("001", "us6_s3")
def test_us6_s3_html_svaren_fran_api_t_hamtar_bara_filer_fran_katalogerna(
    api_svaren: list[dict[str, Any]],
) -> None:
    assert [svar["statusCode"] for svar in api_svaren] == [kod for _, _, kod in FORMULAREN]
    adresser = [
        adress
        for svar in api_svaren
        for adress in _hela_adresser("/api/forfragan", _resurser(svar["body"]))
    ]

    assert _otillatna(adresser) == []
