"""Svarstiden och F-skatten i ögonblicksbildens redaktionella text (T339, FR-049, research R26).

Svarstiden och F-skatten skrivs inte som fri text i frågor, svar, sidor och eventtyper, utan som
platshållarna `{kontakt:svarstid}` och `{foretag:f_skatt}`, så att de kommer från språkfilen och
företagsuppgifterna och inte blir inaktuella (contracts/innehallsmodell.md, avsnittet `fraga`).
"""

import json
import re
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
INNEHALL = ROT / "tests" / "data" / "innehall"
FILER = ["fraga.json", "sida.json", "eventtyp.json"]

# Ett intervall av dagar, till exempel "1–3 dagar" eller "1-3 dagar".
SVARSTID_I_FRI_TEXT = re.compile(r"\d\s*[–-]\s*\d+\s*dagar", re.IGNORECASE)
F_SKATT_I_FRI_TEXT = re.compile(r"F-skatt", re.IGNORECASE)


def _texter(varde: object) -> list[str]:
    """Varje text i ett JSON-dokument, på vilken nivå den än står."""
    if isinstance(varde, str):
        return [varde]
    if isinstance(varde, dict):
        return _texter(list(varde.values()))
    if isinstance(varde, list):
        return [text for del_ in varde for text in _texter(del_)]
    return []


def _texter_i_filen(filnamn: str) -> list[str]:
    return _texter(json.loads((INNEHALL / filnamn).read_text(encoding="utf-8")))


@pytest.mark.parametrize("filnamn", FILER)
@pytest.mark.parametrize(
    "monster",
    [SVARSTID_I_FRI_TEXT, F_SKATT_I_FRI_TEXT],
    ids=["svarstid", "f_skatt"],
)
def test_svarstid_och_f_skatt_star_inte_som_fri_text(filnamn: str, monster: re.Pattern) -> None:
    traffar = [text for text in _texter_i_filen(filnamn) if monster.search(text)]

    assert traffar == [], "använd {kontakt:svarstid} eller {foretag:f_skatt}"


@pytest.mark.parametrize(
    ("filnamn", "platshallare"),
    [
        ("fraga.json", "{kontakt:svarstid}"),
        ("fraga.json", "{foretag:f_skatt}"),
        ("sida.json", "{foretag:f_skatt}"),
        ("eventtyp.json", "{kontakt:svarstid}"),
    ],
)
def test_ogonblicksbilden_anvander_platshallarna(filnamn: str, platshallare: str) -> None:
    """Frågan om svarstid, svaret om betalning, Om oss och eventtyperna (T339)."""
    assert [text for text in _texter_i_filen(filnamn) if platshallare in text] != []
