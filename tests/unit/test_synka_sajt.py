"""Driftsättningen laddar upp CSS och JavaScript med `Cache-Control: no-cache` (T260, research R54
punkt 4), så att besökaren får ny CSS och nytt JavaScript direkt efter en driftsättning.
HTML-sidorna laddas också upp med `no-cache` (huvudagentens beslut efter förgranskningen av
#182), så att en sida som webbläsaren har sparat inte visas efter en driftsättning. Typsnitt och
bilder laddas upp som förut.

Testet kör actionen `driftsatt-sajt` med `scripts/synka_sajt.sh` och en låtsad bucket
(`sajtdriftsattning.py`) och läser vad varje fil fick när den laddades upp. Den låtsade synken
hoppar som den riktiga över en fil som redan har laddats upp i samma körning, så det första
anropet som tar med en fil avgör dess `Cache-Control`.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import sajtdriftsattning
from latsad_s3 import Bucket

FILERNA = [
    "index.html",
    "brollop/index.html",
    "404.html",
    "bokningsvillkor.json",
    "sitemap.xml",
    "css/bundle.css",
    "css/tokens.css",
    "js/raknare.js",
    "js/forfragan/steg.js",
    "fonts/ibm-plex-sans-latin-400-normal.woff2",
]
UTAN_CACHE = [fil for fil in FILERNA if fil.endswith((".css", ".js", ".html"))]


@pytest.fixture(scope="module")
def bucket(tmp_path_factory: pytest.TempPathFactory) -> Bucket:
    """Bucketen efter en driftsättning av en liten dist/."""
    driftsattning = sajtdriftsattning.skapa(tmp_path_factory.mktemp("synka") / "jobb")
    driftsattning.satt_foregaende("/")
    driftsattning.bygg("/")
    for fil in FILERNA:
        if fil != "sitemap.xml":
            driftsattning.lagg_i_dist(fil, f"innehållet i {fil}")
    driftsattning.kor()
    return driftsattning.bucket


@pytest.mark.parametrize("fil", FILERNA)
def test_filen_laddas_upp(fil: str, bucket: Bucket) -> None:
    assert fil in bucket.objekten()


@pytest.mark.parametrize("fil", UTAN_CACHE)
def test_css_javascript_och_html_laddas_upp_med_cache_control_no_cache(
    fil: str, bucket: Bucket
) -> None:
    assert bucket.objekten()[fil].cache_control == "no-cache"


def test_distributionen_invalideras(bucket: Bucket) -> None:
    assert "INVALIDERA /*" in bucket.handelserna()
