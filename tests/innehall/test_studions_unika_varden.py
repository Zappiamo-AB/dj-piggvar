"""Studios regler om unika värden, prövade mot ett påhittat dataset (T412, US4-5, FR-029).

En DJ får inte ha samma namn som en annan DJ, utan skillnad på gemener och versaler och utan
blanksteg först och sist (contracts/innehallsmodell.md, *dj*). Utkastet och den publicerade
versionen av samma DJ är samma DJ. Ett tillval har högst en tillvalstext (*tillval_text*).

Kommandot `validera` i `cms/` ställer inga frågor till ett dataset. Därför kör testet Sanitys
validering direkt, med schemat i `cms/schemas/` och en klient vars `fetch(fråga, parametrar)`
räknar ut svaret på GROQ-frågan ur datasetet med `groq-js`. Regeln får alltså ställa vilken fråga
den vill, bara den går genom `getClient(...).fetch(...)`. `groq-js` följer med paketet `sanity`.
Testet kräver Studios paket (`npm ci --prefix cms`).

Testerna jämför också texten vid fältet, eftersom Sanity gör ett undantag i en regel till ett fel på
samma fält. Texten står i contracts/innehallsmodell.md, *Vad bygget hämtar*.
"""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

CMS = Path(__file__).resolve().parents[2] / "cms"
NAMNET_FINNS = "Namnet finns redan hos en annan DJ. Välj ett annat namn."
FELEN_I_DOKUMENTET = """
import { readFileSync } from "node:fs";
import { validateDocument } from "@sanity/validation";
import { evaluate, parse } from "groq-js";
import { createSchema } from "sanity";
import { schemaTyper } from "./schemas/index.ts";

const { dokument, dataset } = JSON.parse(readFileSync(0, "utf-8"));
const fetch = async (fraga, params = {}) =>
  (await evaluate(parse(fraga, { params }), { dataset, params })).get();
const klient = {
  fetch,
  getDataUrl: (operation) => `/data/${operation}`,
  request: async () => ({}),
  observable: { fetch },
  withConfig: () => klient,
};
const { markers } = await validateDocument({
  document: dokument,
  schema: createSchema({ name: "unika", types: schemaTyper }),
  client: klient,
  getDocumentExists: async () => true,
  validateReferenceTypes: false,
});
const felen = markers.filter((markering) => markering.level === "error");
console.log(JSON.stringify(felen.map(({ path, message }) => ({ falt: path[0], text: message }))));
"""
"""Läser dokumentet och datasetet från standard in och skriver felen, med fältets namn och texten
som redigeraren ser."""

Dokument = dict[str, Any]


def _feltexterna(falt: str, dokument: Dokument, dataset: list[Dokument]) -> list[str]:
    """Texterna vid fältet när dokumentet prövas i ett dataset med de här dokumenten."""
    node = shutil.which("node")
    assert node is not None, "node saknas"
    assert (CMS / "node_modules").is_dir(), "cms/node_modules saknas: kör npm ci --prefix cms"
    korning = subprocess.run(
        [node, "--input-type=module", "--eval", FELEN_I_DOKUMENTET],
        cwd=CMS,
        input=json.dumps({"dokument": dokument, "dataset": dataset}),
        capture_output=True,
        text=True,
        check=False,
    )
    assert korning.returncode == 0, korning.stderr
    felen: list[dict[str, str]] = json.loads(korning.stdout.splitlines()[-1])
    return [fel["text"] for fel in felen if fel["falt"] == falt]


def _dj(id_: str, namn: str) -> Dokument:
    """En DJ med fälten som regeln om namnet behöver. Andra fält saknas och ger egna fel."""
    slug = {"_type": "slug", "current": id_.removeprefix("drafts.")}
    return {"_id": id_, "_type": "dj", "namn": namn, "slug": slug}


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize(
    ("publicerat", "nytt"),
    [
        pytest.param("DJ Ture", "DJ Ture", id="lika"),
        pytest.param("DJ Ture", "dj ture", id="gemener"),
        pytest.param("dj åke", "DJ ÅKE", id="versalt_a_med_ring"),
        pytest.param("DJ Ture", " DJ Ture ", id="blanksteg_i_det_nya"),
        pytest.param(" DJ Ture ", "DJ Ture", id="blanksteg_i_det_publicerade"),
    ],
)
def test_us4_s5_samma_namn_som_en_annan_dj_underkanns(publicerat: str, nytt: str) -> None:
    """`DJ Ture` och `dj ture` är samma namn (ägarens beslut 2026-12-30)."""
    utkast = _dj("drafts.dj-ny", nytt)

    texterna = _feltexterna("namn", utkast, [_dj("dj-ture", publicerat), utkast])

    assert texterna == [NAMNET_FINNS]


def test_ett_namn_som_ingen_annan_dj_har_godkanns() -> None:
    utkast = _dj("drafts.dj-ny", "DJ Ture")

    assert _feltexterna("namn", utkast, [_dj("dj-stig", "DJ Stig"), utkast]) == []


@pytest.mark.parametrize("provad", ["dj-ture", "drafts.dj-ture"], ids=["publicerad", "utkast"])
def test_utkastet_och_den_publicerade_versionen_krockar_inte(provad: str) -> None:
    dataset = [_dj("dj-ture", "DJ Ture"), _dj("drafts.dj-ture", "DJ Ture")]

    assert _feltexterna("namn", _dj(provad, "DJ Ture"), dataset) == []


def test_tva_tillvalstexter_for_samma_tillval_underkanns() -> None:
    """Regeln för tillvalstexterna är som förut (T412 ändrar bara DJ:ns namn). Utan den andra
    texten finns inget fel, så felet är krocken och inte ett undantag i regeln."""
    text = {"_id": "drafts.ny", "_type": "tillval_text", "tillval_id": "toppar"}

    assert _feltexterna("tillval_id", text, [{**text, "_id": "toppar"}, text])
    assert _feltexterna("tillval_id", text, [text]) == []
