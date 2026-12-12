"""HTTP-delen av Lambdan: händelsen från API Gateway HTTP API (payload 2.0) in och svaret ut.

Content negotiation (contracts/api.openapi.yaml): ett formulär utan JavaScript får HTML tillbaka.
JSON från kalkylatorns skript får JSON.
"""

import base64
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qs

FORMULAR = "application/x-www-form-urlencoded"
NO_STORE = "no-store"


@dataclass(frozen=True)
class HttpForfragan:
    metod: str
    sokvag: str
    headers: Mapping[str, str]
    kropp: str
    avsandare: str

    @classmethod
    def fran_handelse(cls, handelse: Mapping[str, Any]) -> "HttpForfragan":
        headers = {namn.lower(): varde for namn, varde in (handelse.get("headers") or {}).items()}
        http = handelse["requestContext"]["http"]
        return cls(
            metod=http["method"],
            sokvag=handelse.get("rawPath", ""),
            headers=headers,
            kropp=_kropp(handelse),
            avsandare=_avsandare(headers, http),
        )

    @property
    def ar_formular(self) -> bool:
        return self.headers.get("content-type", "").startswith(FORMULAR)

    @property
    def vill_ha_html(self) -> bool:
        return self.ar_formular and "application/json" not in self.headers.get("accept", "")

    def data(self, listfalt: frozenset[str]) -> dict[str, object]:
        """Fälten i kroppen. Fälten i `listfalt` blir listor i formulär. ValueError om trasig."""
        if self.ar_formular:
            falt = parse_qs(self.kropp, keep_blank_values=True)
            return {namn: v if namn in listfalt else v[0] for namn, v in falt.items()}
        data = json.loads(self.kropp)
        if not isinstance(data, dict):
            raise ValueError("JSON-kroppen är inte ett objekt.")
        return data


def json_svar(status: int, kropp: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json; charset=utf-8", "cache-control": NO_STORE},
        "body": json.dumps(kropp, ensure_ascii=False),
    }


def html_svar(status: int, html: str) -> dict[str, Any]:
    return {
        "statusCode": status,
        "headers": {"content-type": "text/html; charset=utf-8", "cache-control": NO_STORE},
        "body": html,
    }


def _kropp(handelse: Mapping[str, Any]) -> str:
    kropp = handelse.get("body") or ""
    if handelse.get("isBase64Encoded"):
        return base64.b64decode(kropp).decode("utf-8")
    return str(kropp)


def _avsandare(headers: Mapping[str, str], http: Mapping[str, Any]) -> str:
    """IP-adressen från CloudFront (`ip:port`), annars den API Gateway ser (lokalt och i test)."""
    adress = headers.get("cloudfront-viewer-address")
    if adress:
        return adress.rsplit(":", 1)[0]
    return str(http.get("sourceIp", "okänd"))
