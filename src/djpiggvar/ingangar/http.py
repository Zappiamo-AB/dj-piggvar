"""HTTP-delen av Lambdan: händelsen från API Gateway HTTP API (payload 2.0) in och svaret ut.

Content negotiation (contracts/api.openapi.yaml): ett formulär utan JavaScript får HTML tillbaka.
JSON från kalkylatorns skript får JSON.

Alla svar har säkerhetshuvudena ur `config/sakerhetshuvuden.toml`, också felen, eftersom
CloudFront inte sätter dem på API:ts svar (research R63).
"""

import base64
import json
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from typing import Any
from urllib.parse import parse_qs

from djpiggvar.ingangar.sokvagar import projektrot

FORMULAR = "application/x-www-form-urlencoded"
NO_STORE = "no-store"
BESOKAREN = "x-djpiggvar-besokare"
"""Headern med besökarens IP-adress. CloudFront skriver alltid över den (US7-3, research R63)."""


@dataclass(frozen=True)
class HttpForfragan:
    metod: str
    sokvag: str
    headers: Mapping[str, str]
    kropp: str
    avsandare: str
    ar_base64: bool = False

    @classmethod
    def fran_handelse(cls, handelse: Mapping[str, Any]) -> "HttpForfragan":
        headers = {namn.lower(): varde for namn, varde in (handelse.get("headers") or {}).items()}
        http = handelse["requestContext"]["http"]
        return cls(
            metod=http["method"],
            sokvag=handelse.get("rawPath", ""),
            headers=headers,
            kropp=str(handelse.get("body") or ""),
            avsandare=_avsandare(headers, http),
            ar_base64=bool(handelse.get("isBase64Encoded")),
        )

    @property
    def ar_formular(self) -> bool:
        return self.headers.get("content-type", "").startswith(FORMULAR)

    @property
    def vill_ha_html(self) -> bool:
        return self.ar_formular and "application/json" not in self.headers.get("accept", "")

    def data(self, listfalt: frozenset[str]) -> dict[str, object]:
        """Fälten i kroppen. Fälten i `listfalt` blir listor i formulär.

        ValueError om kroppen är trasig: fel base64, fel UTF-8, fel JSON eller inget objekt.
        """
        kropp = self._text()
        if self.ar_formular:
            falt = parse_qs(kropp, keep_blank_values=True)
            return {namn: v if namn in listfalt else v[0] for namn, v in falt.items()}
        data = json.loads(kropp)
        if not isinstance(data, dict):
            raise ValueError("JSON-kroppen är inte ett objekt.")
        return data

    def _text(self) -> str:
        """Kroppen som text. API Gateway base64-kodar till exempel formulär."""
        if not self.ar_base64:
            return self.kropp
        return base64.b64decode(self.kropp, validate=True).decode("utf-8")


def json_svar(status: int, kropp: Mapping[str, Any]) -> dict[str, Any]:
    return _svar(status, "application/json", json.dumps(kropp, ensure_ascii=False))


def html_svar(status: int, html: str) -> dict[str, Any]:
    return _svar(status, "text/html", html)


def _svar(status: int, medietyp: str, kropp: str) -> dict[str, Any]:
    return {
        "statusCode": status,
        "headers": {
            **_sakerhetshuvuden(),
            "content-type": f"{medietyp}; charset=utf-8",
            "cache-control": NO_STORE,
        },
        "body": kropp,
    }


@cache
def _sakerhetshuvuden() -> dict[str, str]:
    """Headerns namn i små bokstäver och dess värde. Läses en gång per Lambda-instans."""
    fil = projektrot() / "config" / "sakerhetshuvuden.toml"
    huvuden: dict[str, str] = tomllib.loads(fil.read_text(encoding="utf-8"))["huvuden"]
    return huvuden


def _avsandare(headers: Mapping[str, str], http: Mapping[str, Any]) -> str:
    """IP-adressen från CloudFront, annars den API Gateway ser (lokalt och i test).

    API:t driftsätts före sajtstacken, så `CloudFront-Viewer-Address` (`ip:port`) läses när den
    nya headern saknas. Den tas bort i T451.
    """
    besokaren = headers.get(BESOKAREN)
    if besokaren:
        return besokaren
    adress = headers.get("cloudfront-viewer-address")
    if adress:
        return adress.rsplit(":", 1)[0]
    return str(http.get("sourceIp", "okänd"))
