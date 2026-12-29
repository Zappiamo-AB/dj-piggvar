"""Sidfotens länkar till områdessidorna (T351): länktexten kommer från områdets rubrik i
CMS:et eller från content/sv/ui.toml (CLAUDE.md regel 5). Områdets rubrik läses ur innehållet som
sajten byggdes med (`sajtkatalog.py`, T383 (a))."""

import os
import re
import tomllib
from pathlib import Path
from typing import Any

import pytest
from platshallarna import ifylld
from sajtkatalog import las_innehallet, som_text

ROT = Path(__file__).resolve().parents[2]
SIDFOTENS_MALL = ROT / "templates" / "delar" / "sidfot.html.j2"
UI = tomllib.loads((ROT / "content" / "sv" / "ui.toml").read_text(encoding="utf-8"))
STARTSIDAN = "index.html"
OMRADEN = {
    "linkoping-och-ostergotland": "/dj-linkoping-och-ostergotland/",
    "goteborgsregionen": "/dj-goteborg/",
}
"""Områdets id i CMS:et (contracts/innehallsmodell.md, `omrade`) och adressen i
contracts/sajt.md (FR-046, research R54 punkt 10)."""


def _omradets_rubrik(omrade: str) -> str:
    rubriker = {d["id"]: d["rubrik"]["sv"] for d in las_innehallet(os.environ, "omrade")}
    return som_text(ifylld(rubriker[omrade]))


def _sprakfilens_texter(tabell: dict[str, Any]) -> set[str]:
    """Varje text i content/sv/ui.toml, också i undertabellerna."""
    texter = {varde for varde in tabell.values() if isinstance(varde, str)}
    undertabeller = [varde for varde in tabell.values() if isinstance(varde, dict)]
    return texter.union(*(_sprakfilens_texter(under) for under in undertabeller))


def _sidfot(sida: str) -> str:
    traff = re.search(r"<footer\b.*?</footer>", sida, re.DOTALL)
    assert traff, "sidan saknar <footer>"
    return traff.group(0)


def _lanktexter(sida: str, adress: str) -> list[str]:
    """Texten i varje länk på sidan som går till adressen, utan taggar och extra mellanslag."""
    lankar = re.findall(rf'<a href="{re.escape(adress)}"[^>]*>(.*?)</a>', sida, re.DOTALL)
    return [som_text(lank) for lank in lankar]


@pytest.mark.parametrize("omrade", OMRADEN)
def test_sidfotens_lank_till_omradessidan_star_inte_som_fri_text_i_mallen(omrade: str) -> None:
    """T351, CLAUDE.md regel 5: länktexten kommer från områdets rubrik eller från ui.toml.
    Mallen används också av sidor som renderas utanför bygget, så det är mallen som prövas."""
    assert _omradets_rubrik(omrade) not in SIDFOTENS_MALL.read_text(encoding="utf-8")


@pytest.mark.parametrize("omrade", OMRADEN)
def test_sidfotens_lank_till_omradessidan_har_text_fran_kallan(
    omrade: str, html_sidor: dict[str, str]
) -> None:
    """T351: texten är områdets rubrik i CMS:et eller en text i content/sv/ui.toml."""
    kallans_texter = {_omradets_rubrik(omrade)} | _sprakfilens_texter(UI)
    lanktexter = _lanktexter(_sidfot(html_sidor[STARTSIDAN]), OMRADEN[omrade])

    assert lanktexter, f"sidfoten länkar inte till {OMRADEN[omrade]}"
    assert [text for text in lanktexter if text not in kallans_texter] == []
