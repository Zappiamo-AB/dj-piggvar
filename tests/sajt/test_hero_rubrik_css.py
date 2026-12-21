"""Hero-rubriken i designsystemets CSS bryter långa ord utan avstavning (FR-054, SC-012,
T302–T305)."""

import re
from pathlib import Path

ROT = Path(__file__).resolve().parents[2]
BUNDLE = ROT / "design-system" / "components" / "bundle.css"

RUBRIKENS_REGEL = re.compile(r"\.dp-hero__title\s*\{([^}]*)\}")
SMAL_SKARM_REGEL = re.compile(
    r"@media\s*\(\s*max-width\s*:\s*720px\s*\)\s*\{\s*\.dp-hero__title\s*\{([^}]*)\}"
)
BRYTER_LANGA_ORD = re.compile(
    r"overflow-wrap\s*:\s*(anywhere|break-word)\b|word-break\s*:\s*break-word\b"
)
AVSTAVAR = re.compile(r"hyphens\s*:\s*(?!none\b|manual\b)\w+")
MAX_BREDD_12CH = re.compile(r"max-width\s*:[^;]*\b12ch\b")
MAX_BREDD_HELA = re.compile(r"max-width\s*:\s*(100%|none)\s*(;|$)")


def _css() -> str:
    return BUNDLE.read_text(encoding="utf-8")


def _rubrikens_deklarationer() -> list[str]:
    return RUBRIKENS_REGEL.findall(_css())


def _smal_skarm_deklarationer() -> list[str]:
    return SMAL_SKARM_REGEL.findall(_css())


def test_fr054_hero_rubriken_avstavas_inte() -> None:
    """Ägarens beslut 2026-12-21: ingen avstavning, varken med eller utan prefix."""
    deklarationer = _rubrikens_deklarationer()

    assert deklarationer, "regeln för .dp-hero__title saknas i bundle.css"
    assert not any(AVSTAVAR.search(d) for d in deklarationer), (
        "regeln för .dp-hero__title får inte ha hyphens: auto eller -webkit-hyphens: auto"
    )


def test_fr054_hero_rubriken_far_brytas_mitt_i_ett_ord_nar_det_inte_ryms() -> None:
    """Ett långt ord i en rubrik från CMS:et får inte skjuta rubriken utanför en skärm på 320 px."""
    deklarationer = _rubrikens_deklarationer()

    assert deklarationer, "regeln för .dp-hero__title saknas i bundle.css"
    assert any(BRYTER_LANGA_ORD.search(d) for d in deklarationer), (
        "regeln för .dp-hero__title behöver overflow-wrap: anywhere (eller break-word)"
    )


def test_fr054_hero_rubriken_har_inte_12ch_som_grans_under_720_px() -> None:
    """Ägarens beslut 2026-12-21: rubriken använder hela bredden på smala skärmar."""
    deklarationer = _smal_skarm_deklarationer()

    assert deklarationer, "media-regeln (max-width: 720px) för .dp-hero__title saknas"
    assert not any(MAX_BREDD_12CH.search(d) for d in deklarationer)
    assert any(MAX_BREDD_HELA.search(d) for d in deklarationer), (
        "media-regeln behöver max-width: 100% (eller none) som ersätter 12ch"
    )


def test_fr054_hero_rubriken_behaller_12ch_pa_bredare_skarmar() -> None:
    """Gränsen 12ch gäller kvar i den vanliga regeln."""
    deklarationer = _rubrikens_deklarationer()

    assert any(MAX_BREDD_12CH.search(d) for d in deklarationer), (
        "regeln för .dp-hero__title behåller max-width med 12ch"
    )
