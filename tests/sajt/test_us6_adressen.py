"""Det byggda har bara adresser på `https://djpiggvar.se` (US6-4, FR-061, T426).

Testerna läser de ställen som en sökmotor eller AI-assistent läser: kanoniska adresser, Open
Graph, den strukturerade datan, `sitemap.xml`, `robots.txt` och `llms.txt`. Anmälan till IndexNow
prövas i tests/unit/test_indexnow.py. Adressen står ordagrant här, som i specen.
"""

import html
import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

ADRESSEN = "https://djpiggvar.se/"
GAMLA_VARDNAMNET = b"djpiggvar.zappiamo.se"
WWW_NAMNET = b"www.djpiggvar.se"
UTAN_KANONISK_ADRESS = {"404.html"}

KANONISK = re.compile(r'<link rel="canonical" href="([^"]+)"')
OG_ADRESS = re.compile(r'<meta property="og:(?:url|image)" content="([^"]+)"')
JSON_LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.DOTALL)
ANDRAS_ADRESSER = {"@context", "sameAs"}
"""Egenskaperna med adresser till andra: schema.org och DJ:arnas sociala länkar."""

SITEMAPENS_ADRESS = re.compile(r"<loc>([^<]+)</loc>")
ROBOTS_SITEMAP = re.compile(r"^Sitemap: (\S+)$", re.MULTILINE)
LLMS_LANK = re.compile(r"\]\(([^)]+)\)")


def _fel_adresser(adresser: list[str]) -> list[str]:
    """Adresserna som inte är på `https://djpiggvar.se`. Det måste finnas någon att pröva."""
    assert adresser, "hittade inga adresser"
    return [adress for adress in adresser if not adress.startswith(ADRESSEN)]


def _i_sidorna(monster: re.Pattern[str], html_sidor: dict[str, str]) -> list[str]:
    return [html.unescape(traff) for sida in html_sidor.values() for traff in monster.findall(sida)]


def _delarna(varde: Any) -> list[Any]:
    """Det som ligger direkt i ett objekt eller en lista, utom andras adresser."""
    if isinstance(varde, dict):
        return [del_ for namn, del_ in varde.items() if namn not in ANDRAS_ADRESSER]
    return varde if isinstance(varde, list) else []


def _adresser_i(varde: Any) -> Iterator[str]:
    """Varje adress i ett JSON-LD-block, utom andras adresser."""
    if isinstance(varde, str) and varde.startswith(("http://", "https://")):
        yield varde
    for del_ in _delarna(varde):
        yield from _adresser_i(del_)


@pytest.mark.scenario("001", "us6_s4")
def test_us6_s4_varje_sida_har_en_kanonisk_adress_pa_djpiggvar_se(
    html_sidor: dict[str, str],
) -> None:
    sidor = {namn: s for namn, s in html_sidor.items() if namn not in UTAN_KANONISK_ADRESS}

    assert [namn for namn, sida in sidor.items() if not KANONISK.search(sida)] == []
    assert _fel_adresser(_i_sidorna(KANONISK, sidor)) == []


@pytest.mark.scenario("001", "us6_s4")
def test_us6_s4_open_graph_har_bara_adresser_pa_djpiggvar_se(html_sidor: dict[str, str]) -> None:
    assert _fel_adresser(_i_sidorna(OG_ADRESS, html_sidor)) == []


@pytest.mark.scenario("001", "us6_s4")
def test_us6_s4_den_strukturerade_datan_har_bara_adresser_pa_djpiggvar_se(
    html_sidor: dict[str, str],
) -> None:
    blocken = [json.loads(b) for sida in html_sidor.values() for b in JSON_LD.findall(sida)]

    assert _fel_adresser(list(_adresser_i(blocken))) == []


@pytest.mark.scenario("001", "us6_s4")
@pytest.mark.parametrize(
    ("fil", "monster"),
    [
        ("sitemap.xml", SITEMAPENS_ADRESS),
        ("robots.txt", ROBOTS_SITEMAP),
        ("llms.txt", LLMS_LANK),
    ],
    ids=["sitemap", "robots", "llms"],
)
def test_us6_s4_filen_har_bara_adresser_pa_djpiggvar_se(
    dist: Path, fil: str, monster: re.Pattern[str]
) -> None:
    text = (dist / fil).read_text(encoding="utf-8")

    assert _fel_adresser(monster.findall(text)) == []


@pytest.mark.scenario("001", "us6_s4")
@pytest.mark.parametrize("namnet", [GAMLA_VARDNAMNET, WWW_NAMNET], ids=["gamla", "www"])
def test_us6_s4_namnen_som_omdirigeras_finns_inte_i_det_byggda(dist: Path, namnet: bytes) -> None:
    """Värdnamnen söks, inte domänen: `ekonomi@zappiamo.se` ändras inte (research R62 punkt 4)."""
    filerna = [fil for fil in sorted(dist.rglob("*")) if fil.is_file()]

    assert filerna, "bygget är tomt"
    assert [str(f.relative_to(dist)) for f in filerna if namnet in f.read_bytes()] == []
