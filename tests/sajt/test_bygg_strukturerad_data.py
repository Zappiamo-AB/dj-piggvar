"""Bilden och tidpunkten i den strukturerade datan med annat innehåll än ögonblicksbildens
(T459, FR-052, research R12 *Ändring 2027-01-02*).

Testerna bygger från en kopia av ögonblicksbilden där startsidan saknar bild, en DJ utan foto
står bredvid DJ Stig, och Integritet och Kontakt har var sitt datum, på vintern och på sommaren.
De två sidorna dateras bara efter sitt eget dokument, inte efter prisreglerna.
"""

import json
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.ingangar.bygg import Skripten, kor_bygget
from djpiggvar.ingangar.sokvagar import BAS_URL

ROT = Path(__file__).resolve().parents[2]
INNEHALL = ROT / "tests" / "data" / "innehall"
SITEMAP = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
JSON_LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.DOTALL)

LOGOTYPEN = "/bilder/dj-piggvar-logotyp.png"
DATUMEN = {"integritet": "2026-12-30", "kontakt": "2026-07-01"}
TIDPUNKTERNA = [
    pytest.param("/integritet/", "2026-12-30T00:00:00+01:00", id="vintertid"),
    pytest.param("/kontakt/", "2026-07-01T00:00:00+02:00", id="sommartid"),
]
"""Exemplen i research R12, *Ändring 2027-01-02* punkt 4."""
DJ_UTAN_FOTO = {"namn": "Test-DJ utan foto", "slug": "test-dj-utan-foto", "ordning": 98}

Dokument = dict[str, Any]


def _las(typ: str) -> list[Dokument]:
    dokumenten: list[Dokument] = json.loads((INNEHALL / f"{typ}.json").read_text(encoding="utf-8"))
    return dokumenten


def _skriv(katalog: Path, typ: str, dokumenten: list[Dokument]) -> None:
    text = json.dumps(dokumenten, ensure_ascii=False)
    (katalog / f"{typ}.json").write_text(text, encoding="utf-8")


def _utan(dokument: Dokument, utelamnat: str) -> Dokument:
    return {falt: varde for falt, varde in dokument.items() if falt != utelamnat}


def _andrad_sida(sida: Dokument) -> Dokument:
    """Startsidan utan bild, och sidorna i `DATUMEN` med sina datum."""
    if sida["id"] == "start":
        return _utan(sida, "bild")
    return {**sida, "uppdaterad": DATUMEN.get(sida["id"], sida["uppdaterad"])}


@pytest.fixture(scope="module")
def dist_med_andrat_innehall(tmp_path_factory: pytest.TempPathFactory) -> Path:
    katalog = tmp_path_factory.mktemp("innehall")
    shutil.copytree(INNEHALL, katalog, dirs_exist_ok=True)
    _skriv(katalog, "sida", [_andrad_sida(sida) for sida in _las("sida")])
    djarna = _las("dj")
    _skriv(katalog, "dj", [*djarna, {**_utan(djarna[0], "foto"), **DJ_UTAN_FOTO}])
    utkatalog = tmp_path_factory.mktemp("dist")
    kor_bygget(
        utkatalog=utkatalog,
        innehall_katalog=katalog,
        foretag_fil=ROT / "tests" / "data" / "foretag.toml",
        skripten=Skripten(kompilera_js=False),
    )
    return utkatalog


def _objekten(dist: Path, adress: str) -> list[Dokument]:
    """Objekten i `@graph` på sidan."""
    markup = (dist / adress.strip("/") / "index.html").read_text(encoding="utf-8")
    (block,) = JSON_LD.findall(markup)
    objekten: list[Dokument] = json.loads(block)["@graph"]
    return objekten


def _av_typ(dist: Path, adress: str, typ: str) -> Dokument:
    (objektet,) = [o for o in _objekten(dist, adress) if o["@type"] == typ]
    return objektet


def _lastmod(dist: Path, adress: str) -> str | None:
    rot = ET.parse(dist / "sitemap.xml").getroot()
    (sidan,) = [
        url
        for url in rot.iter(f"{SITEMAP}url")
        if url.findtext(f"{SITEMAP}loc") == f"{BAS_URL}{adress}"
    ]
    return sidan.findtext(f"{SITEMAP}lastmod")


@pytest.mark.scenario("001", "us3_s2")
@pytest.mark.parametrize("adress", ["/", "/kontakt/", "/dj/stig/"])
def test_us3_s2_verksamhetens_bild_ar_logotypen_nar_startsidan_saknar_bild(
    adress: str, dist_med_andrat_innehall: Path
) -> None:
    verksamheten = _av_typ(dist_med_andrat_innehall, adress, "EntertainmentBusiness")

    assert verksamheten.get("image") == BAS_URL + LOGOTYPEN
    assert (dist_med_andrat_innehall / LOGOTYPEN.lstrip("/")).is_file()


@pytest.mark.scenario("001", "us3_s2")
@pytest.mark.parametrize(("adress", "tidpunkt"), TIDPUNKTERNA)
def test_us3_s2_datemodified_har_arstidens_tidszon(
    adress: str, tidpunkt: str, dist_med_andrat_innehall: Path
) -> None:
    objekten = _objekten(dist_med_andrat_innehall, adress)

    assert [o["dateModified"] for o in objekten if "dateModified" in o] == [tidpunkt]


@pytest.mark.scenario("001", "us3_s3")
@pytest.mark.parametrize("sid_id", DATUMEN)
def test_us3_s3_lastmod_ar_bara_sidans_datum(sid_id: str, dist_med_andrat_innehall: Path) -> None:
    assert _lastmod(dist_med_andrat_innehall, f"/{sid_id}/") == DATUMEN[sid_id]


def _personerna(dist: Path) -> dict[str, Dokument]:
    """Personerna på Om oss, per namn."""
    om_sidan = _av_typ(dist, "/om-oss/", "AboutPage")
    return {person["name"]: person for person in om_sidan["mainEntity"]}


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_dj_sidan_utan_foto_har_ingen_bild_i_personen(
    dist_med_andrat_innehall: Path,
) -> None:
    adress = f"/dj/{DJ_UTAN_FOTO['slug']}/"
    personen = _av_typ(dist_med_andrat_innehall, adress, "ProfilePage")["mainEntity"]

    assert personen["name"] == DJ_UTAN_FOTO["namn"]
    assert "image" not in personen


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_om_oss_har_bild_bara_for_personen_med_foto(dist_med_andrat_innehall: Path) -> None:
    personerna = _personerna(dist_med_andrat_innehall)

    assert {namn: "image" in personen for namn, personen in personerna.items()} == {
        "DJ Stig": True,
        DJ_UTAN_FOTO["namn"]: False,
    }
