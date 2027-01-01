"""API:ts säkerhetshuvuden och besökarens IP-adress (T445, US7-2 och US7-3, research R63).

CloudFronts plan Free har inga egna policyer, så API-Lambdan sätter säkerhetshuvudena själv på
alla svar, också felen. Besökarens IP-adress kommer i `x-djpiggvar-besokare`, som en funktion i
CloudFront alltid skriver över. Lambdan anropas med händelser från API Gateway HTTP API (payload
2.0), utan tabell och hemlighet, så att räknarna ligger i minnet.
"""

import json
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import pytest

from djpiggvar.forfragningar import ReferensKrock
from djpiggvar.ingangar import lambda_api
from djpiggvar.ingangar.http import HttpForfragan

PROJEKTROT = Path(__file__).resolve().parents[2]
SAKERHETSHUVUDENA = {
    "strict-transport-security": "max-age=31536000; includeSubDomains",
    "content-security-policy": (
        "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; form-action 'self'; "
        "base-uri 'self'; object-src 'none'"
    ),
    "x-content-type-options": "nosniff",
    "referrer-policy": "strict-origin-when-cross-origin",
    "x-frame-options": "DENY",
}
"""Ordagrant ur contracts/sajt.md, Säkerhetshuvuden."""

PRISFORSLAG = "/api/prisforslag"
FORFRAGAN = "/api/forfragan"
FORMULAR = "application/x-www-form-urlencoded"
BESOKAREN = "198.51.100.10"
MAX_PER_IP_OCH_TIMME = 5
GILTIG: dict[str, Any] = {
    "eventtyp": "privatfest",
    "datum": (date.today() + timedelta(days=60)).isoformat(),
    "starttid": "20:00",
    "timmar": 3,
    "postnummer": "582 22",
    "tillval": [],
    "namn": "Testa Testsson",
    "epost": "testa@exempel.se",
    "telefon": "070-123 45 67",
    "kundtyp": "privat",
    "adress": "Storgatan 1, Linköping",
    "samtycke": True,
}
"""En giltig förfrågan från en privatperson (fiktiv testdata, T019)."""


@pytest.fixture(autouse=True)
def _utan_tabell(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Räknarna och förfrågningarna ligger i minnet och är tomma för varje test."""
    monkeypatch.delenv(lambda_api.TABELL, raising=False)
    monkeypatch.delenv(lambda_api.URSPRUNG, raising=False)
    _tom_minnet()
    yield
    _tom_minnet()


def _tom_minnet() -> None:
    lambda_api._begransning.cache_clear()
    lambda_api.forfragningsarkiv.cache_clear()


def _anropa(
    sokvag: str, kropp: str, content_type: str = "application/json", **headers: str
) -> dict[str, Any]:
    """Svaret från Lambdan. `headers` skrivs med understreck i stället för bindestreck."""
    accept = "text/html" if content_type == FORMULAR else "application/json"
    extra = {namn.replace("_", "-"): varde for namn, varde in headers.items()}
    handelse = {
        "version": "2.0",
        "rawPath": sokvag,
        "headers": {"content-type": content_type, "accept": accept, **extra},
        "requestContext": {"http": {"method": "POST", "path": sokvag, "sourceIp": "192.0.2.1"}},
        "body": kropp,
        "isBase64Encoded": False,
    }
    return lambda_api.hantera(handelse, None)


# --- Säkerhetshuvudena (US7-2) ------------------------------------------------------------------


@dataclass(frozen=True)
class Fall:
    """Ett anrop och statusen som det ger."""

    status: int
    sokvag: str = FORFRAGAN
    andring: dict[str, Any] = field(default_factory=dict)

    def svaret(self, content_type: str) -> dict[str, Any]:
        data = {**GILTIG, **self.andring}
        som_formular = content_type == FORMULAR
        kropp = urlencode(data, doseq=True) if som_formular else json.dumps(data)
        return _anropa(self.sokvag, kropp, content_type)


FALLEN = {
    "prisforslag": Fall(200, PRISFORSLAG),
    "kvitto": Fall(201),
    "pris_andrat": Fall(409, andring={"visad_summa_inkl_moms": 3500}),
    "valideringsfel": Fall(422, andring={"epost": "inte-en-adress"}),
}
formaten = pytest.mark.parametrize(
    "content_type", ["application/json", FORMULAR], ids=["json", "html"]
)


def _har_sakerhetshuvudena(svar: dict[str, Any]) -> None:
    headers = {namn.lower(): varde for namn, varde in svar["headers"].items()}
    assert {namn: headers.get(namn) for namn in SAKERHETSHUVUDENA} == SAKERHETSHUVUDENA


@pytest.mark.scenario("001", "us7_s2")
@formaten
@pytest.mark.parametrize("fall", FALLEN.values(), ids=FALLEN.keys())
def test_us7_s2_svaret_har_sakerhetshuvudena(fall: Fall, content_type: str) -> None:
    svar = fall.svaret(content_type)

    assert svar["statusCode"] == fall.status
    _har_sakerhetshuvudena(svar)


@pytest.mark.scenario("001", "us7_s2")
def test_us7_s2_en_trasig_kropp_ger_400_med_sakerhetshuvudena() -> None:
    svar = _anropa(FORFRAGAN, "{inte json")

    assert svar["statusCode"] == 400
    _har_sakerhetshuvudena(svar)


@pytest.mark.scenario("001", "us7_s2")
def test_us7_s2_ett_anrop_forbi_cloudfront_ger_403_med_sakerhetshuvudena(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(lambda_api.URSPRUNG, "test-hemlighet-som-inte-anvands-i-drift")

    svar = _anropa(FORFRAGAN, json.dumps(GILTIG))

    assert svar["statusCode"] == 403
    _har_sakerhetshuvudena(svar)


@pytest.mark.scenario("001", "us7_s2")
def test_us7_s2_en_okand_adress_ger_404_med_sakerhetshuvudena() -> None:
    svar = _anropa("/api/finns-inte", "{}")

    assert svar["statusCode"] == 404
    _har_sakerhetshuvudena(svar)


@pytest.mark.scenario("001", "us7_s2")
@formaten
def test_us7_s2_over_gransen_ger_429_med_sakerhetshuvudena(content_type: str) -> None:
    _na_gransen(x_djpiggvar_besokare=BESOKAREN)
    data = {**GILTIG, "epost": "sist@exempel.se"}
    kropp = urlencode(data, doseq=True) if content_type == FORMULAR else json.dumps(data)

    svar = _anropa(
        FORFRAGAN,
        kropp,
        content_type,
        x_djpiggvar_besokare=BESOKAREN,
    )

    assert svar["statusCode"] == 429
    _har_sakerhetshuvudena(svar)


@pytest.mark.scenario("001", "us7_s2")
@formaten
def test_us7_s2_lagringen_svarar_inte_ger_503_med_sakerhetshuvudena(
    content_type: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def krockar(*_: object) -> None:
        raise ReferensKrock("Ingen ledig referens efter 5 försök.")

    monkeypatch.setattr(lambda_api, "ta_emot_forfragan", krockar)

    svar = Fall(503).svaret(content_type)

    assert svar["statusCode"] == 503
    _har_sakerhetshuvudena(svar)


@pytest.mark.scenario("001", "us7_s2")
@pytest.mark.parametrize("vardet", SAKERHETSHUVUDENA.values(), ids=SAKERHETSHUVUDENA.keys())
def test_us7_s2_vardena_star_i_konfigurationen(vardet: str) -> None:
    """API-Lambdan och `infra/` läser samma fil (research R63, *Svarshuvudena*)."""
    filen = PROJEKTROT / "config" / "sakerhetshuvuden.toml"

    assert vardet in _vardena(tomllib.loads(filen.read_text(encoding="utf-8")))


def _vardena(tabell: dict[str, Any]) -> list[Any]:
    """Värdena i filen, oavsett vilken tabell de står i."""
    vardena: list[Any] = []
    for varde in tabell.values():
        vardena += _vardena(varde) if isinstance(varde, dict) else [varde]
    return vardena


# --- Besökarens IP-adress (US7-3, FR-018) -------------------------------------------------------


def _skicka(nummer: int, **headers: str) -> int:
    """Statusen för en förfrågan med en egen e-postadress, så att bara IP-adressen räknas."""
    data = {**GILTIG, "epost": f"testa{nummer}@exempel.se"}
    status: int = _anropa(FORFRAGAN, json.dumps(data), **headers)["statusCode"]
    return status


def _na_gransen(**headers: str) -> None:
    statusarna = [_skicka(nummer, **headers) for nummer in range(MAX_PER_IP_OCH_TIMME)]
    assert statusarna == [201] * MAX_PER_IP_OCH_TIMME


@pytest.mark.scenario("001", "us7_s3")
@pytest.mark.parametrize("headern", ["cloudfront_viewer_address", "x_forwarded_for"])
def test_us7_s3_en_pahittad_ip_adress_gar_inte_forbi_gransen(headern: str) -> None:
    """CloudFront skriver den riktiga adressen i `x-djpiggvar-besokare`. De andra kan
    besökaren själv ha skickat."""
    _na_gransen(x_djpiggvar_besokare=BESOKAREN)

    pahittad = {headern: "203.0.113.7:4711"}
    assert _skicka(MAX_PER_IP_OCH_TIMME, x_djpiggvar_besokare=BESOKAREN, **pahittad) == 429


def test_en_annan_besokare_med_samma_gamla_header_har_en_egen_grans() -> None:
    gamla = {"cloudfront_viewer_address": "203.0.113.7:4711"}
    _na_gransen(x_djpiggvar_besokare=BESOKAREN, **gamla)

    assert _skicka(MAX_PER_IP_OCH_TIMME, x_djpiggvar_besokare="198.51.100.11", **gamla) == 201


def test_cloudfront_viewer_address_ger_ingen_egen_grans() -> None:
    """Headern läses inte längre (T451), så en ny adress i den för varje anrop hjälper inte."""
    statusarna = [
        _skicka(nummer, cloudfront_viewer_address=f"203.0.113.{nummer}:4711")
        for nummer in range(MAX_PER_IP_OCH_TIMME + 1)
    ]

    assert statusarna == [201] * MAX_PER_IP_OCH_TIMME + [429]


@pytest.mark.parametrize(
    ("headers", "avsandare"),
    [
        ({"x-djpiggvar-besokare": BESOKAREN}, BESOKAREN),
        ({"x-djpiggvar-besokare": "2001:db8::1"}, "2001:db8::1"),
        (
            {"x-djpiggvar-besokare": BESOKAREN, "cloudfront-viewer-address": "203.0.113.7:4711"},
            BESOKAREN,
        ),
        ({"cloudfront-viewer-address": "203.0.113.7:4711"}, "192.0.2.1"),
        ({}, "192.0.2.1"),
    ],
    ids=["ipv4", "ipv6", "bada", "bara_den_gamla", "ingen"],
)
def test_avsandaren_lases_bara_ur_funktionens_header(
    headers: dict[str, str], avsandare: str
) -> None:
    """Utan den gäller adressen som API Gateway ser, som lokalt och i test."""
    http = {"method": "POST", "sourceIp": "192.0.2.1"}
    handelse = {"headers": headers, "requestContext": {"http": http}}

    assert HttpForfragan.fran_handelse(handelse).avsandare == avsandare
