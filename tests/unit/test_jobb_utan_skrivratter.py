"""Jobben som kör PR:ens kod har inga skrivrätter (T316, T465, spec 002 US6 scenario 8, FR-023,
research R46 punkt 3, R48 punkt 4 och R66 punkt 2.5).

`sajt` och `tackning` i `ci.yml` och `fore` i `underlag.yml` kör PR:ens kod. De har bara läsrätt
och lämnar sitt resultat som en artefakt. Att de inte sparar jobbets token i utcheckningen
prövas i `test_utcheckningarna.py`, för alla arbetsflöden.

Ett annat jobb hämtar artefakten, publicerar bilderna och skriver kommentaren. Det jobbet checkar
bara ut `main` (eller grenen `granskning`, där bilderna publiceras) och kör skriptet därifrån.
Jobbet hittas på skriptet det kör, inte på sitt namn.

Rätterna för ett jobb är jobbets eget block `permissions:`, och annars arbetsflödets. Ett jobb i
ett återanvändbart arbetsflöde kan inte få fler rätter än jobbet som anropar det. Begär det fler
startar inte arbetsflödet alls, så anropet i `ci.yml` och `granskning.yml` måste ge rätterna.
"""

from pathlib import Path
from typing import Any

import pytest
import yaml

ROT = Path(__file__).resolve().parents[2]
ARBETSFLODEN = ROT / ".github" / "workflows"

REFERENSER_TILL_MAIN = {
    "main",
    "${{ github.event.pull_request.base.ref }}",
    "${{ github.event.pull_request.base.sha }}",
    "${{ github.event.repository.default_branch }}",
}
GRENAR_SOM_INTE_AR_PR_ENS = REFERENSER_TILL_MAIN | {"granskning"}

# Arbetsflödet och jobbet som kör PR:ens kod.
JOBBEN = [("ci.yml", "sajt"), ("ci.yml", "tackning"), ("underlag.yml", "fore")]
ID = [f"{flodet}-{jobbet}" for flodet, jobbet in JOBBEN]
# Skriptet som publiceringsjobbet kör i varje arbetsflöde.
SKRIPTEN = {"underlag.yml": "scripts/granskning.py", "ci.yml": "scripts/matt.py"}
FLODENA_PA_EN_PR = ["ci.yml", "granskning.yml", "underlag.yml"]
SOM_ANROPAR_UNDERLAGET = ["ci.yml", "granskning.yml"]
ANROPET = "./.github/workflows/underlag.yml"
NIVAERNA = {"none": 0, "read": 1, "write": 2}

publiceringarna = pytest.mark.parametrize("flodet", SKRIPTEN)


def _flodet(namn: str) -> dict[str, Any]:
    flodet: dict[str, Any] = yaml.safe_load((ARBETSFLODEN / namn).read_text(encoding="utf-8"))
    return flodet


def _jobbet(flodet: str, jobbet: str) -> dict[str, Any]:
    data: dict[str, Any] = _flodet(flodet)["jobs"][jobbet]
    return data


def _ratterna(flodet: str, jobbet: str) -> Any:
    return _jobbet(flodet, jobbet).get("permissions", _flodet(flodet).get("permissions"))


def _skrivratter(ratter: Any) -> list[str]:
    """Rätterna med `write`. `read-all` och `write-all` kan stå som ett ord."""
    if isinstance(ratter, str):
        return [] if ratter == "read-all" else [ratter]
    return sorted(namn for namn, niva in ratter.items() if niva == "write")


def _jobben(flodet: str) -> dict[str, dict[str, Any]]:
    jobben: dict[str, dict[str, Any]] = _flodet(flodet)["jobs"]
    return jobben


def _publiceringsjobbet(flodet: str) -> str:
    """Jobbet som kör skriptet. Ett enda ska finnas."""
    namnen = [namn for namn, j in _jobben(flodet).items() if SKRIPTEN[flodet] in _kommandona(j)]
    assert len(namnen) == 1, f"ett jobb i {flodet} ska köra {SKRIPTEN[flodet]}: {namnen}"
    return namnen[0]


def _utcheckningarna(jobb: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        s for s in jobb.get("steps", []) if str(s.get("uses", "")).startswith("actions/checkout@")
    ]


def _referensen(utcheckning: dict[str, Any]) -> str | None:
    return utcheckning.get("with", {}).get("ref")


def _anvander(jobb: dict[str, Any], action: str) -> bool:
    return any(str(steg.get("uses", "")).startswith(f"{action}@") for steg in jobb.get("steps", []))


def _kommandona(jobb: dict[str, Any]) -> str:
    return "\n".join(str(steg.get("run", "")) for steg in jobb.get("steps", []))


# --- Jobben som kör PR:ens kod ----------------------------------------------------------


@pytest.mark.scenario("002", "us6_s8")
@pytest.mark.parametrize(("flodet", "jobbet"), JOBBEN, ids=ID)
def test_002_us6_s8_jobbet_som_kor_pr_ens_kod_har_bara_lasratt(flodet: str, jobbet: str) -> None:
    ratter = _ratterna(flodet, jobbet)

    assert ratter is not None, "rätterna ska stå i arbetsflödet, inte vara GitHubs standard"
    assert _skrivratter(ratter) == [], ratter


@pytest.mark.scenario("002", "us6_s8")
@pytest.mark.parametrize("flodet", FLODENA_PA_EN_PR)
def test_002_us6_s8_ett_jobb_med_skrivratt_checkar_inte_ut_pr_ens_kod(flodet: str) -> None:
    """Gäller varje jobb, också ett som tillkommer."""
    med_skrivratt = [namn for namn in _jobben(flodet) if _skrivratter(_ratterna(flodet, namn))]
    referenserna = {
        (namn, _referensen(u))
        for namn in med_skrivratt
        for u in _utcheckningarna(_jobbet(flodet, namn))
    }

    fel = [(namn, ref) for namn, ref in referenserna if ref not in GRENAR_SOM_INTE_AR_PR_ENS]
    assert fel == []


# --- Jobben som publicerar --------------------------------------------------------------


@pytest.mark.scenario("002", "us6_s8")
@publiceringarna
def test_002_us6_s8_ett_annat_jobb_publicerar_och_far_skriva_kommentarer(flodet: str) -> None:
    namn = _publiceringsjobbet(flodet)

    assert (flodet, namn) not in JOBBEN
    assert "pull-requests" in _skrivratter(_ratterna(flodet, namn)), namn


@pytest.mark.scenario("002", "us6_s8")
@publiceringarna
def test_002_us6_s8_publiceringen_har_inte_pr_ens_kod_utcheckad(flodet: str) -> None:
    jobbet = _jobbet(flodet, _publiceringsjobbet(flodet))
    referenserna = {_referensen(u) for u in _utcheckningarna(jobbet)}

    assert referenserna <= GRENAR_SOM_INTE_AR_PR_ENS, referenserna
    assert referenserna & REFERENSER_TILL_MAIN, referenserna


@pytest.mark.scenario("002", "us6_s8")
@publiceringarna
def test_002_us6_s8_publiceringen_hamtar_resultatet_fran_artefakten(flodet: str) -> None:
    jobbet = _jobbet(flodet, _publiceringsjobbet(flodet))

    assert _anvander(jobbet, "actions/download-artifact")


# --- Rätterna genom anropet av underlag.yml ---------------------------------------------


def _anropets_ratter(flodet: str) -> dict[str, str]:
    namnen = [namn for namn, jobb in _jobben(flodet).items() if jobb.get("uses") == ANROPET]
    assert len(namnen) == 1, f"ett jobb i {flodet} ska anropa underlag.yml: {namnen}"
    ratter: dict[str, str] = _ratterna(flodet, namnen[0])
    return ratter


def _ratter_som_saknas(begarda: dict[str, str], givna: dict[str, str]) -> list[str]:
    return [
        f"{namn}: {niva}"
        for namn, niva in begarda.items()
        if NIVAERNA[niva] > NIVAERNA[givna.get(namn, "none")]
    ]


@pytest.mark.scenario("002", "us6_s8")
@pytest.mark.parametrize("flodet", SOM_ANROPAR_UNDERLAGET)
def test_002_us6_s8_anropet_ger_jobben_i_underlaget_ratterna_de_begar(flodet: str) -> None:
    givna = _anropets_ratter(flodet)
    saknas = {
        namn: _ratter_som_saknas(_ratterna("underlag.yml", namn), givna)
        for namn in _jobben("underlag.yml")
    }

    assert {namn: ratter for namn, ratter in saknas.items() if ratter} == {}
