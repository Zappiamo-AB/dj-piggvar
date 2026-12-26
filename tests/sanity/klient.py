"""Testhjälpen mot testprojektet i Sanity (T157, research R31).

Skapar utkast, publicerar och avpublicerar via Actions API, tar bort dokument och frågar med
ett perspektiv. Testdokument får id med prefixet `test-<körning>-` och tas bort av testernas
fixturer. Städsteget tar bort rester äldre än ett dygn:

    SANITY_PROJEKT_ID=... SANITY_TEST_TOKEN=... uv run python tests/sanity/klient.py stada

Bara `urllib` i standardbiblioteket (research R17).
"""

import json
import os
import sys
import time
import urllib.parse
import urllib.request
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

API_VERSION = "v2025-02-19"
DATASET = "production"
PREFIX = "test-"
UTKAST = "drafts."
ETT_DYGN = timedelta(days=1)
TIDSGRANS_SEKUNDER = 30


def korningens_prefix() -> str:
    """`test-<körning>-`, med körningens id i GitHub Actions eller ett slumpat id lokalt."""
    korning = os.environ.get("GITHUB_RUN_ID") or uuid.uuid4().hex[:10]
    return f"{PREFIX}{korning.lower()}-"


def ar_testdokument(id_: str) -> bool:
    return id_.removeprefix(UTKAST).startswith(PREFIX)


def _skapat(rad: dict[str, Any]) -> datetime:
    return datetime.fromisoformat(str(rad["_createdAt"]).replace("Z", "+00:00"))


def gamla_testdokument(rader: list[dict[str, Any]], nu: datetime) -> list[str]:
    """Id:na på testdokument (också utkast) som skapades för mer än ett dygn sedan."""
    return [
        str(rad["_id"])
        for rad in rader
        if ar_testdokument(str(rad["_id"])) and nu - _skapat(rad) > ETT_DYGN
    ]


@dataclass(frozen=True)
class Klient:
    projekt_id: str
    token: str

    def _adress(self, vard: str, del_: str) -> str:
        return f"https://{self.projekt_id}.{vard}/{API_VERSION}/data/{del_}/{DATASET}"

    def _skicka(self, del_: str, kropp: dict[str, Any]) -> Any:
        forfragan = urllib.request.Request(
            self._adress("api.sanity.io", del_),
            data=json.dumps(kropp).encode(),
            headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(forfragan, timeout=TIDSGRANS_SEKUNDER) as svar:
            return json.loads(svar.read())

    def _handling(self, handling: dict[str, Any]) -> Any:
        return self._skicka("actions", {"actions": [handling]})

    def skapa_utkast(self, dokument: dict[str, Any]) -> None:
        """Skapar ett utkast av dokumentet. `dokument["_id"]` är det publicerade id:t."""
        id_ = dokument["_id"]
        self._handling(
            {
                "actionType": "sanity.action.document.create",
                "publishedId": id_,
                "attributes": {**dokument, "_id": f"{UTKAST}{id_}"},
                "ifExists": "fail",
            }
        )

    def andra_utkast(self, id_: str, falt: dict[str, Any]) -> None:
        """Sparar en ändring som utkast, som en redigerare som inte publicerar."""
        self._handling(
            {
                "actionType": "sanity.action.document.edit",
                "draftId": f"{UTKAST}{id_}",
                "publishedId": id_,
                "patch": {"set": falt},
            }
        )

    def publicera(self, id_: str) -> None:
        self._handling(
            {
                "actionType": "sanity.action.document.publish",
                "draftId": f"{UTKAST}{id_}",
                "publishedId": id_,
            }
        )

    def avpublicera(self, id_: str) -> None:
        self._handling(
            {
                "actionType": "sanity.action.document.unpublish",
                "draftId": f"{UTKAST}{id_}",
                "publishedId": id_,
            }
        )

    def ta_bort(self, id_: str) -> None:
        """Tar bort dokumentet och dess utkast. Ett id som inte finns ger inget fel."""
        utan_prefix = id_.removeprefix(UTKAST)
        mutationer = [{"delete": {"id": utan_prefix}}, {"delete": {"id": f"{UTKAST}{utan_prefix}"}}]
        self._skicka("mutate", {"mutations": mutationer})

    def fraga(self, groq: str, perspektiv: str = "published", *, cdn: bool = False) -> Any:
        """Svaret på frågan. `cdn` frågar `apicdn`, som bygget gör."""
        vard = "apicdn.sanity.io" if cdn else "api.sanity.io"
        parametrar = urllib.parse.urlencode({"query": groq, "perspective": perspektiv})
        forfragan = urllib.request.Request(
            f"{self._adress(vard, 'query')}?{parametrar}",
            headers={"Authorization": f"Bearer {self.token}"},
        )
        with urllib.request.urlopen(forfragan, timeout=TIDSGRANS_SEKUNDER) as svar:
            return json.loads(svar.read())["result"]

    def stada(self, nu: datetime | None = None) -> list[str]:
        """Tar bort testdokument äldre än ett dygn och returnerar deras id."""
        groq = (
            f'*[string::startsWith(_id, "{PREFIX}") || string::startsWith(_id, "{UTKAST}{PREFIX}")]'
        )
        rader = self.fraga(f"{groq}{{_id, _createdAt}}", perspektiv="raw")
        gamla = gamla_testdokument(rader, nu or datetime.now(UTC))
        for id_ in gamla:
            self.ta_bort(id_)
        return gamla


def vanta_tills(villkor: Callable[[], bool], sekunder: float = 90, intervall: float = 3) -> None:
    """Väntar tills villkoret är sant, till exempel att `apicdn` visar ett nytt dokument."""
    slut = time.monotonic() + sekunder
    while not villkor():
        if time.monotonic() > slut:
            raise TimeoutError(f"Villkoret blev inte sant inom {sekunder} sekunder.")
        time.sleep(intervall)


def klient_ur_miljon() -> Klient:
    return Klient(os.environ["SANITY_PROJEKT_ID"], os.environ["SANITY_TEST_TOKEN"])


def main(argument: list[str]) -> int:
    if argument != ["stada"]:
        print("Användning: klient.py stada", file=sys.stderr)
        return 2
    for id_ in klient_ur_miljon().stada():
        print(f"Tog bort {id_}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
