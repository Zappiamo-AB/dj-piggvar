"""Körningarna av `publicera.yml` via GitHub Actions API, för testerna mot testmiljön (T159).

Webhooken i testprojektet `djpiggvar-test` startar `publicera.yml` med `miljo=test` när ett
dokument publiceras (T154, ägarens beslut 2026-12-27). Testet startar alltså ingen körning
själv, utan läser körningarna som har skapats efter att det publicerade och väntar tills en av
dem är klar. En körning som avbröts, till exempel för att en senare väntande körning ersatte
den i miljöns concurrency-grupp (`publicera-test`, och `publicera-produktion` för
produktionen), räknas inte.

Kräver `GITHUB_TOKEN` och `GITHUB_REPOSITORY`, som GitHub Actions sätter. Tokenen behöver
`actions: read`. Bara `urllib` i standardbiblioteket (research R17).
"""

import json
import os
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

API = "https://api.github.com"
ARBETSFLODET = "publicera.yml"
MILJOVARIABLER = ("GITHUB_TOKEN", "GITHUB_REPOSITORY")
TIDSGRANS_SEKUNDER = 30
KLAR = "completed"
AVBRUTEN = "cancelled"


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

    def korningar(self, sedan: datetime, titel: str) -> list[Korning]:
        """Körningarna av publicera.yml med namnet `titel` som har startats för hand eller av
        webhooken efter tidpunkten, den äldsta först. Namnet är `run-name`, som visar miljön,
        så att körningar i produktionen inte räknas (förgranskningen av #216)."""
        svar = self._hamta(
            f"actions/workflows/{ARBETSFLODET}/runs",
            {"event": "workflow_dispatch", "created": f">={_som_utc(sedan)}", "per_page": "50"},
        )
        korningar = [Korning.ur_svaret(rad) for rad in svar["workflow_runs"]]
        med_titeln = [korning for korning in korningar if korning.titel == titel]
        return sorted(med_titeln, key=lambda korning: korning.skapad)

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


def actions_ur_miljon() -> Actions:
    return Actions(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"])
