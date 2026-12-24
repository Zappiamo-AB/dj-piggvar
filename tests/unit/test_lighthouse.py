"""Lighthouse CI mäter alla sidor i mobilprofilen och stoppar under 95 (T097, constitution IV,
research R15 och R57 punkt 3).

Varje sida ska nå minst 95 i Performance, Accessibility, Best Practices och SEO, mätt i CI.
DJ-sidorna beror på innehållet, så sidorna står inte i en fast lista i `lighthouserc.json`.
Lighthouse CI hittar i stället alla sidor i `dist/` (`staticDistDir`), och
`maxAutodiscoverUrls` 0 tar bort gränsen på fem sidor.
"""

import json
from pathlib import Path
from typing import Any

import pytest

ROT = Path(__file__).resolve().parents[2]
KONFIGURATIONEN = ROT / "lighthouserc.json"
CI = ROT / ".github" / "workflows" / "ci.yml"
KATEGORIERNA = ["performance", "accessibility", "best-practices", "seo"]
LAGSTA_POANG = 0.95
"""95 av 100 (constitution IV)."""


def _ci() -> dict[str, Any]:
    konfiguration: dict[str, Any] = json.loads(KONFIGURATIONEN.read_text(encoding="utf-8"))
    return konfiguration["ci"]


def _insamlingen() -> dict[str, Any]:
    return dict(_ci()["collect"])


def test_lighthouse_mater_sidorna_i_dist() -> None:
    katalog = _insamlingen().get("staticDistDir")

    assert katalog is not None, "collect.staticDistDir saknas"
    assert (ROT / katalog).resolve() == ROT / "dist"


def test_lighthouse_mater_alla_sidor_och_inte_en_fast_lista() -> None:
    insamlingen = _insamlingen()

    assert "url" not in insamlingen, "en fast lista missar DJ-sidorna, som beror på innehållet"
    assert insamlingen.get("maxAutodiscoverUrls") == 0


def test_lighthouse_mater_i_mobilprofilen() -> None:
    installningar = _insamlingen().get("settings", {})

    assert installningar.get("formFactor") == "mobile"
    assert installningar.get("preset") != "desktop"


@pytest.mark.parametrize("kategori", KATEGORIERNA)
def test_lighthouse_stoppar_under_95_i_kategorin(kategori: str) -> None:
    regeln = _ci()["assert"]["assertions"].get(f"categories:{kategori}")

    assert regeln is not None, f"ingen regel för {kategori}"
    niva, villkor = regeln
    assert niva == "error"
    assert villkor["minScore"] >= LAGSTA_POANG


def test_ci_kor_lighthouse() -> None:
    rader = CI.read_text(encoding="utf-8").splitlines()

    assert [rad for rad in rader if "lhci" in rad or "make lighthouse" in rad] != []
