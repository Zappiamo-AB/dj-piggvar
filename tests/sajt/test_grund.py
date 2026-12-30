"""Grundkrav på varje byggd sida (contracts/sajt.md, FR-021, FR-023, FR-040)."""

import os
import re
from html.parser import HTMLParser
from pathlib import Path

from sajtkatalog import las_foretaget

from djpiggvar.ingangar.sokvagar import BAS_URL

ROT = Path(__file__).resolve().parents[2]
FORETAGET = las_foretaget(os.environ)
"""Företagsuppgifterna i filen som sajten byggdes med (`sajtkatalog.py`)."""


class _Sida(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.lang: str | None = None
        self.h1 = 0
        self.titel = ""
        self.i_titel = False
        self.meta: dict[str, str] = {}
        self.kanonisk: str | None = None
        self.resurser: list[str] = []

    def handle_starttag(self, tagg: str, attribut: list[tuple[str, str | None]]) -> None:
        a = {k: v or "" for k, v in attribut}
        if tagg == "html":
            self.lang = a.get("lang")
        elif tagg == "h1":
            self.h1 += 1
        elif tagg == "title":
            self.i_titel = True
        elif tagg == "meta" and "name" in a:
            self.meta[a["name"]] = a.get("content", "")
        elif tagg == "link":
            if a.get("rel") == "canonical":
                self.kanonisk = a.get("href")
            elif a.get("rel") in {"stylesheet", "icon", "preload", "modulepreload"}:
                self.resurser.append(a.get("href", ""))
        elif tagg in {"script", "img", "iframe", "source", "video", "audio"} and a.get("src"):
            self.resurser.append(a["src"])

    def handle_endtag(self, tagg: str) -> None:
        if tagg == "title":
            self.i_titel = False

    def handle_data(self, data: str) -> None:
        if self.i_titel:
            self.titel += data


def _tolka(html: str) -> _Sida:
    sida = _Sida()
    sida.feed(html)
    return sida


def test_startsidan_och_404_finns(html_sidor: dict[str, str]) -> None:
    assert "index.html" in html_sidor
    assert "404.html" in html_sidor


def test_varje_sida_har_lang_sv_och_en_h1(html_sidor: dict[str, str]) -> None:
    for namn, html in html_sidor.items():
        sida = _tolka(html)
        assert sida.lang == "sv", namn
        assert sida.h1 == 1, namn


def test_titlar_ar_unika_och_hogst_60_tecken(html_sidor: dict[str, str]) -> None:
    titlar = [_tolka(html).titel.strip() for html in html_sidor.values()]
    assert all(0 < len(t) <= 60 for t in titlar), titlar
    assert len(titlar) == len(set(titlar))


def test_beskrivning_hogst_155_tecken(html_sidor: dict[str, str]) -> None:
    for namn, html in html_sidor.items():
        beskrivning = _tolka(html).meta.get("description", "")
        assert 0 < len(beskrivning) <= 155, namn


def test_kanonisk_url_ar_absolut_pa_var_doman(html_sidor: dict[str, str]) -> None:
    for namn, html in html_sidor.items():
        if namn == "404.html":
            continue
        kanonisk = _tolka(html).kanonisk
        assert kanonisk is not None, namn
        assert kanonisk.startswith(f"{BAS_URL}/"), namn


def test_inga_resurser_fran_andra_varder_fr040(dist: Path, html_sidor: dict[str, str]) -> None:
    for namn, html in html_sidor.items():
        for resurs in _tolka(html).resurser:
            assert not re.match(r"^(https?:)?//", resurs), f"{namn}: {resurs}"
    for css in dist.rglob("*.css"):
        text = css.read_text(encoding="utf-8")
        assert "@import" not in text, css.name
        assert not re.search(r"url\(\s*['\"]?(https?:)?//", text), css.name


def test_mallarna_har_inga_hardkodade_stilvarden_fr023() -> None:
    monster = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|\b\d+px\b|style=")
    for mall in (ROT / "templates").rglob("*.j2"):
        if mall.parent.name == "mejl":
            continue  # mejl kräver inline-stilar (contracts/mejl.md)
        traffar = monster.findall(mall.read_text(encoding="utf-8"))
        assert not traffar, f"{mall.relative_to(ROT)}: {traffar}"


def test_sidfoten_visar_bolaget_och_organisationsnumret_fr041(html_sidor: dict[str, str]) -> None:
    for namn, html in html_sidor.items():
        assert f"{FORETAGET['varumarke']} drivs av {FORETAGET['bolagsnamn']}" in html, namn
        assert FORETAGET["organisationsnummer"] in html, namn


def test_designsystemets_stilar_och_typsnitt_kopieras(dist: Path) -> None:
    assert (dist / "css" / "tokens.css").exists()
    assert (dist / "css" / "bundle.css").exists()
    assert (dist / "css" / "fonts.css").exists()
    assert list((dist / "fonts").glob("*.woff2"))
