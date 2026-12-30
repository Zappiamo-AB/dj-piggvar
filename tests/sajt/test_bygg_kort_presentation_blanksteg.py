"""Bygget när en DJ:s kort presentation har blanksteg runt texten (T370, förgranskningen av #212).

`DjProfil` prövar längden på kort presentation efter att blankstegen runt texten är borttagna,
så 155 tecken med en radbrytning efter är en giltig profil. DJ-sidans meta-beskrivning får då
ändå inte bli längre än 155 tecken (`tests/sajt/test_grund.py`), och texten publiceras utan
blankstegen runt i Om oss JSON-LD och i `llms.txt`.
"""

import html
import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.ingangar.bygg import Skripten, kor_bygget
from djpiggvar.ingangar.sokvagar import BAS_URL

ROT = Path(__file__).resolve().parents[2]
INNEHALL = ROT / "tests" / "data" / "innehall"
DJ_SIDAN = Path("dj") / "stig" / "index.html"
DJ_ADRESS = "/dj/stig/"
JSON_LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.DOTALL)

KARNA = (
    "Göteborgsbaserad DJ som fyller dansgolvet hela natten med en träffsäker blandning av "
    "klassisk house, igenkännbar pop och de största partydängorna för alla."
)
"""Kort presentation på exakt 155 tecken, utan blanksteg först eller sist."""
MED_BLANKSTEG = f"  \n{KARNA}\n"
"""Samma text med blanksteg och radbrytningar runt, som en redaktör kan klistra in."""

assert len(KARNA) == 155


@pytest.fixture(scope="module")
def dist_med_blanksteg(tmp_path_factory: pytest.TempPathFactory) -> Path:
    katalog = tmp_path_factory.mktemp("innehall")
    shutil.copytree(INNEHALL, katalog, dirs_exist_ok=True)
    djar = json.loads((katalog / "dj.json").read_text(encoding="utf-8"))
    djar[0]["kort_presentation"] = {"sv": MED_BLANKSTEG}
    (katalog / "dj.json").write_text(json.dumps(djar, ensure_ascii=False), encoding="utf-8")
    utkatalog = tmp_path_factory.mktemp("dist")
    kor_bygget(
        utkatalog=utkatalog,
        innehall_katalog=katalog,
        foretag_fil=ROT / "tests" / "data" / "foretag.toml",
        skripten=Skripten(kompilera_js=False),
    )
    return utkatalog


def _meta_varde(markup: str, attribut: str) -> str:
    """Innehållet i `<meta>` med `attribut`, till exempel `name="description"`."""
    traff = re.search(rf'<meta {attribut} content="([^"]*)"', markup)
    assert traff, f"sidan har ingen <meta {attribut}>"
    return html.unescape(traff.group(1))


def _objekten(markup: str) -> list[dict[str, Any]]:
    """Objekten i sidans JSON-LD-block, också de i ett blocks `@graph`."""
    objekten = []
    for text in JSON_LD.findall(markup):
        block = json.loads(text)
        objekten.extend(block.get("@graph", [block]))
    return objekten


def _djarna_pa_om_oss(dist: Path) -> list[dict[str, Any]]:
    """DJ:arna som `Person` i `mainEntity` på Om oss `AboutPage`."""
    markup = (dist / "om-oss" / "index.html").read_text(encoding="utf-8")
    sidor = [o for o in _objekten(markup) if o.get("@type") == "AboutPage"]
    assert len(sidor) == 1, f"hittade {len(sidor)} AboutPage"
    return sidor[0]["mainEntity"]


@pytest.mark.parametrize("attribut", ['name="description"', 'property="og:description"'])
def test_dj_sidans_beskrivning_ar_hogst_155_tecken_med_blanksteg_runt(
    dist_med_blanksteg: Path, attribut: str
) -> None:
    markup = (dist_med_blanksteg / DJ_SIDAN).read_text(encoding="utf-8")

    beskrivning = _meta_varde(markup, attribut)

    assert len(beskrivning) <= 155, repr(beskrivning)
    assert beskrivning == KARNA


def test_om_oss_publicerar_kort_presentation_utan_blanksteg_runt(
    dist_med_blanksteg: Path,
) -> None:
    (stig,) = _djarna_pa_om_oss(dist_med_blanksteg)

    assert stig["description"] == KARNA


def test_llms_txt_publicerar_kort_presentation_utan_blanksteg_runt(
    dist_med_blanksteg: Path,
) -> None:
    llms = (dist_med_blanksteg / "llms.txt").read_text(encoding="utf-8")

    assert f"]({BAS_URL}{DJ_ADRESS}): {KARNA} " in llms
