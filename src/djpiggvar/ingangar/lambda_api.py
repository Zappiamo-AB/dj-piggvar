"""Lambda-hanteraren för /api/* (kompositionsrot, contracts/api.openapi.yaml).

SPÅRLJUS (research R28): bara POST /api/prisforslag med JSON. Validering per fält,
formulärdata, HTML-svar och begränsning av anrop kommer i US1 (T049, T050).
"""

import json
from dataclasses import asdict
from datetime import date, time
from functools import cache
from typing import Any

from djpiggvar.gemensamt.adaptrar.loggning import logga
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.ingangar.sokvagar import projektrot
from djpiggvar.prissattning import Prisforfragan, Prisforslag, berakna_prisforslag

JSON = {"content-type": "application/json; charset=utf-8", "cache-control": "no-store"}


@cache
def _sprak() -> Sprakfil:
    return Sprakfil.las(projektrot() / "content" / "sv" / "ui.toml")


def _svar(status: int, kropp: dict[str, Any]) -> dict[str, Any]:
    return {"statusCode": status, "headers": JSON, "body": json.dumps(kropp, ensure_ascii=False)}


def _prisforfragan(data: dict[str, Any]) -> Prisforfragan:
    return Prisforfragan(
        eventtyp=str(data["eventtyp"]),
        datum=date.fromisoformat(str(data["datum"])),
        starttid=time.fromisoformat(str(data["starttid"])),
        timmar=int(data["timmar"]),
        postnummer=str(data["postnummer"]).replace(" ", ""),
        tillval=frozenset(str(t) for t in data.get("tillval", [])),
    )


def _som_json(forslag: Prisforslag) -> dict[str, Any]:
    sprak = _sprak()
    data = asdict(forslag)
    for rad, original in zip(data["rader"], forslag.rader, strict=True):
        rad["text"] = sprak.text(original.text_id, timmar=3)
        del rad["text_id"]
    return data


def _prisforslag(kropp: str | None) -> dict[str, Any]:
    try:
        data = json.loads(kropp or "")
        forfragan = _prisforfragan(data)
    except (ValueError, KeyError, TypeError):
        return _svar(400, {"meddelande": _sprak().text("fel.allmant")})
    forslag = berakna_prisforslag(forfragan)
    logga("prisforslag", summa=forslag.summa_inkl_moms, prisversion=forslag.prisversion)
    return _svar(200, _som_json(forslag))


def hantera(handelse: dict[str, Any], kontext: object) -> dict[str, Any]:
    """Ingången för API Gateway HTTP API (payload 2.0)."""
    del kontext
    metod = handelse["requestContext"]["http"]["method"]
    sokvag = handelse.get("rawPath", "")
    if metod == "POST" and sokvag == "/api/prisforslag":
        return _prisforslag(handelse.get("body"))
    return _svar(404, {"meddelande": "Finns inte."})
