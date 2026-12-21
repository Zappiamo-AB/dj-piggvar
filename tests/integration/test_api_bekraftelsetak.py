"""Taket för bekräftelsemejl i POST /api/forfragan (T311, FR-059, US2-15, research R51).

Över taket sparas förfrågan med `mejl_besokare = over_taket`. Kvittot säger det med
`bekraftelse_skickas` (contracts/api.openapi.yaml, Kvitto), och tack-sidan utan JavaScript
visar texten i contracts/sajt.md. API-Lambdan loggar `bekraftelsetak_natt` med
referensnumret, och ett mätfilter på loggen ger larmet (contracts/mejl.md, Leverans).

Att 30 förfrågningar redan har sparats i dag ställs in genom att regeln `bekraftelser_dygn`
räknas 30 gånger med avsändaren `alla` i tabellen, som när en förfrågan sparas (data-model §6).
"""

import json
import logging
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from html import unescape
from typing import Any
from urllib.parse import urlencode

import boto3
import pytest
from boto3.dynamodb.types import TypeDeserializer
from moto import mock_aws

from djpiggvar.forfragningar import BEKRAFTELSER_DYGN
from djpiggvar.gemensamt.adaptrar.dynamodb_begransning import DynamoDbBegransning
from djpiggvar.gemensamt.tillampning.begransning import inom_gransen
from djpiggvar.ingangar import lambda_api

TABELL = "djpiggvar"
HEMLIGHET = "test-hemlighet-som-inte-anvands-i-drift"
SOKVAG = "/api/forfragan"
TAK = 30

# Texterna ordagrant ur specen (US2-15) och contracts/sajt.md.
OVER_TAKET = (
    "Förfrågan är skickad, men vi kan inte skicka någon bekräftelse via mejl just nu. "
    "Spara referensnumret. DJ Piggvar svarar som vanligt."
)
LOVAR_BEKRAFTELSE = "Du får en bekräftelse via mejl"
"""Ur `tack.besked` i content/sv/ui.toml. Över taket visas texten ovan i stället."""

GILTIG: dict[str, Any] = {
    "eventtyp": "privatfest",
    "datum": ((date.today() + timedelta(days=60)).replace(day=15)).isoformat(),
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

GILTIGT_FORMULAR: dict[str, Any] = {**GILTIG, "samtycke": "on"}
HONEYPOT: dict[str, Any] = {**GILTIG, "webbplats": "https://spam.example"}


@pytest.fixture(autouse=True)
def tabell(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Tabellen `djpiggvar` i moto, tom för varje test, och hemligheten från CloudFront."""
    monkeypatch.setenv(lambda_api.URSPRUNG, HEMLIGHET)
    with mock_aws():
        monkeypatch.setenv("AWS_DEFAULT_REGION", "eu-north-1")
        boto3.client("dynamodb").create_table(
            TableName=TABELL,
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        monkeypatch.setenv(lambda_api.TABELL, TABELL)
        _tom_cache()
        yield TABELL
        _tom_cache()


@pytest.fixture
def taket_ar_nat(tabell: str) -> None:
    """30 förfrågningar har redan sparats under dygnet (US2-15, Given)."""
    begransning = DynamoDbBegransning(tabell)
    for _ in range(TAK):
        inom_gransen(begransning, BEKRAFTELSER_DYGN, "alla", datetime.now(UTC))


def _tom_cache() -> None:
    for varde in vars(lambda_api).values():
        if callable(getattr(varde, "cache_clear", None)):
            varde.cache_clear()


def _handelse(kropp: str, content_type: str) -> dict[str, Any]:
    accept = "application/json" if content_type == "application/json" else "text/html"
    return {
        "version": "2.0",
        "rawPath": SOKVAG,
        "headers": {
            "content-type": content_type,
            "accept": accept,
            "cloudfront-viewer-address": "198.51.100.10:46532",
            lambda_api.URSPRUNGSHEADER: HEMLIGHET,
        },
        "requestContext": {"http": {"method": "POST", "path": SOKVAG}},
        "body": kropp,
        "isBase64Encoded": False,
    }


def _anropa_json(data: dict[str, Any]) -> dict[str, Any]:
    svar = lambda_api.hantera(_handelse(json.dumps(data), "application/json"), None)
    assert svar["statusCode"] == 201
    return dict(json.loads(svar["body"]))


def _anropa_formular(data: dict[str, Any]) -> str:
    kropp = urlencode(data, doseq=True)
    svar = lambda_api.hantera(_handelse(kropp, "application/x-www-form-urlencoded"), None)
    assert svar["statusCode"] == 201
    return " ".join(unescape(str(svar["body"])).split())


def _forfragningar(tabell: str) -> dict[str, dict[str, Any]]:
    """De sparade förfrågningarna, per referens."""
    las = TypeDeserializer()
    poster = boto3.client("dynamodb").scan(TableName=tabell, ConsistentRead=True)["Items"]
    return {
        post["referens"]["S"]: {namn: las.deserialize(varde) for namn, varde in post.items()}
        for post in poster
        if post["pk"]["S"].startswith("FORFRAGAN#")
    }


def _bekraftelsetakets_poster(loggposter: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [post for post in loggposter.records if post.getMessage() == "bekraftelsetak_natt"]


# --- Kvittot som JSON ------------------------------------------------------------------------


@pytest.mark.scenario("001", "us2_s15")
@pytest.mark.usefixtures("taket_ar_nat")
def test_us2_s15_over_taket_sparas_och_kvittot_sager_att_ingen_bekraftelse_skickas(
    tabell: str,
) -> None:
    kvitto = _anropa_json(GILTIG)

    assert kvitto["bekraftelse_skickas"] is False
    sparad = _forfragningar(tabell)[kvitto["referens"]]
    assert sparad["mejl_besokare"] == "over_taket"
    assert sparad["mejl_dj"] == "vantar"


@pytest.mark.scenario("001", "us2_s15")
def test_us2_s15_under_taket_sager_kvittot_att_bekraftelsen_skickas(tabell: str) -> None:
    kvitto = _anropa_json(GILTIG)

    assert kvitto["bekraftelse_skickas"] is True
    assert _forfragningar(tabell)[kvitto["referens"]]["mejl_besokare"] == "vantar"


@pytest.mark.scenario("001", "us2_s15")
@pytest.mark.usefixtures("taket_ar_nat")
def test_us2_s15_kvittot_vid_honeypot_sager_att_bekraftelsen_skickas(tabell: str) -> None:
    """Kvitto.bekraftelse_skickas är sant vid honeypot, även när taket är nått."""
    kvitto = _anropa_json(HONEYPOT)

    assert kvitto["bekraftelse_skickas"] is True
    assert _forfragningar(tabell) == {}


# --- Tack-sidan utan JavaScript ----------------------------------------------------------------


@pytest.mark.scenario("001", "us2_s15")
@pytest.mark.usefixtures("taket_ar_nat")
def test_us2_s15_tack_sidan_over_taket_visar_referensen_och_texten(tabell: str) -> None:
    sida = _anropa_formular(GILTIGT_FORMULAR)

    [referens] = _forfragningar(tabell)
    assert referens in sida
    assert OVER_TAKET in sida
    assert LOVAR_BEKRAFTELSE not in sida


@pytest.mark.scenario("001", "us2_s15")
def test_us2_s15_tack_sidan_under_taket_visar_inte_texten() -> None:
    sida = _anropa_formular(GILTIGT_FORMULAR)

    assert OVER_TAKET not in sida
    assert LOVAR_BEKRAFTELSE in sida


# --- Loggen som larmet bygger på ------------------------------------------------------------


@pytest.mark.scenario("001", "us2_s15")
@pytest.mark.usefixtures("taket_ar_nat")
def test_us2_s15_over_taket_loggas_som_bekraftelsetak_natt_med_referensen(
    djpiggvar_loggposter: pytest.LogCaptureFixture,
) -> None:
    kvitto = _anropa_json(GILTIG)

    [post] = _bekraftelsetakets_poster(djpiggvar_loggposter)
    assert getattr(post, "falt", {}).get("referens") == kvitto["referens"]


@pytest.mark.scenario("001", "us2_s15")
def test_us2_s15_under_taket_loggas_inget_bekraftelsetak(
    djpiggvar_loggposter: pytest.LogCaptureFixture,
) -> None:
    _anropa_json(GILTIG)

    assert _bekraftelsetakets_poster(djpiggvar_loggposter) == []
