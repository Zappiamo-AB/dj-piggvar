"""DJ-sidans sociala länkar (T103, T112, agentgranskningen av PR #209).

US4-4: en publicerad DJ ger en DJ-sida. Har DJ:n sociala länkar visas de i `.dp-links`
(designsystemets DJProfile), och personen i JSON-LD har dem i `sameAs` (research R12). En
länk som bryter mot reglerna i contracts/innehallsmodell.md (*Social länk*) stoppar bygget
(FR-029).

DJ Stig i ögonblicksbilden saknar länkar, så testerna bygger från en kopia av
ögonblicksbilden där Stig har fått en länk.
"""

import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.ingangar.bygg import Skripten, kor_bygget
from djpiggvar.innehall import FelIInnehall

ROT = Path(__file__).resolve().parents[2]
INNEHALL = ROT / "tests" / "data" / "innehall"
DJ_SIDAN = Path("dj") / "stig" / "index.html"
LANK = {"tjanst": "soundcloud", "url": "https://soundcloud.com/djstig"}
JSON_LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.DOTALL)


def _bygg_med_lankar(katalog: Path, lankar: list[dict[str, str]]) -> Path:
    """Bygger sajten från en kopia av ögonblicksbilden där Stig har `lankar`."""
    innehall = katalog / "innehall"
    shutil.copytree(INNEHALL, innehall)
    fil = innehall / "dj.json"
    (stig,) = json.loads(fil.read_text(encoding="utf-8"))
    fil.write_text(json.dumps([{**stig, "sociala_lankar": lankar}]), encoding="utf-8")
    kor_bygget(
        utkatalog=katalog / "dist",
        innehall_katalog=innehall,
        foretag_fil=ROT / "tests" / "data" / "foretag.toml",
        skripten=Skripten(kompilera_js=False),
    )
    return katalog / "dist"


@pytest.fixture(scope="module")
def dj_sidan(tmp_path_factory: pytest.TempPathFactory) -> str:
    dist = _bygg_med_lankar(tmp_path_factory.mktemp("sociala_lankar"), [LANK])
    return (dist / DJ_SIDAN).read_text(encoding="utf-8")


def _lankarna_i_listan(markup: str) -> list[str]:
    """Adresserna i DJ-sidans `.dp-links`."""
    lista = re.search(r'<ul class="[^"]*\bdp-links\b[^"]*"[^>]*>(.*?)</ul>', markup, re.DOTALL)
    assert lista, "DJ-sidan har ingen .dp-links"
    return re.findall(r'<a\b[^>]*\bhref="([^"]*)"', lista.group(1))


def _personen(markup: str) -> dict[str, Any]:
    """`mainEntity` i DJ-sidans `ProfilePage`, som ligger i blockens `@graph`."""
    objekten: list[dict[str, Any]] = []
    for text in JSON_LD.findall(markup):
        objekten.extend(json.loads(text).get("@graph", []))
    profilsidor = [objekt for objekt in objekten if objekt.get("@type") == "ProfilePage"]
    assert len(profilsidor) == 1, f"hittade {len(profilsidor)} ProfilePage"
    return dict(profilsidor[0].get("mainEntity", {}))


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_dj_sidan_visar_den_sociala_lanken(dj_sidan: str) -> None:
    assert _lankarna_i_listan(dj_sidan) == [LANK["url"]]


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_personen_har_den_sociala_lanken_i_same_as(dj_sidan: str) -> None:
    assert _personen(dj_sidan).get("sameAs") == [LANK["url"]]


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_felaktig_social_lank_stoppar_bygget(tmp_path: Path) -> None:
    """En länk med `javascript:` kommer aldrig ut på sajten (FR-029)."""
    with pytest.raises(FelIInnehall):
        _bygg_med_lankar(tmp_path, [{"tjanst": "annan", "url": "javascript:alert(1)"}])
