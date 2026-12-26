"""Bilder på sidorna: format, storlekar, alternativtext och snabb laddning (FR-030, SC-005)."""

import re
from pathlib import Path


def test_startsidans_bakgrundsbild_har_avif_webp_och_jpeg(html_sidor: dict[str, str]) -> None:
    html = html_sidor["index.html"]
    assert re.search(r'<source type="image/avif" srcset="[^"]*start-hero-640\.avif 640w', html)
    assert re.search(r'<source type="image/webp" srcset="[^"]*start-hero-2400\.webp 2400w', html)
    assert re.search(r'<img [^>]*src="/bilder/start-hero-1600\.jpg"', html)


def test_bakgrundsbilden_har_alt_storlek_och_laddas_forst(html_sidor: dict[str, str]) -> None:
    img = re.search(r"<img [^>]*start-hero[^>]*>", html_sidor["index.html"])
    assert img is not None
    tagg = img.group(0)
    assert re.search(r'alt="[^"]{10,}"', tagg)
    assert 'width="1600"' in tagg
    assert 'height="900"' in tagg
    assert 'fetchpriority="high"' in tagg
    assert 'loading="lazy"' not in tagg


def test_bildfilerna_finns_i_dist(dist: Path, html_sidor: dict[str, str]) -> None:
    for adress in re.findall(r"/bilder/start-hero-\d+\.\w+", html_sidor["index.html"]):
        assert (dist / adress.lstrip("/")).is_file(), adress


def test_bildarkivet_publiceras_inte(dist: Path) -> None:
    """Arkivet i static/bilder/arkiv/ används inte av bygget än (T368, T371)."""
    assert not (dist / "bilder" / "arkiv").exists()


def test_bildernas_readme_publiceras_inte(dist: Path) -> None:
    assert not (dist / "bilder" / "README.md").exists()


def test_bilderna_som_sidorna_visar_finns_i_dist(dist: Path, html_sidor: dict[str, str]) -> None:
    """Bilderna som sidorna länkar till kopieras fortfarande, också DJ-sidans foto (T371)."""
    adresser = {a for html in html_sidor.values() for a in re.findall(r"/bilder/[\w./-]+", html)}
    saknas = sorted(a for a in adresser if not (dist / a.lstrip("/")).is_file())

    assert "/bilder/dj-stig-640.jpg" in adresser
    assert saknas == []
