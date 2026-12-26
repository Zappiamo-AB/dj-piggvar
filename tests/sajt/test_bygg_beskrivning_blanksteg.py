"""Bygget när en sidas beskrivning har blanksteg runt texten (T374, contracts/innehallsmodell.md,
*Gemensamt*).

Sidans `beskrivning` får ha 50–155 tecken och blir meta-beskrivning, som får ha högst 155
(`tests/sajt/test_grund.py`). Längden prövas på texten utan blankstegen runt, och det är den
texten som publiceras, så 155 tecken med radbrytningar runt ger en meta-beskrivning på 155.
"""

import html
import json
import re
import shutil
from pathlib import Path

import pytest

from djpiggvar.ingangar.bygg import Skripten, kor_bygget

ROT = Path(__file__).resolve().parents[2]
INNEHALL = ROT / "tests" / "data" / "innehall"

KARNA = (
    "DJ till bröllop, företagsfest och födelsedag i Linköping, Östergötland och Göteborg. "
    "Se priset direkt i prisräknaren och skicka en förfrågan, så svarar vi."
)
"""En beskrivning på exakt 155 tecken, utan blanksteg först eller sist."""
MED_BLANKSTEG = f"\n  {KARNA}  \n"

assert len(KARNA) == 155


@pytest.fixture(scope="module")
def startsidan(tmp_path_factory: pytest.TempPathFactory) -> str:
    """Startsidan, byggd med blanksteg runt sidans beskrivning."""
    katalog = tmp_path_factory.mktemp("innehall")
    shutil.copytree(INNEHALL, katalog, dirs_exist_ok=True)
    sidor = json.loads((katalog / "sida.json").read_text(encoding="utf-8"))
    start = next(sida for sida in sidor if sida["id"] == "start")
    start["beskrivning"] = {"sv": MED_BLANKSTEG}
    (katalog / "sida.json").write_text(json.dumps(sidor, ensure_ascii=False), encoding="utf-8")
    utkatalog = tmp_path_factory.mktemp("dist")
    kor_bygget(
        utkatalog=utkatalog,
        innehall_katalog=katalog,
        foretag_fil=ROT / "tests" / "data" / "foretag.toml",
        skripten=Skripten(kompilera_js=False),
    )
    return (utkatalog / "index.html").read_text(encoding="utf-8")


def _meta_varde(markup: str, attribut: str) -> str:
    """Innehållet i `<meta>` med `attribut`, till exempel `name="description"`."""
    traff = re.search(rf'<meta {attribut} content="([^"]*)"', markup)
    assert traff, f"sidan har ingen <meta {attribut}>"
    return html.unescape(traff.group(1))


@pytest.mark.parametrize("attribut", ['name="description"', 'property="og:description"'])
def test_sidans_beskrivning_publiceras_utan_blanksteg_runt(startsidan: str, attribut: str) -> None:
    beskrivning = _meta_varde(startsidan, attribut)

    assert len(beskrivning) <= 155, repr(beskrivning)
    assert beskrivning == KARNA
