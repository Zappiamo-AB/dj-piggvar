"""Spårljuset genom Lambda-hanteraren (research R28). Ersätts av kontraktstesterna i T039."""

import json
from datetime import date, timedelta
from typing import Any

from djpiggvar.ingangar.lambda_api import hantera


def _handelse(metod: str, sokvag: str, kropp: dict[str, Any] | None = None) -> dict[str, Any]:
    """En händelse i formatet från API Gateway HTTP API (payload 2.0)."""
    return {
        "version": "2.0",
        "rawPath": sokvag,
        "headers": {"content-type": "application/json", "accept": "application/json"},
        "requestContext": {"http": {"method": metod, "path": sokvag}},
        "body": json.dumps(kropp) if kropp is not None else None,
        "isBase64Encoded": False,
    }


GILTIG = {
    "eventtyp": "privatfest",
    "datum": (date.today() + timedelta(days=60)).isoformat(),
    "starttid": "20:00",
    "timmar": 3,
    "postnummer": "582 22",
    "tillval": [],
}


def test_prisforslag_ger_grundpaketet_som_json() -> None:
    svar = hantera(_handelse("POST", "/api/prisforslag", GILTIG), None)
    assert svar["statusCode"] == 200
    assert svar["headers"]["content-type"].startswith("application/json")
    kropp = json.loads(svar["body"])
    assert kropp["summa_inkl_moms"] == 5000
    assert kropp["rader"][0]["text"] == "Grundpaket: DJ, DJ-bänk och 3 timmar"


def test_okand_sokvag_ger_404() -> None:
    assert hantera(_handelse("GET", "/api/finns-inte"), None)["statusCode"] == 404


def test_trasig_json_ger_400() -> None:
    handelse = _handelse("POST", "/api/prisforslag")
    handelse["body"] = "{inte json"
    assert hantera(handelse, None)["statusCode"] == 400


def test_extra_timmar_far_sin_text() -> None:
    svar = hantera(_handelse("POST", "/api/prisforslag", {**GILTIG, "timmar": 5}), None)
    kropp = json.loads(svar["body"])
    assert kropp["summa_inkl_moms"] == 7500
    assert kropp["rader"][1]["text"] == "2 extra timmar"


def test_postnummer_som_inte_finns_ger_422_med_fel_per_falt() -> None:
    fel = {**GILTIG, "postnummer": "000 00", "timmar": 20}
    svar = hantera(_handelse("POST", "/api/prisforslag", fel), None)
    assert svar["statusCode"] == 422
    assert json.loads(svar["body"])["fel"] == {
        "timmar": "Välj mellan 3 och 12 timmar.",
        "postnummer": "Postnumret finns inte. Kontrollera att det stämmer.",
    }
