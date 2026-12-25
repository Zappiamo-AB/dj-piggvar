"""Lighthouse CI mäter alla sidor i mobilprofilen och stoppar under 95 (T097, constitution IV,
research R15 och R57 punkt 3).

Varje sida ska nå minst 95 i Performance, Accessibility, Best Practices och SEO, mätt i CI.
DJ-sidorna beror på innehållet, så sidorna står inte i en fast lista i `lighthouserc.json`.
Lighthouse CI hittar i stället alla sidor i `dist/` (`staticDistDir`), och
`maxAutodiscoverUrls` 0 tar bort gränsen på fem sidor.

404-sidan mäts också, men bara i de tre första kategorierna, eftersom den har `noindex` med
avsikt (research R57 punkt 6). Testerna läser reglerna per sida så som Lighthouse CI gör,
antingen ur `assertions` eller ur `assertMatrix` med `matchingUrlPattern`.
"""

import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import pytest

ROT = Path(__file__).resolve().parents[2]
KONFIGURATIONEN = ROT / "lighthouserc.json"
CI = ROT / ".github" / "workflows" / "ci.yml"
KATEGORIERNA = ["performance", "accessibility", "best-practices", "seo"]
LAGSTA_POANG = 0.95
"""95 av 100 (constitution IV)."""


SIDAN_404 = "http://localhost:9000/404.html"
VANLIGA_SIDOR = [
    "http://localhost:9000/index.html",
    "http://localhost:9000/utrustning/index.html",
]
"""Adresserna så som Lighthouse CI ser dem när det serverar `dist/` (`finalUrl`)."""


def _ci() -> dict[str, Any]:
    konfiguration: dict[str, Any] = json.loads(KONFIGURATIONEN.read_text(encoding="utf-8"))
    return konfiguration["ci"]


def _insamlingen() -> dict[str, Any]:
    return dict(_ci()["collect"])


def _kontrollerna() -> dict[str, Any]:
    return dict(_ci()["assert"])


def _regelgrupperna() -> list[dict[str, Any]]:
    """Grupperna av regler så som Lighthouse CI läser dem: `assertMatrix` eller en enda grupp."""
    kontrollerna = _kontrollerna()
    return list(kontrollerna.get("assertMatrix", [kontrollerna]))


def _galler_for(grupp: dict[str, Any], adress: str) -> bool:
    """Lighthouse CI provar `matchingUrlPattern` som ett reguljärt uttryck mot adressen."""
    monster = grupp.get("matchingUrlPattern")
    return monster is None or re.search(monster, adress) is not None


def _regler_for(adress: str, kategori: str) -> list[Any]:
    """Alla regler för kategorin som gäller sidan, från varje grupp som matchar den."""
    nyckel = f"categories:{kategori}"
    grupper = [grupp for grupp in _regelgrupperna() if _galler_for(grupp, adress)]
    return [
        grupp["assertions"][nyckel] for grupp in grupper if nyckel in grupp.get("assertions", {})
    ]


def _stoppar_under_95(regel: Any) -> bool:
    niva, villkor = regel
    return bool(niva == "error" and villkor.get("minScore", 0) >= LAGSTA_POANG)


def _ar_avstangd(regel: Any) -> bool:
    niva = regel[0] if isinstance(regel, list) else regel
    return bool(niva == "off")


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


def test_lighthouse_mater_404_sidan() -> None:
    blockerade = _insamlingen().get("autodiscoverUrlBlocklist", [])
    if isinstance(blockerade, str):
        blockerade = [blockerade]

    assert "/404.html" not in [urlparse(adress).path for adress in blockerade]


def test_lighthouse_blandar_inte_assert_matrix_med_andra_regler() -> None:
    """Lighthouse CI vägrar köra när `assertMatrix` står ihop med `assertions` eller `preset`."""
    kontrollerna = _kontrollerna()

    if "assertMatrix" in kontrollerna:
        assert sorted(kontrollerna) == ["assertMatrix"]


@pytest.mark.parametrize("adress", VANLIGA_SIDOR)
@pytest.mark.parametrize("kategori", KATEGORIERNA)
def test_lighthouse_stoppar_under_95_i_kategorin(adress: str, kategori: str) -> None:
    regler = _regler_for(adress, kategori)

    assert regler != [], f"ingen regel för {kategori} på {adress}"
    assert all(_stoppar_under_95(regel) for regel in regler), regler


@pytest.mark.parametrize("kategori", ["performance", "accessibility", "best-practices"])
def test_lighthouse_stoppar_404_sidan_under_95_utom_i_seo(kategori: str) -> None:
    """404-sidan mäts i tre kategorier (research R57 punkt 6)."""
    regler = _regler_for(SIDAN_404, kategori)

    assert regler != [], f"ingen regel för {kategori} på 404-sidan"
    assert all(_stoppar_under_95(regel) for regel in regler), regler


def test_lighthouse_kraver_inte_seo_pa_404_sidan() -> None:
    """404-sidan har `noindex` med avsikt och får alltid 66 i SEO (research R57 punkt 6)."""
    regler = _regler_for(SIDAN_404, "seo")

    assert all(_ar_avstangd(regel) for regel in regler), regler


def test_ci_kor_lighthouse() -> None:
    rader = CI.read_text(encoding="utf-8").splitlines()

    assert [rad for rad in rader if "lhci" in rad or "make lighthouse" in rad] != []
