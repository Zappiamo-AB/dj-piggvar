"""Bygget när ingen DJ är publicerad (T372, contracts/sajt.md).

`llms.txt` har då inget avsnitt med DJ:ar, och Om oss har ingen `mainEntity` i JSON-LD, som
mallen för Om oss redan utelämnar avsnittet med DJ:arna.
"""

import json
import re
import shutil
import tomllib
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.ingangar.bygg import Skripten, kor_bygget

ROT = Path(__file__).resolve().parents[2]
INNEHALL = ROT / "tests" / "data" / "innehall"
UI = tomllib.loads((ROT / "content" / "sv" / "ui.toml").read_text(encoding="utf-8"))
JSON_LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.DOTALL)


@pytest.fixture(scope="module")
def dist_utan_djar(tmp_path_factory: pytest.TempPathFactory) -> Path:
    katalog = tmp_path_factory.mktemp("innehall")
    shutil.copytree(INNEHALL, katalog, dirs_exist_ok=True)
    (katalog / "dj.json").write_text("[]", encoding="utf-8")
    utkatalog = tmp_path_factory.mktemp("dist")
    kor_bygget(
        utkatalog=utkatalog,
        innehall_katalog=katalog,
        foretag_fil=ROT / "tests" / "data" / "foretag.toml",
        skripten=Skripten(kompilera_js=False),
    )
    return utkatalog


def _objekten(html: str) -> list[dict[str, Any]]:
    """Objekten i sidans JSON-LD-block, också de i ett blocks `@graph`."""
    objekten = []
    for text in JSON_LD.findall(html):
        block = json.loads(text)
        objekten.extend(block.get("@graph", [block]))
    return objekten


def _om_oss_sidan(dist: Path) -> dict[str, Any]:
    """Objektet av typen `AboutPage` i Om oss JSON-LD."""
    html = (dist / "om-oss" / "index.html").read_text(encoding="utf-8")
    objekt = [o for o in _objekten(html) if o.get("@type") == "AboutPage"]
    assert len(objekt) == 1, f"hittade {len(objekt)} AboutPage"
    return objekt[0]


def test_llms_txt_har_ingen_rubrik_for_djar_utan_djar(dist_utan_djar: Path) -> None:
    rader = (dist_utan_djar / "llms.txt").read_text(encoding="utf-8").splitlines()

    assert f"## {UI['llms']['sidor']}" in rader
    assert f"## {UI['llms']['djar']}" not in rader


def test_om_oss_har_ingen_main_entity_utan_djar(dist_utan_djar: Path) -> None:
    assert "mainEntity" not in _om_oss_sidan(dist_utan_djar)
