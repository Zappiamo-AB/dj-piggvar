"""Mätningen av TypeScript-täckningen under e2e i Chromium (T288, research R43 punkt 3).

Mätningen är testinfrastruktur, som `bevis()`, och ligger därför under `tests/e2e/`, så att
den inte räknas som källkod i täckningen. `conftest.py` registrerar modulen som en plugin, så
den körs varje gång e2e-testerna körs, utan `-p`.

I varje test som använder Playwrights `browser` i Chromium, direkt eller genom `page`, får
varje ny kontext en lyssnare som startar V8:s täckning på varje ny sida, med
`Profiler.startPreciseCoverage` i en CDP-session (Playwrights `page.coverage` finns bara i
Node). Täckningen hämtas när testet är klart, innan fixturerna stänger sidorna. Skripten under
`/js/` hör till filerna i `dist/js/` som fixturen `dist` har byggt. Firefox och WebKit mäts
inte, eftersom V8 bara finns i Chromium. Ett skript som inget test laddar räknas som okört.

När testerna är klara skrivs datan till `.tackning/e2e-v8.json`, och
`scripts/v8_till_istanbul.mjs` räknar om den till `frontend/src/*.ts` med source maps och
skriver `.tackning/e2e-typescript.json` i Istanbuls format, som `make tackning` läser.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import pytest
from playwright.sync_api import BrowserContext, CDPSession, Error, Page

ROT = Path(__file__).resolve().parents[2]
DATAKATALOGEN = ROT / ".tackning"
V8_DATA = "e2e-v8.json"
TYPESCRIPT_DATA = "e2e-typescript.json"
OMRAKNINGEN = ROT / "scripts" / "v8_till_istanbul.mjs"
SKRIPTENS_KATALOG = "js"


def _okord_tackning(fil: Path) -> list[dict[str, Any]]:
    """V8:s täckning för ett skript som inte har körts: hela filen med antalet 0."""
    langd = len(fil.read_text(encoding="utf-8").encode("utf-16-le")) // 2
    omrade = {"startOffset": 0, "endOffset": langd, "count": 0}
    return [{"functionName": "", "isBlockCoverage": True, "ranges": [omrade]}]


def _hamta(sessionen: CDPSession) -> list[dict[str, Any]]:
    """Täckningen för sidans skript, eller inget när testet redan har stängt sidan."""
    try:
        skripten: list[dict[str, Any]] = sessionen.send("Profiler.takePreciseCoverage")["result"]
    except Error:
        return []
    return skripten


@dataclass
class Insamlingen:
    """V8:s täckning för skripten i `dist/js/`, en post per sida och skript."""

    dist: Path | None = None
    sessionerna: list[CDPSession] = field(default_factory=list)
    posterna: list[dict[str, Any]] = field(default_factory=list)

    def starta(self, page: Page) -> None:
        """Startar täckningen på en ny sida, innan den har laddat något skript."""
        sessionen = page.context.new_cdp_session(page)
        sessionen.send("Profiler.enable")
        sessionen.send("Profiler.startPreciseCoverage", {"callCount": True, "detailed": True})
        self.sessionerna.append(sessionen)

    def filen_for(self, adress: str) -> Path | None:
        """Filen i `dist/js/` som adressen pekar på, eller None för andra skript."""
        sokvagen = urlparse(adress).path.lstrip("/")
        if self.dist is None or not sokvagen.startswith(f"{SKRIPTENS_KATALOG}/"):
            return None
        fil = self.dist / sokvagen
        return fil if fil.is_file() else None

    def hamta_testets_tackning(self) -> None:
        """Hämtar täckningen från sidorna som testet har öppnat."""
        for sessionen in self.sessionerna:
            for skriptet in _hamta(sessionen):
                fil = self.filen_for(skriptet["url"])
                if fil is not None:
                    self.posterna.append({"fil": str(fil), "funktioner": skriptet["functions"]})
        self.sessionerna.clear()

    def med_okorda_skript(self) -> list[dict[str, Any]]:
        """Posterna, och en post med antalet 0 för varje skript som inget test laddade."""
        if self.dist is None:
            return self.posterna
        korda = {post["fil"] for post in self.posterna}
        okorda = [
            {"fil": str(fil), "funktioner": _okord_tackning(fil)}
            for fil in sorted((self.dist / SKRIPTENS_KATALOG).glob("*.js"))
            if str(fil) not in korda
        ]
        return [*self.posterna, *okorda]


INSAMLINGEN = Insamlingen()


@dataclass(frozen=True)
class KontexterMedTackning:
    """`browser.new_context` med en lyssnare som startar täckningen på varje ny sida."""

    new_context: Callable[..., BrowserContext]

    def __call__(self, *args: Any, **kwargs: Any) -> BrowserContext:
        kontext = self.new_context(*args, **kwargs)
        kontext.on("page", INSAMLINGEN.starta)
        return kontext


def _ska_matas(request: pytest.FixtureRequest) -> bool:
    if "browser" not in request.fixturenames:
        return False
    return bool(request.getfixturevalue("browser_name") == "chromium")


@pytest.fixture(autouse=True)
def _typescript_tackning(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Låter kontexterna som testet skapar i Chromium mäta täckningen på sina sidor."""
    if not _ska_matas(request):
        return
    INSAMLINGEN.dist = request.getfixturevalue("dist")
    browser = request.getfixturevalue("browser")
    monkeypatch.setattr(browser, "new_context", KontexterMedTackning(browser.new_context))


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_teardown() -> None:
    """Hämtar testets täckning innan fixturerna stänger sidorna och kontexterna."""
    INSAMLINGEN.hamta_testets_tackning()


def _rakna_om(v8_data: Path, typescript_data: Path) -> None:
    node = shutil.which("node")
    if node is None:
        sys.stderr.write("Varning: node saknas, så TypeScript-täckningen räknades inte om.\n")
        return
    resultat = subprocess.run(
        [node, str(OMRAKNINGEN), str(v8_data), str(typescript_data)],
        cwd=ROT,
        capture_output=True,
        text=True,
        check=False,
    )
    if resultat.returncode != 0:
        sys.stderr.write(f"Varning: TypeScript-täckningen räknades inte om:\n{resultat.stderr}")


def pytest_sessionstart() -> None:
    """Tar bort datan från en tidigare körning (T293, spec 002 US5 scenario 18).

    Annars visar `make tackning` TypeScript-täckningen från en gammal körning när e2e körs
    utan Chromium eller med ett urval som inte startar Chromium. Katalogen läses här, inte
    när modulen läses in, så att ett test kan peka om `DATAKATALOGEN`.
    """
    for namn in (V8_DATA, TYPESCRIPT_DATA):
        (DATAKATALOGEN / namn).unlink(missing_ok=True)


def pytest_sessionfinish() -> None:
    """Skriver V8:s täckning och räknar om den till TypeScript, när något har mätts."""
    if not INSAMLINGEN.posterna:
        return
    DATAKATALOGEN.mkdir(exist_ok=True)
    v8_data = DATAKATALOGEN / V8_DATA
    v8_data.write_text(json.dumps(INSAMLINGEN.med_okorda_skript()), encoding="utf-8")
    _rakna_om(v8_data, DATAKATALOGEN / TYPESCRIPT_DATA)
