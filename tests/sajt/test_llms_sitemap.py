"""`llms.txt`, `sitemap.xml` och `robots.txt` (US3-3, T084, contracts/sajt.md).

Beloppen läses ur config/prisregler.toml och räknas om till kronor inklusive moms, så att
testet följer prisreglerna (contracts/sajt.md: "beloppen i `llms.txt` stämmer med prisreglerna").
"""

import html
import os
import re
import tomllib
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from sajtkatalog import djarnas_adresser

from djpiggvar.gemensamt.adaptrar.mallar import datum
from djpiggvar.ingangar.sokvagar import BAS_URL

ROT = Path(__file__).resolve().parents[2]
PRISREGLER = tomllib.loads((ROT / "config" / "prisregler.toml").read_text(encoding="utf-8"))
UI = tomllib.loads((ROT / "content" / "sv" / "ui.toml").read_text(encoding="utf-8"))

SITEMAP = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
ALLA_ADRESSER = [
    "/",
    "/pris-och-boka/",
    "/brollop/",
    "/foretagsfest/",
    "/fodelsedag/",
    "/studentfest/",
    "/klubb/",
    "/privatfest/",
    "/dj-linkoping-och-ostergotland/",
    "/dj-goteborg/",
    "/utrustning/",
    "/bokningsvillkor/",
    "/om-oss/",
    "/vanliga-fragor/",
    "/kontakt/",
    "/integritet/",
    *djarnas_adresser(os.environ),
]
"""Sidorna i contracts/sajt.md (research R54 punkt 1) och DJ-sidan för varje DJ i innehållet som
sajten byggdes med (US4-4, FR-021, FR-052, T411)."""
AVSNITT = ["## Priser (inkl. 25 % moms)", "## Serviceområde och resa", "## Sidor"]
"""Rubrikerna i formatet i contracts/sajt.md. DJ:arna hör till US4."""
SERVICEOMRADET = ["Linköping", "Östergötland", "Göteborgsregionen"]
BELOPP = re.compile(r"(\d{1,3}(?:[ \u00a0]\d{3})*) kr")


def _inkl_moms(belopp_exkl_moms: int) -> int:
    return belopp_exkl_moms * (100 + PRISREGLER["momssats_procent"]) // 100


def _zonernas_priser(zoner: list[dict[str, Any]]) -> list[int]:
    priser = [zon.get("pris", 0) for zon in zoner] + [
        zon.get("pris_med_utrustning", 0) for zon in zoner
    ]
    return [pris for pris in priser if pris]


def _allmanna_priser() -> list[int]:
    """Grundpaketet, en extra timme, tillvalen med pris och resorna i de allmänna reglerna."""
    priser = [PRISREGLER["grundpaket"]["pris"], PRISREGLER["timmar"]["pris_per_extra_timme"]]
    priser += [tillval["pris"] for tillval in PRISREGLER["tillval"] if "pris" in tillval]
    return priser + _zonernas_priser(PRISREGLER["zoner"])


def _eventtypernas_priser() -> list[int]:
    """Grundpaketen och resorna för eventtyper med egna regler, som klubb."""
    regler = PRISREGLER.get("eventtypregler", [])
    grundpaket = [egna["grundpaket"]["pris"] for egna in regler]
    return grundpaket + [pris for egna in regler for pris in _zonernas_priser(egna["zoner"])]


ALLMANNA_BELOPP = sorted({_inkl_moms(pris) for pris in _allmanna_priser()})
GODTAGNA_BELOPP = set(ALLMANNA_BELOPP) | {_inkl_moms(pris) for pris in _eventtypernas_priser()}
TILLVAL_UTAN_PRIS = [tillval["id"] for tillval in PRISREGLER["tillval"] if "pris" not in tillval]


def _llms(dist: Path) -> str:
    return (dist / "llms.txt").read_text(encoding="utf-8")


def _sitemapens_sidor(dist: Path) -> dict[str, str | None]:
    """Varje `<loc>` i sitemap med sin `<lastmod>`, eller None när den saknas."""
    rot = ET.parse(dist / "sitemap.xml").getroot()
    return {
        str(url.findtext(f"{SITEMAP}loc")): url.findtext(f"{SITEMAP}lastmod")
        for url in rot.iter(f"{SITEMAP}url")
    }


def _fil(dist: Path, loc: str) -> Path:
    return dist / loc.removeprefix(BAS_URL).strip("/") / "index.html"


def _kronor(belopp: int) -> str:
    return f"{belopp:,}".replace(",", " ") + " kr"


def _belopp_i_texten(text: str) -> set[int]:
    return {int(re.sub(r"\D", "", traff)) for traff in BELOPP.findall(text)}


def _sidans_text(fil: Path) -> str:
    text = re.sub(r"<[^>]+>", " ", html.unescape(fil.read_text(encoding="utf-8")))
    return " ".join(text.replace("\u00a0", " ").split())


@pytest.mark.scenario("001", "us3_s3")
@pytest.mark.parametrize("adress", ALLA_ADRESSER)
def test_us3_s3_sitemap_listar_sidan(adress: str, dist: Path) -> None:
    assert f"{BAS_URL}{adress}" in _sitemapens_sidor(dist)


@pytest.mark.scenario("001", "us3_s3")
def test_us3_s3_varje_adress_i_sitemap_ar_en_byggd_sida(dist: Path) -> None:
    """Tack- och 404-sidan finns inte med (contracts/sajt.md)."""
    sidor = _sitemapens_sidor(dist)

    assert sidor, "sitemap listar inga sidor"
    assert [loc for loc in sidor if not _fil(dist, loc).exists()] == []
    assert [loc for loc in sidor if "404" in loc] == []


@pytest.mark.scenario("001", "us3_s3")
def test_us3_s3_varje_adress_i_sitemap_har_lastmod(dist: Path) -> None:
    sidor = _sitemapens_sidor(dist)

    assert sidor, "sitemap listar inga sidor"
    assert [loc for loc, lastmod in sidor.items() if not lastmod] == []


@pytest.mark.scenario("001", "us3_s3")
@pytest.mark.parametrize("adress", ALLA_ADRESSER)
def test_us3_s3_lastmod_ar_datumet_som_sidan_visar(adress: str, dist: Path) -> None:
    """FR-052: samma datum i sitemap som på sidan."""
    lastmod = _sitemapens_sidor(dist).get(f"{BAS_URL}{adress}")
    assert lastmod, f"{adress} saknar <lastmod>"

    dag = date.fromisoformat(lastmod[:10])

    assert f"Senast uppdaterad {datum(dag)}" in _sidans_text(_fil(dist, f"{BAS_URL}{adress}"))


@pytest.mark.scenario("001", "us3_s3")
@pytest.mark.parametrize("adress", ALLA_ADRESSER)
def test_us3_s3_lastmod_ar_ett_datum_utan_klockslag(adress: str, dist: Path) -> None:
    """`<lastmod>` ändras inte när `dateModified` får klockslag (research R12, T459)."""
    lastmod = _sitemapens_sidor(dist).get(f"{BAS_URL}{adress}") or ""

    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", lastmod), lastmod


@pytest.mark.scenario("001", "us3_s3")
def test_us3_s3_varje_sida_i_sitemap_finns_i_llms_txt(dist: Path) -> None:
    llms = _llms(dist)
    sidor = _sitemapens_sidor(dist)

    assert sidor, "sitemap listar inga sidor"
    assert [loc for loc in sidor if f"]({loc})" not in llms] == []


@pytest.mark.scenario("001", "us3_s3")
def test_us3_s3_llms_txt_sammanfattar_verksamheten(dist: Path) -> None:
    rader = _llms(dist).splitlines()

    assert rader[0] == "# DJ Piggvar"
    assert [rad for rad in rader if rad.startswith("> ")] != []


@pytest.mark.scenario("001", "us3_s3")
@pytest.mark.parametrize("avsnitt", AVSNITT)
def test_us3_s3_llms_txt_har_avsnittet(avsnitt: str, dist: Path) -> None:
    assert avsnitt in _llms(dist).splitlines()


@pytest.mark.scenario("001", "us3_s3")
@pytest.mark.parametrize("belopp", ALLMANNA_BELOPP)
def test_us3_s3_llms_txt_har_beloppet_fran_prisreglerna(belopp: int, dist: Path) -> None:
    assert belopp in _belopp_i_texten(_llms(dist)), _kronor(belopp)


@pytest.mark.scenario("001", "us3_s3")
def test_us3_s3_alla_belopp_i_llms_txt_finns_i_prisreglerna(dist: Path) -> None:
    assert sorted(_belopp_i_texten(_llms(dist)) - GODTAGNA_BELOPP) == []


@pytest.mark.scenario("001", "us3_s3")
@pytest.mark.parametrize("tillval", TILLVAL_UTAN_PRIS)
def test_us3_s3_tillval_utan_pris_star_som_pa_forfragan(tillval: str, dist: Path) -> None:
    """Till exempel "Silent disco – pris på förfrågan" (contracts/sajt.md)."""
    namn = UI["tillvalsnamn"][tillval].lower()
    rader = [rad.lower() for rad in _llms(dist).splitlines()]

    assert [rad for rad in rader if namn in rad and "förfrågan" in rad] != []


@pytest.mark.scenario("001", "us3_s3")
@pytest.mark.parametrize("omrade", SERVICEOMRADET)
def test_us3_s3_llms_txt_namner_serviceomradet(omrade: str, dist: Path) -> None:
    assert omrade in _llms(dist)


@pytest.mark.scenario("001", "us3_s3")
def test_us3_s3_robots_sparrar_api_och_pekar_pa_sitemap(dist: Path) -> None:
    rader = (dist / "robots.txt").read_text(encoding="utf-8").splitlines()

    assert "Disallow: /api/" in rader
    assert f"Sitemap: {BAS_URL}/sitemap.xml" in rader


def _indexnow_nyckel() -> str:
    """IndexNow-nyckeln i config/ (research R57 punkt 2)."""
    with (ROT / "config" / "indexnow.toml").open("rb") as fil:
        return str(tomllib.load(fil)["nyckel"])


@pytest.mark.scenario("001", "us3_s8")
def test_us3_s8_nyckelfilen_for_indexnow_finns_i_dist(dist: Path) -> None:
    """Sökmotorn hämtar nyckeln från `/<nyckel>.txt` (research R26 och R57 punkt 2)."""
    nyckel = _indexnow_nyckel()
    nyckelfil = dist / f"{nyckel}.txt"

    assert nyckelfil.is_file(), f"{nyckelfil.name} saknas i dist/"
    assert nyckelfil.read_text(encoding="utf-8").strip() == nyckel
