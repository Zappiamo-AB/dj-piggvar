"""Rik text i sidornas sektioner på den byggda sidan (contracts/innehallsmodell.md, *sida* och
*Begränsad rik text*, ägarens beslut i PR #213: "Stöd rik text i bygget").

Sektionens text är begränsad rik text: stycken, fetstil, länkar och punktlistor. I
ögonblicksbilden skrivs den som HTML i sektionens stycken, som de andra rika texterna, och på
sidan ska markeringen stå kvar som HTML, inte som text och inte som lösa stycken. Testet bygger
från en kopia av ögonblicksbilden där Om oss har en sådan sektion.
"""

import json
import re
import shutil
from pathlib import Path

import pytest

from djpiggvar.ingangar.bygg import Skripten, kor_bygget

ROT = Path(__file__).resolve().parents[2]
INNEHALL = ROT / "tests" / "data" / "innehall"
SIDAN = "om-oss"
RUBRIK = "Så spelar vi"
RIK_TEXT = (
    '<p>Vi spelar <strong>hela kvällen</strong>. Se priset på <a href="/pris-och-boka/">'
    "Pris och boka</a>.</p><ul><li>Bröllop</li><li>Företagsfest</li></ul>"
)
SEKTION = {"rubrik": {"sv": RUBRIK}, "stycken": [{"sv": RIK_TEXT}]}
SEKTIONEN_PA_SIDAN = re.compile(r"<section\b[^>]*>(?:(?!</section>).)*?</section>", re.DOTALL)


def _med_sektionen(katalog: Path) -> None:
    """Ger Om oss i ögonblicksbilden i `katalog` sektionen med rik text."""
    fil = katalog / "sida.json"
    sidor = json.loads(fil.read_text(encoding="utf-8"))
    for sida in sidor:
        if sida["id"] == SIDAN:
            sida["sektioner"] = [SEKTION]
    fil.write_text(json.dumps(sidor, ensure_ascii=False), encoding="utf-8")


@pytest.fixture(scope="module")
def sektionens_html(tmp_path_factory: pytest.TempPathFactory) -> str:
    katalog = tmp_path_factory.mktemp("innehall")
    shutil.copytree(INNEHALL, katalog, dirs_exist_ok=True)
    _med_sektionen(katalog)
    utkatalog = tmp_path_factory.mktemp("dist")
    kor_bygget(
        utkatalog=utkatalog,
        innehall_katalog=katalog,
        foretag_fil=ROT / "tests" / "data" / "foretag.toml",
        skripten=Skripten(kompilera_js=False),
    )
    sidan = (utkatalog / SIDAN / "index.html").read_text(encoding="utf-8")
    return _sektionen_med_rubriken(sidan)


def _sektionen_med_rubriken(sidan: str) -> str:
    """HTML:en i den `<section>` på sidan som har sektionens rubrik."""
    sektioner = [s for s in SEKTIONEN_PA_SIDAN.findall(sidan) if RUBRIK in s]
    assert sektioner, f"Sidan har ingen sektion med rubriken '{RUBRIK}'."
    return sektioner[0]


@pytest.mark.parametrize(
    "markering",
    [
        pytest.param("<strong>hela kvällen</strong>", id="fetstil"),
        pytest.param('<a href="/pris-och-boka/">Pris och boka</a>', id="lank"),
        pytest.param("<ul><li>Bröllop</li><li>Företagsfest</li></ul>", id="punktlista"),
    ],
)
def test_fetstil_lankar_och_punktlistor_i_en_sektion_star_kvar_pa_sidan(
    sektionens_html: str, markering: str
) -> None:
    assert markering in sektionens_html


def test_sektionens_rika_text_visas_inte_som_taggar(sektionens_html: str) -> None:
    assert "&lt;" not in sektionens_html


@pytest.mark.parametrize("inbaddat", ["<p><p>", "<p><ul>"])
def test_sektionens_stycken_och_listor_ligger_inte_i_ett_annat_stycke(
    sektionens_html: str, inbaddat: str
) -> None:
    """Ett stycke eller en lista inuti ett `<p>` är inte giltig HTML."""
    assert inbaddat not in re.sub(r"\s+", "", sektionens_html)
