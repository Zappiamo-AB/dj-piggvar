"""Körningarna av `publicera.yml` via GitHub Actions API, för testerna mot testmiljön (T159).

Webhooken i testprojektet `djpiggvar-test` startar `publicera.yml` med `miljo=test` när ett
dokument publiceras (T154, ägarens beslut 2026-12-27). Testet startar alltså ingen körning
själv, utan läser körningarna som har skapats efter att det publicerade och väntar tills en av
dem är klar. En körning som avbröts, till exempel för att en senare väntande körning ersatte
den i miljöns concurrency-grupp (`publicera-test`, och `publicera-produktion` för
produktionen), räknas inte.

Ett test som väntar på att en ändring ska synas på sajten använder `Publicering`, som stannar
direkt med länken till körningen när publiceringen har fallerat (T402).

Kräver `GITHUB_TOKEN` och `GITHUB_REPOSITORY`, som GitHub Actions sätter. Tokenen behöver
`actions: read`. Bara `urllib` i standardbiblioteket (research R17).
"""

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from http.client import HTTPException
from typing import Any

from klient import vanta_tills

API = "https://api.github.com"
ARBETSFLODET = "publicera.yml"
ARBETSFLODETS_NAMN = "Publicering"
"""`name` i publicera.yml. En körning i kö heter så tills den får sitt `run-name` med miljön."""
MILJOVARIABLER = ("GITHUB_TOKEN", "GITHUB_REPOSITORY")
TIDSGRANS_SEKUNDER = 30
KLAR = "completed"
AVBRUTEN = "cancelled"
FALLERADE = ("failure", "timed_out", "startup_failure")


def saknade_github_variabler() -> list[str]:
    """Miljövariablerna för Actions API som saknas eller är tomma."""
    return [variabel for variabel in MILJOVARIABLER if not os.environ.get(variabel)]


def _som_utc(tidpunkt: datetime) -> str:
    """Tidpunkten som `2026-12-27T18:45:48Z`, som GitHubs sökning förstår."""
    return tidpunkt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _tidpunkt(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


@dataclass(frozen=True)
class Steg:
    namn: str
    slutsats: str | None


@dataclass(frozen=True)
class Korning:
    """En körning av arbetsflödet. `slutsats` är `None` tills körningen är klar."""

    id_: int
    status: str
    slutsats: str | None
    skapad: datetime
    adress: str
    titel: str

    @classmethod
    def ur_svaret(cls, rad: dict[str, Any]) -> "Korning":
        return cls(
            id_=int(rad["id"]),
            status=str(rad["status"]),
            slutsats=rad.get("conclusion"),
            skapad=_tidpunkt(str(rad["created_at"])),
            adress=str(rad["html_url"]),
            titel=str(rad.get("display_title", "")),
        )

    def ar_avslutad(self) -> bool:
        """Klar och inte avbruten av en senare körning."""
        return self.status == KLAR and self.slutsats != AVBRUTEN

    def har_fallerat(self) -> bool:
        return self.status == KLAR and self.slutsats in FALLERADE

    def kan_galla(self, titel: str) -> bool:
        """Har namnet `titel`, eller är inte klar och har inte fått sitt `run-name` än. Miljön
        är okänd då, och att vänta på körningen är det säkra valet."""
        saknar_run_name = self.status != KLAR and self.titel == ARBETSFLODETS_NAMN
        return self.titel == titel or saknar_run_name


def senaste_som_inte_avbrots(korningar: list[Korning]) -> Korning | None:
    """Den senaste körningen, också om den väntar eller pågår. GitHub anger tiden i hela
    sekunder, så id:t avgör ordningen när två körningar skapades samma sekund."""
    kvar = [korning for korning in korningar if korning.slutsats != AVBRUTEN]
    return max(kvar, key=lambda korning: (korning.skapad, korning.id_), default=None)


def ar_tillfalligt(fel: OSError | HTTPException) -> bool:
    """Ett nätfel, för många anrop (429) eller ett fel hos GitHub (5xx). Andra svar med
    felkod, som 401 och 403, beror på en fel inställning."""
    if isinstance(fel, urllib.error.HTTPError):
        return fel.code == 429 or fel.code >= 500
    return True


@dataclass(frozen=True)
class Actions:
    repo: str
    token: str

    def _hamta(self, sokvag: str, parametrar: dict[str, str] | None = None) -> Any:
        fraga = f"?{urllib.parse.urlencode(parametrar)}" if parametrar else ""
        forfragan = urllib.request.Request(
            f"{API}/repos/{self.repo}/{sokvag}{fraga}",
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        with urllib.request.urlopen(forfragan, timeout=TIDSGRANS_SEKUNDER) as svar:
            return json.loads(svar.read())

    def alla_korningar(self, sedan: datetime) -> list[Korning]:
        """Körningarna av publicera.yml som har startats för hand eller av webhooken efter
        tidpunkten, i alla miljöer, den äldsta först."""
        svar = self._hamta(
            f"actions/workflows/{ARBETSFLODET}/runs",
            {"event": "workflow_dispatch", "created": f">={_som_utc(sedan)}", "per_page": "50"},
        )
        korningar = [Korning.ur_svaret(rad) for rad in svar["workflow_runs"]]
        return sorted(korningar, key=lambda korning: korning.skapad)

    def korningar(self, sedan: datetime, titel: str) -> list[Korning]:
        """Körningarna efter tidpunkten med namnet `titel`, den äldsta först. Namnet är
        `run-name`, som visar miljön, så att körningar i produktionen inte räknas
        (förgranskningen av #216)."""
        return [korning for korning in self.alla_korningar(sedan) if korning.titel == titel]

    def forsta_avslutade(self, sedan: datetime, titel: str) -> Korning | None:
        korningar = self.korningar(sedan, titel)
        avslutade = [korning for korning in korningar if korning.ar_avslutad()]
        return avslutade[0] if avslutade else None

    def vanta_pa_avslutad_korning(
        self, sedan: datetime, titel: str, sekunder: float, intervall: float = 15
    ) -> Korning:
        """Den första körningen med namnet `titel` efter tidpunkten som blir klar utan att
        avbrytas."""
        slut = time.monotonic() + sekunder
        while True:
            korning = self.forsta_avslutade(sedan, titel)
            if korning is not None:
                return korning
            if time.monotonic() > slut:
                raise TimeoutError(f"Ingen körning av {ARBETSFLODET} blev klar inom {sekunder} s.")
            time.sleep(intervall)

    def stegen(self, korning: Korning) -> list[Steg]:
        """Stegen i körningens alla jobb, med namnet som står i arbetsflödet."""
        svar = self._hamta(f"actions/runs/{korning.id_}/jobs")
        return [
            Steg(namn=str(steg["name"]), slutsats=steg.get("conclusion"))
            for jobb in svar["jobs"]
            for steg in jobb.get("steps", [])
        ]


class PubliceringenFallerade(AssertionError):
    """Publiceringen som skulle visa ändringen på sajten har fallerat."""


@dataclass(frozen=True)
class Publicering:
    """Publiceringen av en ändring: körningarna med namnet `titel` sedan ändringen gjordes."""

    actions: Actions
    sedan: datetime
    titel: str

    def vanta_tills(self, villkor: Callable[[], bool], sekunder: float, intervall: float) -> None:
        """Väntar tills ändringen syns på sajten, eller stannar när publiceringen fallerat."""

        def syns() -> bool:
            if villkor():
                return True
            self._stanna_om_den_har_fallerat()
            return False

        vanta_tills(syns, sekunder, intervall)

    def _stanna_om_den_har_fallerat(self) -> None:
        senaste = senaste_som_inte_avbrots(self._korningarna())
        if senaste is not None and senaste.har_fallerat():
            raise PubliceringenFallerade(f"{ARBETSFLODET} fallerade: {senaste.adress}")

    def _korningarna(self) -> list[Korning]:
        """Körningarna som kan gälla ändringen. Ett tillfälligt fel i anropet ger en tom lista,
        så att väntan fortsätter till nästa försök."""
        try:
            alla = self.actions.alla_korningar(self.sedan)
        except (OSError, HTTPException) as fel:
            if not ar_tillfalligt(fel):
                raise
            print(f"Körningarna av {ARBETSFLODET} gick inte att läsa, nytt försök: {fel!r}")
            return []
        return [korning for korning in alla if korning.kan_galla(self.titel)]


def actions_ur_miljon() -> Actions:
    return Actions(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"])
