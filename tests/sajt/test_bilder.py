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
