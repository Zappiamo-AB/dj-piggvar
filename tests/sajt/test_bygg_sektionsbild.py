"""Sektionens bild på den byggda sidan (T384, US4-3, research R20 *Ändring 2026-12-29*).

Bilden är valfri och visas i 16:9 under sektionens text (contracts/innehallsmodell.md,
*Begränsad rik text*). Testet bygger från en kopia av ögonblicksbilden där den första sektionen
på en sida av varje slag har en bild. Bildfilerna är de som redan finns i static/bilder/, så
inget läggs i ögonblicksbilden.
"""

import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.ingangar.bygg import Skripten, kor_bygget

ROT = Path(__file__).resolve().parents[2]
INNEHALL = ROT / "tests" / "data" / "innehall"
FIL = "start-hero"
ALT = "Dansgolvet på en sommarfest, med ljusslingor i taket"
BILDEN = {"fil": FIL, "alt": {"sv": ALT}}
DOKUMENTEN = {
    "sida": "om-oss",
    "eventtyp": "brollop",
    "omrade": "linkoping-och-ostergotland",
}
"""Dokumentet av varje typ som får en bild i sin första sektion."""
SEKTIONEN = re.compile(r"<section\b[^>]*>(?:(?!</section>).)*?</section>", re.DOTALL)


def _med_bild(dokument: dict[str, Any], id_: str) -> dict[str, Any]:
    if dokument["id"] != id_:
        return dokument
    forsta, *resten = dokument["sektioner"]
    return {**dokument, "sektioner": [{**forsta, "bild": BILDEN}, *resten]}


def _lagg_in_bilden(katalog: Path, typ: str, id_: str) -> None:
    fil = katalog / f"{typ}.json"
    dokumenten = json.loads(fil.read_text(encoding="utf-8"))
    andrade = [_med_bild(dokument, id_) for dokument in dokumenten]
    fil.write_text(json.dumps(andrade, ensure_ascii=False), encoding="utf-8")


@pytest.fixture(scope="module")
def dist_med_bilder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    katalog = tmp_path_factory.mktemp("innehall")
    shutil.copytree(INNEHALL, katalog, dirs_exist_ok=True)
    for typ, id_ in DOKUMENTEN.items():
        _lagg_in_bilden(katalog, typ, id_)
    utkatalog = tmp_path_factory.mktemp("dist")
    kor_bygget(
        utkatalog=utkatalog,
        innehall_katalog=katalog,
        foretag_fil=ROT / "tests" / "data" / "foretag.toml",
        skripten=Skripten(kompilera_js=False),
    )
    return utkatalog


def _sektionen_med_bilden(dist: Path, sidan: str) -> str:
    html = (dist / sidan / "index.html").read_text(encoding="utf-8")
    sektioner = [s for s in SEKTIONEN.findall(html) if f'alt="{ALT}"' in s]
    assert len(sektioner) == 1, f"{sidan}: {len(sektioner)} sektioner visar bilden"
    return str(sektioner[0])


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize("sidan", ["om-oss", "brollop", "dj-linkoping-och-ostergotland"])
def test_us4_s3_sektionens_bild_visas_under_texten(sidan: str, dist_med_bilder: Path) -> None:
    sektionen = _sektionen_med_bilden(dist_med_bilder, sidan)

    assert "</p>" in sektionen
    assert sektionen.index("<picture") > sektionen.rindex("</p>")


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_sektionens_bild_har_avif_webp_och_jpeg(dist_med_bilder: Path) -> None:
    sektionen = _sektionen_med_bilden(dist_med_bilder, "om-oss")

    assert re.search(rf'<source type="image/avif" srcset="/bilder/{FIL}-\d+\.avif \d+w', sektionen)
    assert re.search(rf'<source type="image/webp" srcset="/bilder/{FIL}-\d+\.webp \d+w', sektionen)
    assert re.search(rf'<img [^>]*src="/bilder/{FIL}-\d+\.jpg"', sektionen)


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_sektionens_bild_ar_16_9_och_laddas_nar_den_behovs(dist_med_bilder: Path) -> None:
    """Reserven är 1 600 px bred. Höjden i 16:9 är 900 px, så att sidan inte hoppar."""
    sektionen = _sektionen_med_bilden(dist_med_bilder, "om-oss")
    (img,) = re.findall(r"<img [^>]*>", sektionen)

    assert 'width="1600"' in img
    assert 'height="900"' in img
    assert 'loading="lazy"' in img
