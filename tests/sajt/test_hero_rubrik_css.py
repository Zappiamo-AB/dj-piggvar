"""Hero-rubriken i designsystemets CSS bryter långa ord (FR-054, SC-012, T166)."""

import re
from pathlib import Path

ROT = Path(__file__).resolve().parents[2]
BUNDLE = ROT / "design-system" / "components" / "bundle.css"

RUBRIKENS_REGEL = re.compile(r"\.dp-hero__title\s*\{([^}]*)\}")
BRYTER_LANGA_ORD = re.compile(
    r"overflow-wrap\s*:\s*(anywhere|break-word)\b|word-break\s*:\s*break-word\b"
)


def _rubrikens_deklarationer() -> list[str]:
    css = BUNDLE.read_text(encoding="utf-8")
    return RUBRIKENS_REGEL.findall(css)


def test_fr054_hero_rubriken_far_brytas_mitt_i_ett_ord_nar_det_inte_ryms() -> None:
    """Ett långt ord i en rubrik från CMS:et får inte skjuta rubriken utanför en skärm på 320 px."""
    deklarationer = _rubrikens_deklarationer()

    assert deklarationer, "regeln för .dp-hero__title saknas i bundle.css"
    assert any(BRYTER_LANGA_ORD.search(d) for d in deklarationer), (
        "regeln för .dp-hero__title behöver overflow-wrap: anywhere (eller break-word)"
    )
