"""Lambda-hanteraren för /api/* (kompositionsrot, contracts/api.openapi.yaml).

Just nu: POST /api/prisforslag med JSON, med fel per fält (422). Formulärdata, HTML-svar och
begränsning av anrop kommer i T049 och T050.
"""

import json
from dataclasses import asdict
from datetime import date, time
from functools import cache
from typing import Any

from djpiggvar.gemensamt.adaptrar.klocka import idag_i_stockholm
from djpiggvar.gemensamt.adaptrar.loggning import logga
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.ingangar.sokvagar import projektrot
from djpiggvar.prissattning import (
    Faltfel,
    JsonKommunKalla,
    OgiltigPrisforfragan,
    Prisberakning,
    Prisforfragan,
    Prisforslag,
    TomlPrisregelKalla,
)

JSON = {"content-type": "application/json; charset=utf-8", "cache-control": "no-store"}


@cache
def _sprak() -> Sprakfil:
    return Sprakfil.las(projektrot() / "content" / "sv" / "ui.toml")


@cache
def _berakning() -> Prisberakning:
    """Skapas en gång per Lambda-instans. Fel i prisreglerna stoppar starten."""
    rot = projektrot()
    return Prisberakning(
        TomlPrisregelKalla(rot / "config" / "prisregler.toml"),
        JsonKommunKalla(rot / "data" / "postnummer.json"),
        idag=idag_i_stockholm,
    )


def _text(text_id: str, **varden: object) -> str:
    """Texten från språkfilen, med prisreglernas värden för timmar insatta."""
    regler = _berakning().prisregler()
    return _sprak().text(
        text_id,
        timmar=regler.grundpaket.ingaende_timmar,
        min=regler.timmar.min,
        max=regler.timmar.max,
        **varden,
    )


def _svar(status: int, kropp: dict[str, Any]) -> dict[str, Any]:
    return {"statusCode": status, "headers": JSON, "body": json.dumps(kropp, ensure_ascii=False)}


def _prisforfragan(data: dict[str, Any]) -> Prisforfragan:
    return Prisforfragan(
        eventtyp=str(data["eventtyp"]),
        datum=date.fromisoformat(str(data["datum"])),
        starttid=time.fromisoformat(str(data["starttid"])),
        timmar=int(data["timmar"]),
        postnummer=str(data["postnummer"]),
        tillval=frozenset(str(t) for t in data.get("tillval", [])),
    )


def _som_json(forslag: Prisforslag) -> dict[str, Any]:
    data = asdict(forslag)
    for rad, original in zip(data["rader"], forslag.rader, strict=True):
        rad["text"] = _text(original.text_id, antal=original.antal)
        del rad["text_id"]
    return data


def _som_valideringsfel(fel: tuple[Faltfel, ...]) -> dict[str, Any]:
    """Fältnamn till felmeddelande. Det första felet per fält visas."""
    per_falt: dict[str, str] = {}
    for faltfel in fel:
        per_falt.setdefault(faltfel.falt, _text(faltfel.text_id))
    return {"fel": per_falt}


def _prisforslag(kropp: str | None) -> dict[str, Any]:
    try:
        data = json.loads(kropp or "")
        forfragan = _prisforfragan(data)
    except (ValueError, KeyError, TypeError):
        return _svar(400, {"meddelande": _sprak().text("fel.allmant")})
    try:
        forslag = _berakning().rakna_ut(forfragan)
    except OgiltigPrisforfragan as ogiltig:
        return _svar(422, _som_valideringsfel(ogiltig.fel))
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
