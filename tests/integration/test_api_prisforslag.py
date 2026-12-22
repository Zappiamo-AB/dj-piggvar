"""Kontraktstester för POST /api/prisforslag (T039, contracts/api.openapi.yaml, skapaPrisforslag).

Lambda-hanteraren anropas med händelser i formatet från API Gateway HTTP API (payload 2.0).
Begränsningen av anrop räknas i en DynamoDB-tabell som moto låtsas vara.
"""

import base64
import json
import re
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import boto3
import pytest
import yaml
from moto import mock_aws

from djpiggvar.ingangar import lambda_api

KONTRAKT = Path(__file__).resolve().parents[2] / "specs/001-webbplats-pris-bokning/contracts"
SCHEMAN = yaml.safe_load((KONTRAKT / "api.openapi.yaml").read_text(encoding="utf-8"))["components"][
    "schemas"
]
JSON_TYPER: dict[str, type | tuple[type, ...]] = {
    "integer": int,
    "string": str,
    "boolean": bool,
    "array": list,
    "object": dict,
}

GILTIG: dict[str, Any] = {
    "eventtyp": "privatfest",
    "datum": (date.today() + timedelta(days=60)).isoformat(),
    "starttid": "20:00",
    "timmar": 3,
    "postnummer": "582 22",
    "tillval": [],
}


HEMLIGHET = "test-hemlighet-som-inte-anvands-i-drift"


@pytest.fixture(autouse=True)
def tabell(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Som i drift: tabellen `djpiggvar` (data-model §6) med en ny räknare för varje test,
    och hemligheten som CloudFront skickar i en header (T177)."""
    monkeypatch.setenv(lambda_api.URSPRUNG, HEMLIGHET)
    with mock_aws():
        monkeypatch.setenv("AWS_DEFAULT_REGION", "eu-north-1")
        boto3.client("dynamodb").create_table(
            TableName="djpiggvar",
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        monkeypatch.setenv(lambda_api.TABELL, "djpiggvar")
        lambda_api._begransning.cache_clear()
        yield "djpiggvar"
        lambda_api._begransning.cache_clear()


def _handelse(
    kropp: str, content_type: str = "application/json", ip: str = "198.51.100.10"
) -> dict[str, Any]:
    accept = "application/json" if content_type == "application/json" else "text/html"
    return {
        "version": "2.0",
        "rawPath": "/api/prisforslag",
        "headers": {
            "content-type": content_type,
            "accept": accept,
            "cloudfront-viewer-address": f"{ip}:46532",
            lambda_api.URSPRUNGSHEADER: HEMLIGHET,
        },
        "requestContext": {"http": {"method": "POST", "path": "/api/prisforslag"}},
        "body": kropp,
        "isBase64Encoded": False,
    }


def _anropa_json(data: dict[str, Any], ip: str = "198.51.100.10") -> tuple[int, dict[str, Any]]:
    svar = lambda_api.hantera(_handelse(json.dumps(data), ip=ip), None)
    assert svar["headers"]["content-type"].startswith("application/json")
    return svar["statusCode"], json.loads(svar["body"])


def _formular(data: dict[str, Any]) -> str:
    return urlencode(data, doseq=True)


def _foljer_schemat(varde: dict[str, Any], schema_namn: str) -> None:
    """Obligatoriska fält, typer och enum enligt kontraktets schema (en nivå djupt)."""
    schema = SCHEMAN[schema_namn]
    assert set(schema["required"]) <= set(varde), f"{schema_namn} saknar fält"
    for namn, egenskap in schema["properties"].items():
        if namn not in varde or "type" not in egenskap:
            continue
        typer = egenskap["type"] if isinstance(egenskap["type"], list) else [egenskap["type"]]
        tillatna = tuple(JSON_TYPER[t] for t in typer if t != "null")
        assert (varde[namn] is None and "null" in typer) or isinstance(varde[namn], tillatna), namn
        if "enum" in egenskap:
            assert varde[namn] in egenskap["enum"], namn


# --- 200 ------------------------------------------------------------------------------------


def test_200_med_json_enligt_schemat() -> None:
    status, kropp = _anropa_json({**GILTIG, "timmar": 5, "tillval": ["toppar", "baslada"]})
    assert status == 200
    _foljer_schemat(kropp, "Prisforslag")
    for rad in kropp["rader"]:
        _foljer_schemat(rad, "Prisrad")
    assert kropp["summa_inkl_moms"] == 7875
    assert [rad["text"] for rad in kropp["rader"]] == [
        "Grundpaket: DJ, DJ-bänk och 3 timmar",
        "2 extra timmar",
        "Toppar (högtalare)",
        "Baslåda",
    ]


def test_event_over_midnatt_godtas_och_priset_paverkas_inte() -> None:
    _, fore = _anropa_json({**GILTIG, "timmar": 5})
    status, over_midnatt = _anropa_json({**GILTIG, "timmar": 5, "starttid": "23:00"})
    assert status == 200
    assert over_midnatt["summa_inkl_moms"] == fore["summa_inkl_moms"]


def test_formulardata_ger_html_med_prisforslaget() -> None:
    data = {**GILTIG, "postnummer": "602 22", "tillval": ["toppar"]}  # Norrköping
    svar = lambda_api.hantera(_handelse(_formular(data), "application/x-www-form-urlencoded"), None)
    assert svar["statusCode"] == 200
    assert svar["headers"]["content-type"].startswith("text/html")
    assert "Resa inom Östergötland" in svar["body"]
    assert "6 500 kr" in svar["body"]
    assert 'value="602 22"' in svar["body"]
    assert 'value="toppar" checked' in svar["body"]


# Raden för extra timmar i singular och plural (T330, US1-2).
EXTRA_TIMMAR = [(4, "1 extra timme"), (5, "2 extra timmar")]


def _har_raden(innehall: str, rad: str) -> bool:
    """Raden följd av något annat än en bokstav, så att "1 extra timme" inte hittas i
    "1 extra timmar"."""
    return re.search(rf"{re.escape(rad)}(?!\w)", innehall) is not None


@pytest.mark.parametrize(("timmar", "rad"), EXTRA_TIMMAR)
def test_html_svaret_har_raden_for_extra_timmar_i_singular_och_plural(
    timmar: int, rad: str
) -> None:
    html = _prisforslag_som_html_for({**GILTIG, "timmar": timmar})
    assert _har_raden(html, rad)


@pytest.mark.parametrize(("timmar", "rad"), EXTRA_TIMMAR)
def test_json_svaret_har_raden_for_extra_timmar_i_singular_och_plural(
    timmar: int, rad: str
) -> None:
    _, kropp = _anropa_json({**GILTIG, "timmar": timmar})
    assert kropp["rader"][1]["text"] == rad


def _prisforslag_som_html(tillval: list[str]) -> str:
    return _prisforslag_som_html_for({**GILTIG, "tillval": tillval})


def _prisforslag_som_html_for(data: dict[str, Any]) -> str:
    svar = lambda_api.hantera(_handelse(_formular(data), "application/x-www-form-urlencoded"), None)
    assert svar["statusCode"] == 200
    return str(svar["body"])


@pytest.mark.scenario("001", "us1_s13")
def test_us1_s13_json_har_raden_for_rokmaskin_utan_belopp() -> None:
    status, kropp = _anropa_json({**GILTIG, "tillval": ["rokmaskin"]})
    assert status == 200
    rad = kropp["rader"][-1]
    assert (rad["id"], rad["text"], rad["belopp_inkl_moms"]) == (
        "rokmaskin",
        "Rökmaskin – pris lämnas i vårt svar",
        None,
    )
    assert kropp["kraver_kompletterande_offert"] is True


@pytest.mark.scenario("001", "us1_s13")
def test_us1_s13_rokmaskin_ger_markningen_exklusive_rokmaskin_utan_javascript() -> None:
    sida = _prisforslag_som_html(["rokmaskin"])
    assert "Rökmaskin – pris lämnas i vårt svar" in sida
    assert "exklusive rökmaskin" in sida
    assert "exklusive silent disco" not in sida


@pytest.mark.scenario("001", "us1_s13")
def test_us1_s13_rokmaskin_och_silent_disco_ger_bada_markningarna_utan_javascript() -> None:
    sida = _prisforslag_som_html(["rokmaskin", "silent_disco"])
    assert "exklusive rökmaskin" in sida
    assert "exklusive silent disco" in sida


# --- Klubb utan tillval (US1-14, US1-15, FR-060) ---------------------------------------------

KLUBB_I_NORRKOPING: dict[str, Any] = {
    **GILTIG,
    "eventtyp": "klubb",
    "timmar": 4,
    "postnummer": "602 22",
}
KLUBB_I_GOTEBORG_MED_TOPPAR: dict[str, Any] = {
    **GILTIG,
    "eventtyp": "klubb",
    "timmar": 3,
    "postnummer": "411 05",
    "tillval": ["toppar"],
}
# Texterna ordagrant ur specen (US1-15) och data-model §1 (prisrader.grundpaket_klubb).
GRUNDPAKET_KLUBB = "Grundpaket: DJ och 3 timmar"
TILLVAL_INGAR_INTE_KLUBB = "Tillval ingår inte för klubb, eftersom klubben har egen utrustning."


def _raderna_i_html(sida: str) -> list[str]:
    """Texten på varje rad i prisförslaget på sidan (designsystemets Calculator)."""
    return re.findall(r'<div class="dp-calc__row"><span>(.*?)</span>', sida)


@pytest.mark.scenario("001", "us1_s14")
def test_us1_s14_json_for_klubb_har_grundpaketet_utan_djbank() -> None:
    status, kropp = _anropa_json(KLUBB_I_NORRKOPING)
    assert status == 200
    _foljer_schemat(kropp, "Prisforslag")
    texter = [rad["text"] for rad in kropp["rader"]]
    assert (texter[0], texter[-1]) == (GRUNDPAKET_KLUBB, "Resa inom Östergötland")
    assert [rad["belopp_inkl_moms"] for rad in kropp["rader"]] == [4000, 1000, 1250]
    assert kropp["summa_inkl_moms"] == 6250
    assert kropp["ignorerade_tillval"] == []


@pytest.mark.scenario("001", "us1_s14")
def test_us1_s14_klubb_utan_javascript_visar_grundpaketet_utan_djbank() -> None:
    sida = _prisforslag_som_html_for(KLUBB_I_NORRKOPING)
    rader = _raderna_i_html(sida)
    assert (rader[0], rader[-1]) == (GRUNDPAKET_KLUBB, "Resa inom Östergötland")
    assert not any("DJ-bänk" in rad for rad in rader)
    assert "6 250 kr" in sida


@pytest.mark.scenario("001", "us1_s15")
def test_us1_s15_json_ignorerar_tillval_for_klubb() -> None:
    status, kropp = _anropa_json(KLUBB_I_GOTEBORG_MED_TOPPAR)
    assert status == 200
    _foljer_schemat(kropp, "Prisforslag")
    rader = [(rad["text"], rad["belopp_inkl_moms"]) for rad in kropp["rader"]]
    assert rader == [(GRUNDPAKET_KLUBB, 4000), ("Resa till Göteborgsregionen", 0)]
    assert kropp["summa_inkl_moms"] == 4000
    assert kropp["ignorerade_tillval"] == ["toppar"]
    assert kropp["exklusive_tillval"] == []
    assert kropp["kraver_kompletterande_offert"] is False


@pytest.mark.scenario("001", "us1_s15")
def test_us1_s15_formular_utan_javascript_visar_att_tillval_inte_ingar_for_klubb() -> None:
    sida = _prisforslag_som_html_for(KLUBB_I_GOTEBORG_MED_TOPPAR)
    assert _raderna_i_html(sida) == [GRUNDPAKET_KLUBB, "Resa till Göteborgsregionen"]
    assert TILLVAL_INGAR_INTE_KLUBB in sida
    assert "4 000 kr" in sida


def test_meddelandet_om_tillval_visas_inte_for_klubb_utan_tillval() -> None:
    sida = _prisforslag_som_html_for(KLUBB_I_NORRKOPING)
    assert GRUNDPAKET_KLUBB in sida
    assert TILLVAL_INGAR_INTE_KLUBB not in sida


def test_formulardata_i_base64_avkodas() -> None:
    kropp = base64.b64encode(_formular(GILTIG).encode()).decode()
    handelse = _handelse(kropp, "application/x-www-form-urlencoded")
    handelse["isBase64Encoded"] = True
    svar = lambda_api.hantera(handelse, None)
    assert svar["statusCode"] == 200
    assert "4 000 kr" in svar["body"]


# --- 422 ------------------------------------------------------------------------------------


def test_422_med_fel_per_falt_enligt_schemat() -> None:
    status, kropp = _anropa_json({**GILTIG, "postnummer": "000 00", "timmar": 20})
    assert status == 422
    _foljer_schemat(kropp, "Valideringsfel")
    assert kropp["fel"] == {
        "timmar": "Välj mellan 3 och 12 timmar.",
        "postnummer": "Postnumret finns inte. Kontrollera att det stämmer.",
    }


def test_422_for_datum_mer_an_24_manader_fram() -> None:
    langt_fram = (date.today() + timedelta(days=2 * 366 + 1)).isoformat()
    status, kropp = _anropa_json({**GILTIG, "datum": langt_fram})
    assert status == 422
    assert kropp["fel"] == {"datum": "Vi tar emot förfrågningar upp till två år framåt."}


def test_422_for_falt_som_saknas_eller_har_fel_format() -> None:
    status, kropp = _anropa_json({"eventtyp": "privatfest", "datum": "i morgon", "timmar": "tre"})
    assert status == 422
    assert set(kropp["fel"]) == {"datum", "starttid", "timmar", "postnummer"}


def test_422_for_baslada_utan_toppar() -> None:
    status, kropp = _anropa_json({**GILTIG, "tillval": ["baslada"]})
    assert status == 422
    assert kropp["fel"] == {"tillval": "Baslådan kräver toppar."}


def test_422_i_formular_ger_sidan_med_felen_och_valen_kvar() -> None:
    data = {**GILTIG, "postnummer": "000 00"}
    svar = lambda_api.hantera(_handelse(_formular(data), "application/x-www-form-urlencoded"), None)
    assert svar["statusCode"] == 422
    assert svar["headers"]["content-type"].startswith("text/html")
    assert "Postnumret finns inte." in svar["body"]
    assert 'aria-describedby="fel-postnummer"' in svar["body"]
    assert 'value="000 00"' in svar["body"]


@pytest.mark.scenario("001", "us1_s11")
def test_us1_s11_422_for_tom_eventtyp_med_felet_vid_faltet() -> None:
    status, kropp = _anropa_json({**GILTIG, "eventtyp": ""})
    assert status == 422
    assert kropp["fel"] == {"eventtyp": "Välj typ av event."}


@pytest.mark.scenario("001", "us1_s11")
def test_us1_s11_422_i_formular_med_tom_eventtyp_ger_felet_vid_faltet() -> None:
    data = {**GILTIG, "eventtyp": ""}
    svar = lambda_api.hantera(_handelse(_formular(data), "application/x-www-form-urlencoded"), None)
    assert svar["statusCode"] == 422
    assert "Välj typ av event." in svar["body"]
    assert 'aria-describedby="fel-eventtyp"' in svar["body"]


# --- 400, 404 och 429 -----------------------------------------------------------------------


def test_trasig_json_ger_400() -> None:
    svar = lambda_api.hantera(_handelse("{inte json"), None)
    assert svar["statusCode"] == 400
    _foljer_schemat(json.loads(svar["body"]), "Fel")


def test_json_som_inte_ar_ett_objekt_ger_400() -> None:
    assert lambda_api.hantera(_handelse("[1, 2]"), None)["statusCode"] == 400


@pytest.mark.parametrize(
    "kropp",
    [base64.b64encode(b"postnummer=\xff").decode(), "inte base64!"],
    ids=["ogiltig_utf8", "trasig_base64"],
)
def test_formular_som_inte_gar_att_avkoda_ger_400_som_html(kropp: str) -> None:
    handelse = _handelse(kropp, "application/x-www-form-urlencoded")
    handelse["isBase64Encoded"] = True
    svar = lambda_api.hantera(handelse, None)
    assert svar["statusCode"] == 400
    assert svar["headers"]["content-type"].startswith("text/html")
    assert "Något gick fel." in svar["body"]


def test_503_nar_dynamodb_inte_svarar(tabell: str) -> None:
    """Ägarens beslut (research R7): stoppa hellre än släppa igenom utan begränsning."""
    boto3.client("dynamodb").delete_table(TableName=tabell)
    status, kropp = _anropa_json(GILTIG)
    assert status == 503
    _foljer_schemat(kropp, "Fel")
    formular = _handelse(_formular(GILTIG), "application/x-www-form-urlencoded")
    svar = lambda_api.hantera(formular, None)
    assert svar["statusCode"] == 503
    assert svar["headers"]["content-type"].startswith("text/html")


def test_429_som_html_for_formular() -> None:
    for _ in range(120):
        _anropa_json(GILTIG)
    formular = _handelse(_formular(GILTIG), "application/x-www-form-urlencoded")
    svar = lambda_api.hantera(formular, None)
    assert svar["statusCode"] == 429
    assert "Vänta en stund" in svar["body"]


def test_okand_sokvag_ger_404() -> None:
    handelse = _handelse("")
    handelse["rawPath"] = "/api/finns-inte"
    assert lambda_api.hantera(handelse, None)["statusCode"] == 404


def test_429_efter_120_anrop_per_ip_och_timme() -> None:
    for _ in range(120):
        status, _ = _anropa_json(GILTIG)
        assert status == 200
    status, kropp = _anropa_json(GILTIG)
    assert status == 429
    _foljer_schemat(kropp, "Fel")
    assert "Vänta en stund" in kropp["meddelande"]
    assert _anropa_json(GILTIG, ip="203.0.113.7")[0] == 200, "en annan IP-adress påverkas inte"


def test_ip_adressen_sparas_bara_som_hash(tabell: str) -> None:
    _anropa_json(GILTIG)
    poster = boto3.client("dynamodb").scan(TableName=tabell)["Items"]
    assert len(poster) == 1
    nyckel = poster[0]["pk"]["S"]
    assert nyckel.startswith("GRANS#pris_ip_timme#")
    assert "198.51.100.10" not in nyckel
    assert int(poster[0]["radera_efter"]["N"]) > 0


# --- 403: bara via CloudFront (T177, research R7) -------------------------------------------


def _anrop_utan_cloudfront(hemlighet: str | None) -> dict[str, Any]:
    """Ett anrop direkt till API Gateway: utan headern, eller med ett gissat värde."""
    handelse = _handelse(json.dumps(GILTIG))
    del handelse["headers"][lambda_api.URSPRUNGSHEADER]
    if hemlighet is not None:
        handelse["headers"][lambda_api.URSPRUNGSHEADER] = hemlighet
    return lambda_api.hantera(handelse, None)


def test_t177_anrop_via_cloudfront_godtas() -> None:
    assert _anropa_json(GILTIG)[0] == 200


def test_t177_anrop_utan_headern_ger_403() -> None:
    svar = _anrop_utan_cloudfront(None)
    assert svar["statusCode"] == 403
    _foljer_schemat(json.loads(svar["body"]), "Fel")


def test_t177_anrop_med_fel_varde_ger_403() -> None:
    assert _anrop_utan_cloudfront("gissning")["statusCode"] == 403


def test_t177_anrop_som_avvisas_raknas_inte(tabell: str) -> None:
    """Den som går förbi CloudFront ska inte kunna fylla tabellen med räknare."""
    _anrop_utan_cloudfront(None)
    assert boto3.client("dynamodb").scan(TableName=tabell)["Items"] == []


def test_t177_tabell_utan_hemlighet_avvisar_alla_anrop(monkeypatch: pytest.MonkeyPatch) -> None:
    """Saknas hemligheten i drift är något felkonfigurerat. Stoppa hellre än släpp igenom."""
    monkeypatch.delenv(lambda_api.URSPRUNG)
    assert _anropa_json(GILTIG)[0] == 403


def test_t177_lokalt_utan_tabell_och_hemlighet_godtas_alla_anrop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Den lokala servern har ingen CloudFront framför sig och räknar i minnet."""
    monkeypatch.delenv(lambda_api.URSPRUNG)
    monkeypatch.delenv(lambda_api.TABELL)
    lambda_api._begransning.cache_clear()
    handelse = _handelse(json.dumps(GILTIG))
    del handelse["headers"][lambda_api.URSPRUNGSHEADER]
    assert lambda_api.hantera(handelse, None)["statusCode"] == 200
