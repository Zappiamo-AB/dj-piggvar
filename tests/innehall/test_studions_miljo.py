"""Studio visar vilken miljö den redigerar (T461, research R31, *Ändring 2027-01-02*).

Med produktionens projekt-id heter Studio "DJ Piggvar" och ser ut som förut. Med alla andra
projekt-id, också ett tomt, heter den "DJ Piggvar (TEST)" och har en egen ikon i en avvikande färg.

Testet läser in `cms/sanity.config.ts` med Node.js, som kör TypeScript, och prövar arbetsytan som
Studio får. Ikonen ritas till HTML med React, på samma sätt som Studio gör: den är en komponent
eller ett färdigt element. Kräver Studios paket (`npm ci --prefix cms`).
"""

import json
import os
import re
import shutil
import subprocess
from functools import cache
from pathlib import Path
from typing import Any

import pytest

CMS = Path(__file__).resolve().parents[2] / "cms"
VARIABELN = "SANITY_STUDIO_PROJEKT_ID"
PRODUKTIONEN = "f43iy1ga"
TESTET = "7r3tatui"
LAS_ARBETSYTAN = """
import { createElement, isValidElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

const { default: arbetsytan } = await import("./sanity.config.ts");
const { name, title, projectId, icon } = arbetsytan;
const rita = () => renderToStaticMarkup(isValidElement(icon) ? icon : createElement(icon));
console.log(JSON.stringify({ name, title, projectId, ikon: icon ? rita() : null }));
"""
EN_EGEN_FARG = re.compile(
    r"""\b(?:fill|stroke|color|background(?:-color)?)(?:="|:\s*)"""
    r"""(?!none|currentcolor|inherit|transparent)[^\s";]""",
    re.IGNORECASE,
)
"""En färg som ikonen själv anger, i ett attribut eller i `style`, och inte ärver av Studio."""

INTE_PRODUKTIONEN = [
    pytest.param(TESTET, id="testet"),
    pytest.param("abc123xy", id="okant"),
    pytest.param("", id="tomt"),
    pytest.param(None, id="saknas"),
]


@cache
def _arbetsytan(projekt_id: str | None) -> dict[str, Any]:
    """Arbetsytan som Studio får med projekt-id:t i miljövariabeln. `None` är ingen variabel.

    Node startar en gång per projekt-id, och testerna delar svaret.
    """
    node = shutil.which("node")
    assert node is not None, "node saknas"
    assert (CMS / "node_modules").is_dir(), "cms/node_modules saknas: kör npm ci --prefix cms"
    miljo = {namn: varde for namn, varde in os.environ.items() if namn != VARIABELN}
    variabeln = {} if projekt_id is None else {VARIABELN: projekt_id}
    korning = subprocess.run(
        [node, "--input-type=module", "--eval", LAS_ARBETSYTAN],
        cwd=CMS,
        env={**miljo, **variabeln},
        capture_output=True,
        text=True,
        check=False,
    )
    assert korning.returncode == 0, korning.stderr
    arbetsytan: dict[str, Any] = json.loads(korning.stdout.splitlines()[-1])
    return arbetsytan


def test_produktionens_studio_heter_dj_piggvar_och_har_ingen_egen_ikon() -> None:
    assert _arbetsytan(PRODUKTIONEN) == {
        "name": "djpiggvar",
        "title": "DJ Piggvar",
        "projectId": PRODUKTIONEN,
        "ikon": None,
    }


@pytest.mark.parametrize("projekt_id", INTE_PRODUKTIONEN)
def test_en_studio_utanfor_produktionen_heter_test(projekt_id: str | None) -> None:
    assert _arbetsytan(projekt_id)["title"] == "DJ Piggvar (TEST)"


@pytest.mark.parametrize("projekt_id", INTE_PRODUKTIONEN)
def test_en_studio_utanfor_produktionen_har_en_egen_ikon_i_farg(projekt_id: str | None) -> None:
    ikon = _arbetsytan(projekt_id)["ikon"]

    assert ikon is not None, "Studio har ingen egen ikon"
    assert EN_EGEN_FARG.search(ikon), ikon


@pytest.mark.parametrize("projekt_id", INTE_PRODUKTIONEN)
def test_arbetsytans_namn_ar_detsamma_utanfor_produktionen(projekt_id: str | None) -> None:
    """Namnet ingår i adresserna till dokumenten."""
    assert _arbetsytan(projekt_id)["name"] == "djpiggvar"
