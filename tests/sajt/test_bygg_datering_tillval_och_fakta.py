"""Sidorna dateras också efter tillvalstexterna och faktan de visar (T355, FR-052, research R26).

`tillval_text` och `fakta` har ett datum, `uppdaterad` i ögonblicksbilden
(contracts/innehallsmodell.md). Utrustning och Pris och boka visar tillvalstexterna, och Start
och Om oss visar faktan när den har innehåll. När en redaktör skriver om en tillvalstext eller
faktan ändras sidans "Senast uppdaterad", `dateModified` och `<lastmod>`.

Startsidan har inget prisavsnitt och dateras inte efter prisreglerna (T460, research R64).

Testerna bygger med en kopia av ögonblicksbilden där en tillvalstext eller faktan har ett datum
som är senare än alla sidors datum och prisreglernas senaste ändring.
"""

import html
import json
import re
import shutil
import xml.etree.ElementTree as ET
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.gemensamt.adaptrar.mallar import datum
from djpiggvar.ingangar.bygg import Skripten, kor_bygget, prisreglernas_datum
from djpiggvar.ingangar.sokvagar import BAS_URL

ROT = Path(__file__).resolve().parents[2]
INNEHALL = ROT / "tests" / "data" / "innehall"
SITEMAP = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
JSON_LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.DOTALL)

SENARE = date(2027, 1, 15)
"""Senare än sidornas datum i ögonblicksbilden och prisreglernas senaste ändring."""

SIDOR_MED_TILLVAL = ["/utrustning/", "/pris-och-boka/"]
SIDOR_MED_FAKTA = ["/", "/om-oss/"]
SIDA_UTAN_TILLVAL_OCH_FAKTA = "/kontakt/"
STARTSIDAN = "/"
STARTSIDANS_DATUM = date(2026, 12, 12)
"""Startsidans `uppdaterad` i ögonblicksbilden, tidigare än prisreglernas senaste ändring."""

Andring = Callable[[Path], None]


def _senaste_datumet_i_ogonblicksbilden() -> date:
    sidor = json.loads((INNEHALL / "sida.json").read_text(encoding="utf-8"))
    return max(date.fromisoformat(sida["uppdaterad"]) for sida in sidor)


def _bygg(tmp_path_factory: pytest.TempPathFactory, andra: Andring) -> Path:
    """Bygger med en ändrad kopia av ögonblicksbilden och returnerar dist/."""
    assert max(_senaste_datumet_i_ogonblicksbilden(), prisreglernas_datum(ROT)) < SENARE
    katalog = tmp_path_factory.mktemp("innehall")
    shutil.copytree(INNEHALL, katalog, dirs_exist_ok=True)
    andra(katalog)
    utkatalog = tmp_path_factory.mktemp("dist")
    kor_bygget(
        utkatalog=utkatalog,
        innehall_katalog=katalog,
        foretag_fil=ROT / "tests" / "data" / "foretag.toml",
        skripten=Skripten(kompilera_js=False),
    )
    return utkatalog


def _skriv_om_topparna(katalog: Path) -> None:
    fil = katalog / "tillval_text.json"
    texter = json.loads(fil.read_text(encoding="utf-8"))
    toppar = next(text for text in texter if text["tillval_id"] == "toppar")
    toppar["uppdaterad"] = SENARE.isoformat()
    fil.write_text(json.dumps(texter, ensure_ascii=False), encoding="utf-8")


def _fakta(siffror: list[dict[str, Any]]) -> Andring:
    def skriv(katalog: Path) -> None:
        fakta = {"uppdaterad": SENARE.isoformat(), "siffror": siffror, "kunder": []}
        (katalog / "fakta.json").write_text(json.dumps(fakta, ensure_ascii=False), "utf-8")

    return skriv


SIFFRA = {"varde": "120", "etikett": {"sv": "bröllop sedan 2015"}}
"""Testdata i kopian av ögonblicksbilden, inte innehåll."""


@pytest.fixture(scope="module")
def dist_med_ny_tillvalstext(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _bygg(tmp_path_factory, _skriv_om_topparna)


@pytest.fixture(scope="module")
def dist_med_ny_fakta(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _bygg(tmp_path_factory, _fakta([SIFFRA]))


@pytest.fixture(scope="module")
def dist_med_tom_fakta(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Faktan saknar innehåll och visas inte (research R55)."""
    return _bygg(tmp_path_factory, _fakta([]))


def _fil(dist: Path, adress: str) -> Path:
    return dist / adress.strip("/") / "index.html"


def _sidans_text(dist: Path, adress: str) -> str:
    """Sidans text utan taggar, där "Senast uppdaterad <datum>" står."""
    markup = _fil(dist, adress).read_text(encoding="utf-8")
    text = re.sub(r"<[^>]+>", " ", html.unescape(markup))
    return " ".join(text.replace("\u00a0", " ").split())


def _andringsdatum(dist: Path, adress: str) -> set[str]:
    """`dateModified` i sidans JSON-LD, utan klockslag."""
    markup = _fil(dist, adress).read_text(encoding="utf-8")
    objekten = []
    for block in map(json.loads, JSON_LD.findall(markup)):
        objekten.extend(block.get("@graph", [block]))
    return {str(o["dateModified"])[:10] for o in objekten if "dateModified" in o}


def _lastmod(dist: Path, adress: str) -> str:
    rot = ET.parse(dist / "sitemap.xml").getroot()
    for url in rot.iter(f"{SITEMAP}url"):
        if url.findtext(f"{SITEMAP}loc") == f"{BAS_URL}{adress}":
            return str(url.findtext(f"{SITEMAP}lastmod"))[:10]
    raise AssertionError(f"{adress} finns inte i sitemap")


def _visar_datumet(dist: Path, adress: str, dag: date) -> bool:
    return f"Senast uppdaterad {datum(dag)}" in _sidans_text(dist, adress)


def _visar_senare_datum(dist: Path, adress: str) -> bool:
    return _visar_datumet(dist, adress, SENARE)


@pytest.mark.parametrize("adress", SIDOR_MED_TILLVAL)
def test_sidan_visar_tillvalstextens_datum(dist_med_ny_tillvalstext: Path, adress: str) -> None:
    assert _visar_senare_datum(dist_med_ny_tillvalstext, adress)


@pytest.mark.parametrize("adress", SIDOR_MED_TILLVAL)
def test_sidans_datemodified_ar_tillvalstextens_datum(
    dist_med_ny_tillvalstext: Path, adress: str
) -> None:
    assert _andringsdatum(dist_med_ny_tillvalstext, adress) == {SENARE.isoformat()}


@pytest.mark.parametrize("adress", SIDOR_MED_TILLVAL)
def test_sidans_lastmod_ar_tillvalstextens_datum(
    dist_med_ny_tillvalstext: Path, adress: str
) -> None:
    assert _lastmod(dist_med_ny_tillvalstext, adress) == SENARE.isoformat()


def test_en_sida_utan_tillvalstexter_far_inte_tillvalstextens_datum(
    dist_med_ny_tillvalstext: Path,
) -> None:
    assert _lastmod(dist_med_ny_tillvalstext, SIDA_UTAN_TILLVAL_OCH_FAKTA) != SENARE.isoformat()


@pytest.mark.parametrize("adress", SIDOR_MED_FAKTA)
def test_sidan_visar_faktans_datum(dist_med_ny_fakta: Path, adress: str) -> None:
    assert _visar_senare_datum(dist_med_ny_fakta, adress)


@pytest.mark.parametrize("adress", SIDOR_MED_FAKTA)
def test_sidans_datemodified_ar_faktans_datum(dist_med_ny_fakta: Path, adress: str) -> None:
    assert _andringsdatum(dist_med_ny_fakta, adress) == {SENARE.isoformat()}


@pytest.mark.parametrize("adress", SIDOR_MED_FAKTA)
def test_sidans_lastmod_ar_faktans_datum(dist_med_ny_fakta: Path, adress: str) -> None:
    assert _lastmod(dist_med_ny_fakta, adress) == SENARE.isoformat()


@pytest.mark.parametrize("adress", SIDOR_MED_FAKTA)
def test_fakta_som_inte_visas_daterar_inte_sidan(dist_med_tom_fakta: Path, adress: str) -> None:
    assert _lastmod(dist_med_tom_fakta, adress) != SENARE.isoformat()
    assert not _visar_senare_datum(dist_med_tom_fakta, adress)


def test_startsidan_dateras_efter_sitt_dokument_och_inte_efter_prisreglerna(
    dist_med_tom_fakta: Path,
) -> None:
    """Utan fakta att visa är dokumentets datum det enda på startsidan (research R64)."""
    assert prisreglernas_datum(ROT) > STARTSIDANS_DATUM

    assert _visar_datumet(dist_med_tom_fakta, STARTSIDAN, STARTSIDANS_DATUM)
    assert _andringsdatum(dist_med_tom_fakta, STARTSIDAN) == {STARTSIDANS_DATUM.isoformat()}
    assert _lastmod(dist_med_tom_fakta, STARTSIDAN) == STARTSIDANS_DATUM.isoformat()
