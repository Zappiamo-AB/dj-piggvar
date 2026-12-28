"""Bilder på sidorna: format, storlekar, alternativtext och snabb laddning (FR-030, SC-005).

Bilderna som testerna väntar sig läses ur innehållet som sajten byggdes med (`sajtkatalog.py`,
T383 (a)): startsidans bakgrundsbild och DJ Stigs foto. I ögonblicksbilden heter de
`start-hero` och `dj-stig`, och från Sanity har namnen bild-id:t och formatet (T111). Testerna
av bakgrundsbilden hoppas över när startsidan inte har någon bild i innehållet.
"""

import os
import re
from pathlib import Path
from typing import Any

import pytest
from sajtkatalog import las_innehallet

START = next(sida for sida in las_innehallet(os.environ, "sida") if sida["id"] == "start")
STIG = next(dj for dj in las_innehallet(os.environ, "dj") if dj["slug"] == "stig")
BAKGRUNDSBILD: dict[str, Any] | None = START.get("bild")
FOTO: dict[str, Any] | None = STIG.get("foto")
MED_BAKGRUNDSBILD = pytest.mark.skipif(
    BAKGRUNDSBILD is None, reason="startsidan har ingen bild i innehållet"
)


def _bakgrundsbildens_namn() -> str:
    assert BAKGRUNDSBILD is not None
    return re.escape(BAKGRUNDSBILD["fil"])


def _bakgrundsbildens_img(html: str) -> str:
    img = re.search(rf'<img [^>]*src="/bilder/{_bakgrundsbildens_namn()}-[^>]*>', html)
    assert img is not None, "startsidan visar inte bakgrundsbilden"
    return img.group(0)


@MED_BAKGRUNDSBILD
def test_startsidans_bakgrundsbild_har_avif_webp_och_jpeg(html_sidor: dict[str, str]) -> None:
    html = html_sidor["index.html"]
    namn = _bakgrundsbildens_namn()
    assert re.search(rf'<source type="image/avif" srcset="/bilder/{namn}-\d+\.avif \d+w', html)
    assert re.search(rf'<source type="image/webp" srcset="/bilder/{namn}-\d+\.webp \d+w', html)
    assert re.search(rf'<img [^>]*src="/bilder/{namn}-\d+\.jpg"', html)


@MED_BAKGRUNDSBILD
def test_bakgrundsbilden_har_alt_storlek_och_laddas_forst(html_sidor: dict[str, str]) -> None:
    tagg = _bakgrundsbildens_img(html_sidor["index.html"])
    assert re.search(r'alt="[^"]{10,}"', tagg)
    assert 'fetchpriority="high"' in tagg
    assert 'loading="lazy"' not in tagg


@MED_BAKGRUNDSBILD
def test_bakgrundsbildens_storlek_ar_reservens_bredd_i_16_9(html_sidor: dict[str, str]) -> None:
    """`width` är bredden på JPEG-reserven i `src`, och `height` hör till formatet 16:9."""
    tagg = _bakgrundsbildens_img(html_sidor["index.html"])
    reserv = re.search(r'src="/bilder/[^"]*-(\d+)\.jpg"', tagg)
    assert reserv is not None
    bredd = int(reserv.group(1))
    assert f'width="{bredd}"' in tagg
    assert f'height="{round(bredd * 9 / 16)}"' in tagg


@MED_BAKGRUNDSBILD
def test_bildfilerna_finns_i_dist(dist: Path, html_sidor: dict[str, str]) -> None:
    adresser = re.findall(rf"/bilder/{_bakgrundsbildens_namn()}-\d+\.\w+", html_sidor["index.html"])

    assert adresser
    assert [a for a in adresser if not (dist / a.lstrip("/")).is_file()] == []


def test_bildarkivet_publiceras_inte(dist: Path) -> None:
    """Arkivet i static/bilder/arkiv/ används inte av bygget än (T368, T371)."""
    assert not (dist / "bilder" / "arkiv").exists()


def test_bildernas_readme_publiceras_inte(dist: Path) -> None:
    assert not (dist / "bilder" / "README.md").exists()


def _bildernas_namn_i_innehallet() -> list[str]:
    """Namnen på bakgrundsbilden och DJ Stigs foto, de som innehållet har."""
    return [bild["fil"] for bild in (BAKGRUNDSBILD, FOTO) if bild is not None]


def test_bilderna_som_sidorna_visar_finns_i_dist(dist: Path, html_sidor: dict[str, str]) -> None:
    """Bilderna som sidorna länkar till kopieras fortfarande, också DJ-sidans foto (T371)."""
    adresser = {a for html in html_sidor.values() for a in re.findall(r"/bilder/[\w./-]+", html)}
    saknas = sorted(a for a in adresser if not (dist / a.lstrip("/")).is_file())
    utan_adress = [
        namn
        for namn in _bildernas_namn_i_innehallet()
        if not any(a.startswith(f"/bilder/{namn}-") for a in adresser)
    ]

    assert utan_adress == []
    assert saknas == []
