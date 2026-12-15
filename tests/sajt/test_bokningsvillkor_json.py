"""Bygget skriver `/bokningsvillkor.json` med datumet villkoren gäller från (T244, FR-048)."""

import json
from pathlib import Path


def test_fr_048_bygget_skriver_bokningsvillkor_json_fran_cms_dokumentet(dist: Path) -> None:
    fil = dist / "bokningsvillkor.json"

    assert json.loads(fil.read_text(encoding="utf-8")) == {"galler_fran": "2026-11-02"}
