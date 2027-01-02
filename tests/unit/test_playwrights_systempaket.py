"""Playwrights systempaket stoppar inte CI (T464, spec 002 US1 scenario 7, FR-027, research R66).

Stegen i `.github/actions/playwright/action.yml` körs med låtsade kommandon
(`latsad_paketserver.py`), där paketservern är långsam vid den första hämtningen. Testerna
prövar båda vägarna, med och utan webbläsarna i cachen. En annan cache, till exempel för
systempaketen, är tom, eftersom hämtningen ska ha tidsgränsen också då (R66 punkt 1.5).

Tidsgränsen sätts med kommandot `timeout`. GitHub har inget `timeout-minutes` för stegen i en
composite action.
"""

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "tests" / "unit"))

import arbetsfloden  # noqa: E402
import latsad_paketserver  # noqa: E402
from arbetsflodeskorning import Verkstad, skapa_verkstad  # noqa: E402
from driftsattningskorning import Driftsattningsjobb  # noqa: E402

ACTION = ROT / ".github" / "actions" / "playwright" / "action.yml"
TVA_MINUTER = "120"
WEBBLASARNAS_KATALOG = "ms-playwright"
LATSAT_KOMMANDO = f"""
import sys
sys.path.insert(0, {str(ROT / "tests" / "unit")!r})
import latsad_paketserver
sys.exit(latsad_paketserver.kor("{{namn}}"))
"""


@dataclass(frozen=True)
class Installation:
    """Utfallet: om alla steg lyckades, och raderna om hämtningarna i ordning."""

    lyckades: bool
    rader: list[str]

    def granserna(self) -> list[str]:
        """Tidsgränsen i sekunder för varje hämtning, eller `ingen`."""
        return [rad.removeprefix("start ") for rad in self.rader if rad.startswith("start ")]

    def utan_dpkg(self) -> list[str]:
        """Raderna om hämtningarna, utan kommandot mellan försöken."""
        return [rad for rad in self.rader if not rad.startswith(latsad_paketserver.DPKG)]


def _cachens_svar(steg: dict[str, Any], *, webblasarna_i_cachen: bool) -> str:
    ar_webblasarna = WEBBLASARNAS_KATALOG in str(steg.get("with", {}).get("path", ""))
    return "true" if ar_webblasarna and webblasarna_i_cachen else ""


def _med_latsad_cache(steg: dict[str, Any], *, webblasarna_i_cachen: bool) -> dict[str, Any]:
    """Steget, där `actions/cache` byts mot ett kommando som svarar om cachen hade innehållet."""
    if not str(steg.get("uses", "")).startswith("actions/cache"):
        return steg
    svar = _cachens_svar(steg, webblasarna_i_cachen=webblasarna_i_cachen)
    kommando = f'echo "cache-hit={svar}" >> "$GITHUB_OUTPUT"'
    return {"id": steg.get("id", ""), "if": steg.get("if", ""), "run": kommando}


def _bygg_verkstaden(rot: Path) -> Verkstad:
    verkstad = skapa_verkstad(rot)
    for namn in latsad_paketserver.KOMMANDONA:
        verkstad.lagg_till_kommando(namn, LATSAT_KOMMANDO.format(namn=namn))
    for katalog in ("scripts", ".github"):
        (verkstad.arbetskatalog / katalog).symlink_to(ROT / katalog)
    return verkstad


def _installera(rot: Path, *, webblasarna_i_cachen: bool) -> Installation:
    verkstad = _bygg_verkstaden(rot)
    steg = [
        _med_latsad_cache(s, webblasarna_i_cachen=webblasarna_i_cachen)
        for s in arbetsfloden.las_yaml(ACTION)["runs"]["steps"]
    ]
    kontext = {"github": {"action_path": str(ACTION.parent)}}
    lyckades = Driftsattningsjobb({}, {"steps": steg}, kontext, verkstad).kor()
    fil = verkstad.runner / latsad_paketserver.HAMTNINGARNA
    rader = fil.read_text(encoding="utf-8").splitlines() if fil.is_file() else []
    return Installation(lyckades, rader)


@pytest.fixture(
    scope="module", params=[True, False], ids=["webbläsarna i cachen", "webbläsarna inte i cachen"]
)
def installation(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> Installation:
    """Installationen när paketservern är långsam vid den första hämtningen."""
    rot = tmp_path_factory.mktemp("playwright")
    return _installera(rot, webblasarna_i_cachen=request.param)


@pytest.mark.scenario("002", "us1_s7")
def test_002_us1_s7_varje_hamtning_av_systempaketen_har_en_tidsgrans_pa_tva_minuter(
    installation: Installation,
) -> None:
    assert set(installation.granserna()) == {TVA_MINUTER}


@pytest.mark.scenario("002", "us1_s7")
def test_002_us1_s7_en_langsam_hamtning_avbryts_och_gors_om(installation: Installation) -> None:
    forsta, andra, *_ = [*installation.utan_dpkg(), "", ""]

    assert forsta.startswith("start")
    assert andra.startswith("start"), "den långsamma hämtningen avbröts inte och gjordes om"
    assert installation.rader[-1] == "klar"
    assert installation.lyckades


@pytest.mark.scenario("002", "us1_s7")
def test_002_us1_s7_ett_avbrutet_paket_avslutas_fore_nasta_forsok(
    installation: Installation,
) -> None:
    """Avbryts installationen mitt i ett paket vägrar apt-get att fortsätta tills
    `dpkg --configure -a` har körts (agentgranskningen av #273, förslag 1)."""
    assert installation.rader[1] == "dpkg --configure -a", installation.rader
    assert installation.rader[2].startswith("start")
