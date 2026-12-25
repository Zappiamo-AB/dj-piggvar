"""Sajtens favicon (T356, research R57 punkt 5): varje sida länkar till en ikon som finns, så
att webbläsaren inte hämtar /favicon.ico och får 404. Ikonen är en förenklad, kvadratisk
variant av logotypen och en ny tillgång i designsystemet (ägarens beslut), med
designsystemets färger."""

import json
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import cast
from urllib.parse import urlsplit

import pytest
from PIL import Image

ROT = Path(__file__).resolve().parents[2]
DESIGNSYSTEM = ROT / "design-system"
MANIFEST = json.loads((DESIGNSYSTEM / "manifest.json").read_text(encoding="utf-8"))
TOKENS = json.loads((DESIGNSYSTEM / "tokens.json").read_text(encoding="utf-8"))
SVG_FARGATTRIBUT = re.compile(r'(?:fill|stroke|stop-color|color)\s*[=:]\s*"?\s*([^";\s>]+)')
FARGER_UTAN_FARG = {"none", "transparent"}
Rgba = tuple[int, int, int, int]
ANDEL_FOR_EN_FARG_I_RASTER = 0.01
"""En färg i en rasterbild räknas när den täcker minst 1 % av de täckande pixlarna, så att
kantutjämningens blandfärger inte räknas som egna färger."""


class _Ikonlankar(HTMLParser):
    """Adressen i varje <link> vars rel innehåller ordet icon."""

    def __init__(self) -> None:
        super().__init__()
        self.adresser: list[str] = []

    def handle_starttag(self, tagg: str, attribut: list[tuple[str, str | None]]) -> None:
        a = {k: v or "" for k, v in attribut}
        if tagg == "link" and "icon" in a.get("rel", "").lower().split():
            self.adresser.append(a.get("href", ""))


def _ikonlankar(html: str) -> list[str]:
    tolk = _Ikonlankar()
    tolk.feed(html)
    return tolk.adresser


def _fil_i_dist(dist: Path, adress: str) -> Path:
    """Filen som en adress på sajten pekar på, till exempel /bilder/x.svg."""
    return dist / urlsplit(adress).path.lstrip("/")


def _favicon(dist: Path, html: str) -> Path:
    adresser = _ikonlankar(html)
    assert adresser, 'sidan saknar <link rel="icon">'
    return _fil_i_dist(dist, adresser[0])


def _manifestets_tillgangar() -> set[str]:
    """Tillgångarna i designsystemets manifest, både i assetGroups och i storage.files."""
    i_grupperna = {fil["path"] for grupp in MANIFEST["assetGroups"] for fil in grupp["files"]}
    return i_grupperna & set(MANIFEST["storage"]["files"])


def _tillgangen_med_samma_innehall(fil: Path) -> str | None:
    """Sökvägen i manifestet till den tillgång i designsystemet som ikonen är en kopia av."""
    innehall = fil.read_bytes()
    for sokvag in sorted(_manifestets_tillgangar()):
        kalla = DESIGNSYSTEM / sokvag
        if kalla.is_file() and kalla.read_bytes() == innehall:
            return sokvag
    return None


def _ar_svg(fil: Path) -> bool:
    return b"<svg" in fil.read_bytes()[:2048]


def _svg_matt(fil: Path) -> tuple[float, float]:
    """Bredd och höjd ur viewBox, eller ur width och height när viewBox saknas."""
    text = fil.read_text(encoding="utf-8")
    vybox = re.search(r'<svg\b[^>]*\bviewBox="([^"]+)"', text)
    if vybox:
        _, _, bredd, hojd = (float(tal) for tal in vybox.group(1).replace(",", " ").split())
        return bredd, hojd
    bredd_traff = re.search(r'<svg\b[^>]*\bwidth="([\d.]+)', text)
    hojd_traff = re.search(r'<svg\b[^>]*\bheight="([\d.]+)', text)
    assert bredd_traff, f"{fil.name} saknar viewBox och width"
    assert hojd_traff, f"{fil.name} saknar viewBox och height"
    return float(bredd_traff.group(1)), float(hojd_traff.group(1))


def _rastermatt(fil: Path) -> tuple[float, float]:
    with Image.open(fil) as bild:
        return float(bild.width), float(bild.height)


def _matt(fil: Path) -> tuple[float, float]:
    return _svg_matt(fil) if _ar_svg(fil) else _rastermatt(fil)


def _hex6(farg: str) -> str:
    """#abc blir #aabbcc, och versaler blir gemener."""
    farg = farg.lower()
    if re.fullmatch(r"#[0-9a-f]{3}", farg):
        return "#" + "".join(tecken * 2 for tecken in farg[1:])
    return farg


def _tokenfarger() -> set[str]:
    """Färgerna i design-system/tokens.json, i båda temana."""
    varden = {v for token in TOKENS["color"]["tokens"] for v in token["value"].values()}
    return {_hex6(v) for v in varden if v.startswith("#")}


def _svg_farger(fil: Path) -> set[str]:
    farger = SVG_FARGATTRIBUT.findall(fil.read_text(encoding="utf-8"))
    return {_hex6(farg) for farg in farger if farg.lower() not in FARGER_UTAN_FARG}


def _rasterfarger(fil: Path) -> set[str]:
    """De täckande färgerna (alfa 255) som var för sig täcker minst 1 % av dessa pixlar."""
    with Image.open(fil) as bild:
        rgba = bild.convert("RGBA")
        antal_per_farg = cast(list[tuple[int, Rgba]], rgba.getcolors(rgba.width * rgba.height))
    tackande = [(antal, farg) for antal, farg in antal_per_farg if farg[3] == 255]
    grans = ANDEL_FOR_EN_FARG_I_RASTER * sum(antal for antal, _ in tackande)
    return {f"#{r:02x}{g:02x}{b:02x}" for antal, (r, g, b, _) in tackande if antal >= grans}


def _farger(fil: Path) -> set[str]:
    return _svg_farger(fil) if _ar_svg(fil) else _rasterfarger(fil)


def test_varje_sida_lankar_till_en_favicon_som_finns(
    dist: Path, html_sidor: dict[str, str]
) -> None:
    """T356: också 404-sidan, som Lighthouse mäter (research R57 punkt 6)."""
    saknas = [namn for namn, html in html_sidor.items() if not _favicon(dist, html).is_file()]
    assert "404.html" in html_sidor
    assert saknas == []


def test_favicon_ar_en_tillgang_i_designsystemets_manifest(
    dist: Path, html_sidor: dict[str, str]
) -> None:
    """T356, ägarens beslut: ikonen är en ny tillgång i design-system/assets/, listad i
    design-system/manifest.json, och sajten använder den som den är."""
    tillgang = _tillgangen_med_samma_innehall(_favicon(dist, html_sidor["index.html"]))
    assert tillgang is not None, "ikonen finns inte bland tillgångarna i manifestet"
    assert tillgang.startswith("assets/"), tillgang


def test_favicon_ar_kvadratisk(dist: Path, html_sidor: dict[str, str]) -> None:
    bredd, hojd = _matt(_favicon(dist, html_sidor["index.html"]))
    assert bredd == pytest.approx(hojd), (bredd, hojd)


def test_favicon_har_designsystemets_farger(dist: Path, html_sidor: dict[str, str]) -> None:
    """T356: ikonen följer designsystemet, så varje färg är en färg i tokens.json."""
    farger = _farger(_favicon(dist, html_sidor["index.html"]))
    assert farger, "ikonen har inga färger"
    assert farger - _tokenfarger() == set()
