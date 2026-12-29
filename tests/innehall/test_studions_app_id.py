"""Studions app-id läses ur miljövariabeln `SANITY_STUDIO_APP_ID` (T410).

`cms/sanity.cli.ts` lämnar id:t som `deployment.appId`, så att `sanity deploy` träffar rätt
Studio för test och produktion utan att fråga. Utan variabeln är inställningarna som förut.
Testet läser inställningarna med Node.js, som kör TypeScript, och kräver Studios paket
(`npm ci --prefix cms`).
"""

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

CMS = Path(__file__).resolve().parents[2] / "cms"
VARIABELN = "SANITY_STUDIO_APP_ID"
LAS_INSTALLNINGARNA = (
    'const modulen = await import("./sanity.cli.ts");console.log(JSON.stringify(modulen.default));'
)


def _installningarna(**variabler: str) -> dict[str, Any]:
    node = shutil.which("node")
    assert node is not None, "node saknas"
    miljo = {namn: varde for namn, varde in os.environ.items() if namn != VARIABELN}
    korning = subprocess.run(
        [node, "--input-type=module", "--eval", LAS_INSTALLNINGARNA],
        cwd=CMS,
        env={**miljo, "SANITY_STUDIO_PROJEKT_ID": "abc123xy", **variabler},
        capture_output=True,
        text=True,
        check=True,
    )
    installningarna: dict[str, Any] = json.loads(korning.stdout)
    return installningarna


def test_studions_app_id_lases_ur_miljovariabeln() -> None:
    installningarna = _installningarna(SANITY_STUDIO_APP_ID="exempel-app-id")

    assert installningarna.get("deployment", {}).get("appId") == "exempel-app-id"


def test_utan_variabeln_har_studion_inget_app_id() -> None:
    installningarna = _installningarna()

    assert not installningarna.get("deployment", {}).get("appId")
    assert installningarna["api"] == {"projectId": "abc123xy", "dataset": "production"}
