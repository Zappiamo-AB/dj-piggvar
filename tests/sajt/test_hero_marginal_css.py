"""Hero utan bild får ingen egen sidomarginal under 720 px (FR-054, SC-012, T302-T305)."""

import re
from pathlib import Path

ROT = Path(__file__).resolve().parents[2]
SAJT_CSS = ROT / "static" / "css" / "sajt.css"

SMAL_SKARM_BLOCK = re.compile(
    r"@media\s*\(\s*max-width\s*:\s*720px\s*\)\s*\{((?:[^{}]*\{[^}]*\})*)\s*\}"
)
REGEL = re.compile(r"([^{}]+)\{([^}]*)\}")
SIDOPADDING_NOLL = re.compile(
    r"padding-inline\s*:\s*0\s*(;|$)"
    r"|padding-left\s*:\s*0\s*(;|$)"
    r"|padding\s*:\s*[^;]*\b0\s*(;|$)"
)
HARDKODAD_PX = re.compile(r"padding[^;]*\b[1-9]\d*px")


def _regler_under_720_px() -> list[tuple[str, str]]:
    regler: list[tuple[str, str]] = []
    for block in SMAL_SKARM_BLOCK.findall(SAJT_CSS.read_text(encoding="utf-8")):
        regler.extend((sel.strip(), dekl) for sel, dekl in REGEL.findall(block))
    return regler


def _hero_regler(selektor_innehaller: str) -> list[tuple[str, str]]:
    return [
        (sel, dekl)
        for sel, dekl in _regler_under_720_px()
        if ".dp-hero" in sel and selektor_innehaller in sel
    ]


def test_fr054_hero_utan_bild_tar_bort_sidopadding_under_720_px() -> None:
    """Ägarens beslut 2026-12-21: rubriken linjerar med resten av innehållet i main."""
    regler = _hero_regler(":not(.sajt-hero--bild)")

    assert regler, (
        "media-regeln (max-width: 720px) saknar en regel för "
        ".sajt-hero:not(.sajt-hero--bild) .dp-hero"
    )
    assert any(SIDOPADDING_NOLL.search(dekl) for _, dekl in regler), (
        "regeln för hero utan bild behöver padding-inline: 0"
    )


def test_fr054_hero_marginalen_anvander_inga_hardkodade_avstand() -> None:
    regler = _hero_regler(":not(.sajt-hero--bild)")

    assert regler, "regeln för hero utan bild saknas under 720 px"
    assert not any(HARDKODAD_PX.search(dekl) for _, dekl in regler)


def test_fr054_hero_med_bild_behaller_dp_heros_marginaler() -> None:
    """Startsidans hero med bild går ut till skärmkanten och får ingen sådan regel."""
    regler_utan_uteslutning = [
        (sel, dekl)
        for sel, dekl in _hero_regler("")
        if ":not(.sajt-hero--bild)" not in sel and SIDOPADDING_NOLL.search(dekl)
    ]

    assert not regler_utan_uteslutning, (
        "en regel under 720 px tar bort sidopaddingen även för .sajt-hero--bild"
    )
