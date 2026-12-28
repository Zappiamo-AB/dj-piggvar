"""Bygget med en DJ utan foto bredvid DJ Stig (T391, US4-4).

US4-1 i T159 publicerar en test-DJ utan foto i testprojektet, så Om oss har då två DJ-kort.
Fixturen bygger från en kopia av ögonblicksbilden med en sådan DJ, lik den som
`DjITestmiljon.dokument()` i tests/sanity/test_us4_testmiljo.py skapar: Stigs dokument utan
foto, med ett eget namn, en egen adress och en egen kort presentation. Stigs kort har fotot och
ingen vinylplatshållare, och den andra DJ:ns kort visar designsystemets vinylplatshållare
(spec.md, kantfallet "En DJ saknar foto").
"""

import html
import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest
from sajtkatalog import djkorten, djkortet_med_fotot, som_text

from djpiggvar.ingangar.bygg import Skripten, kor_bygget

ROT = Path(__file__).resolve().parents[2]
INNEHALL = ROT / "tests" / "data" / "innehall"
STIG = next(
    dj
    for dj in json.loads((INNEHALL / "dj.json").read_text(encoding="utf-8"))
    if dj["slug"] == "stig"
)
DJ_UTAN_FOTO = {
    **{falt: varde for falt, varde in STIG.items() if falt != "foto"},
    "namn": "Test-DJ utan foto",
    "slug": "test-dj-utan-foto",
    "kort_presentation": {"sv": "Presentation av test-DJ:n utan foto."},
    "ordning": 98,
}


def _skriv_djarna(katalog: Path, djar: list[dict[str, Any]]) -> None:
    text = json.dumps(djar, ensure_ascii=False)
    (katalog / "dj.json").write_text(text, encoding="utf-8")


@pytest.fixture(scope="module")
def dist_med_dj_utan_foto(tmp_path_factory: pytest.TempPathFactory) -> Path:
    katalog = tmp_path_factory.mktemp("innehall")
    shutil.copytree(INNEHALL, katalog, dirs_exist_ok=True)
    _skriv_djarna(katalog, [STIG, DJ_UTAN_FOTO])
    utkatalog = tmp_path_factory.mktemp("dist")
    kor_bygget(
        utkatalog=utkatalog,
        innehall_katalog=katalog,
        foretag_fil=ROT / "tests" / "data" / "foretag.toml",
        skripten=Skripten(kompilera_js=False),
    )
    return utkatalog


def _om_oss(dist: Path) -> str:
    """Om oss `<main>`, avkodad med `html.unescape` som i de andra sajttesterna."""
    sidan = html.unescape((dist / "om-oss" / "index.html").read_text(encoding="utf-8"))
    traff = re.search(r"<main\b.*?</main>", sidan, re.DOTALL)
    assert traff, "Om oss har ingen <main>"
    return traff.group(0)


def _kortet_med_namnet(markup: str, namn: str) -> str:
    korten = [kort for kort in djkorten(markup) if namn in som_text(kort)]
    assert len(korten) == 1, f"hittade {len(korten)} DJ-kort med namnet {namn!r}"
    return korten[0]


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_stigs_kort_har_ingen_vinylplatshallare_bredvid_dj_utan_foto(
    dist_med_dj_utan_foto: Path,
) -> None:
    stigs_kort = djkortet_med_fotot(_om_oss(dist_med_dj_utan_foto), STIG["foto"]["alt"]["sv"])

    assert "dp-vinyl" not in stigs_kort


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_kortet_for_dj_utan_foto_visar_vinylplatshallaren(
    dist_med_dj_utan_foto: Path,
) -> None:
    kortet = _kortet_med_namnet(_om_oss(dist_med_dj_utan_foto), DJ_UTAN_FOTO["namn"])

    assert "dp-vinyl" in kortet
    assert "<img" not in kortet
