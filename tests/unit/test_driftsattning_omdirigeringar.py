"""Stegen i `.github/workflows/deploy.yml` som uppdaterar omdirigeringarna för försvunna
DJ-sidor (T113, US4-7, research R21, ändringen 2026-12-26 punkt 1 och 2).

Både teststeget och produktionen gör samma sak, i den här ordningen:

1. `scripts/indexnow.py hamta` sparar stegets driftsatta sitemap före synken. Teststeget
   hämtar sin egen med `--bas` och adressen `https://` + `DjPiggvarTestSite.DistributionDoman`
   ur `build/cdk-test.json`, till en egen fil.
2. `aws cloudfront-keyvaluestore list-keys` läser de befintliga nycklarna i stegets store,
   utdata `OmdirigeringarArn` i cdk-utdatafilen.
3. Efter synken räknar `python -m djpiggvar.ingangar.omdirigeringar` ut ändringen ur stegets
   föregående sitemap och `dist/sitemap.xml`.
4. `aws cloudfront-keyvaluestore update-keys` skriver ändringen i stegets store.

Testet läser kommandona i stegen (`run`) i ordning och jämför var de står. Synken och
omdirigeringarna ligger i en composite action som också `publicera.yml` använder (T114), så
stegen läses med actionens steg utskrivna (`arbetsfloden.py`).
"""

import shlex
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "tests" / "unit"))

import arbetsfloden  # noqa: E402

DEPLOY = ROT / ".github" / "workflows" / "deploy.yml"
INGANGEN = "djpiggvar.ingangar.omdirigeringar"
NY_SITEMAP = "dist/sitemap.xml"
STORENS_ARN = "OmdirigeringarArn"


@dataclass(frozen=True)
class Steg:
    """Ett steg i driftsättningen: cdk-utdatafilen, sajtens stack och den sparade sitemapen."""

    cdk_utdata: str
    stack: str
    foregaende_sitemap: str

    def synken(self) -> str:
        return f"synka_sajt.sh {self.cdk_utdata} {self.stack}"


TESTSTEGET = Steg("build/cdk-test.json", "DjPiggvarTestSite", "build/driftsatt-sitemap-test.xml")
PRODUKTIONEN = Steg("build/cdk-produktion.json", "DjPiggvarSite", "build/driftsatt-sitemap.xml")
STEGEN = pytest.mark.parametrize(
    "steg", [TESTSTEGET, PRODUKTIONEN], ids=["teststeget", "produktionen"]
)


def _kommandon() -> list[str]:
    return arbetsfloden.kommandon(DEPLOY)


def _kommandot_med(*texter: str) -> tuple[int, str]:
    """Det första steget vars kommando innehåller alla texterna: platsen och kommandot."""
    traffar = [
        (plats, kommando)
        for plats, kommando in enumerate(_kommandon())
        if all(text in kommando for text in texter)
    ]
    assert traffar, f"inget steg i deploy.yml kör ett kommando med {texter!r}"
    return traffar[0]


def _plats(*texter: str) -> tuple[int, int]:
    """Var den första texten står: stegets plats och platsen i stegets kommando, så att två
    kommandon i samma steg också kan jämföras."""
    plats, kommando = _kommandot_med(*texter)
    return plats, kommando.find(texter[0])


def _ingangens_argument(steg: Steg) -> list[str]:
    """De fyra argumenten till ingången: föregående och ny sitemap, nycklarna och utdatafilen."""
    _, kommando = _kommandot_med(INGANGEN, steg.foregaende_sitemap)
    delar = shlex.split(kommando.replace("\\\n", " "))
    borjan = delar.index(INGANGEN) + 1
    return delar[borjan : borjan + 4]


def _hamtningen_i_teststeget() -> str:
    return _kommandot_med("indexnow.py hamta", TESTSTEGET.foregaende_sitemap)[1]


def test_teststeget_hamtar_sin_egen_sitemap_fore_synken() -> None:
    driftsatt = _plats("cdk deploy DjPiggvarTestApi")
    hamtningen = _plats("indexnow.py hamta", TESTSTEGET.foregaende_sitemap)

    assert driftsatt < hamtningen < _plats(TESTSTEGET.synken())


def test_teststeget_hamtar_sitemapen_fran_sin_egen_adress() -> None:
    hamtningen = _hamtningen_i_teststeget()

    assert "--bas" in hamtningen
    assert "https://" in hamtningen
    assert f"{TESTSTEGET.stack}.DistributionDoman" in hamtningen
    assert TESTSTEGET.cdk_utdata in hamtningen


@STEGEN
def test_befintliga_nycklar_lases_ur_stegets_store_fore_utrakningen(steg: Steg) -> None:
    nycklarna = _ingangens_argument(steg)[2]
    listan = _plats("cloudfront-keyvaluestore list-keys", STORENS_ARN, steg.cdk_utdata, nycklarna)

    assert listan < _plats(INGANGEN, steg.foregaende_sitemap)


@pytest.mark.scenario("001", "us4_s7")
@STEGEN
def test_us4_s7_omdirigeringarna_raknas_ut_efter_stegets_synk(steg: Steg) -> None:
    utrakningen = _plats(INGANGEN, steg.foregaende_sitemap, NY_SITEMAP)

    assert _plats(steg.synken()) < utrakningen
    assert _ingangens_argument(steg)[:2] == [steg.foregaende_sitemap, NY_SITEMAP]


@pytest.mark.scenario("001", "us4_s7")
@STEGEN
def test_us4_s7_andringen_skrivs_i_stegets_store_efter_utrakningen(steg: Steg) -> None:
    andringen = _ingangens_argument(steg)[3]
    skrivningen = _plats(
        "cloudfront-keyvaluestore update-keys", STORENS_ARN, steg.cdk_utdata, andringen
    )

    assert _plats(INGANGEN, steg.foregaende_sitemap) < skrivningen
