"""Jobben som kör PR:ens kod har inga skrivrätter (T316, spec 002 US6 scenario 8, FR-023,
research R46 punkt 3 och R48 punkt 4).

`underlag` i `granskning.yml` och `tackning` i `ci.yml` kör PR:ens kod. De har bara läsrätt,
sparar inte jobbets token i utcheckningen och lämnar sitt resultat som en artefakt. Ett annat
jobb, som väntar på dem (`needs`), hämtar artefakten, publicerar bilderna och skriver
kommentaren. Det jobbet checkar bara ut `main` (eller grenen `granskning`, där bilderna
publiceras) och kör skripten därifrån.

Rätterna för ett jobb är jobbets eget block `permissions:`, och annars arbetsflödets.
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
JOBBEN = [("granskning.yml", "underlag"), ("ci.yml", "tackning")]
ID = [f"{flodet}-{jobbet}" for flodet, jobbet in JOBBEN]
# Skriptet som publiceringsjobbet kör i varje arbetsflöde.
SKRIPTEN = {"granskning.yml": "scripts/granskning.py", "ci.yml": "scripts/matt.py"}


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


def _behover(jobb: dict[str, Any]) -> list[str]:
    behover = jobb.get("needs", [])
    return [behover] if isinstance(behover, str) else list(behover)


def _publiceringsjobben(flodet: str, jobbet: str) -> list[str]:
    """Jobben som väntar på jobbet som kör PR:ens kod. Minst ett ska finnas."""
    jobben = _flodet(flodet)["jobs"]
    namnen = [namn for namn, jobb in jobben.items() if jobbet in _behover(jobb)]
    assert namnen, f"inget jobb i {flodet} väntar på {jobbet}"
    return namnen


def _utcheckningarna(jobb: dict[str, Any]) -> list[dict[str, Any]]:
    return [s for s in jobb["steps"] if str(s.get("uses", "")).startswith("actions/checkout@")]


def _referensen(utcheckning: dict[str, Any]) -> str | None:
    return utcheckning.get("with", {}).get("ref")


def _anvander(jobb: dict[str, Any], action: str) -> bool:
    return any(str(steg.get("uses", "")).startswith(f"{action}@") for steg in jobb["steps"])


def _kommandona(jobb: dict[str, Any]) -> str:
    return "\n".join(str(steg.get("run", "")) for steg in jobb["steps"])


# --- Jobben som kör PR:ens kod ----------------------------------------------------------


@pytest.mark.scenario("002", "us6_s8")
@pytest.mark.parametrize(("flodet", "jobbet"), JOBBEN, ids=ID)
def test_002_us6_s8_jobbet_som_kor_pr_ens_kod_har_bara_lasratt(flodet: str, jobbet: str) -> None:
    ratter = _ratterna(flodet, jobbet)

    assert ratter is not None, "rätterna ska stå i arbetsflödet, inte vara GitHubs standard"
    assert _skrivratter(ratter) == [], ratter


@pytest.mark.scenario("002", "us6_s8")
@pytest.mark.parametrize(("flodet", "jobbet"), JOBBEN, ids=ID)
def test_002_us6_s8_jobbet_som_kor_pr_ens_kod_sparar_inte_token(flodet: str, jobbet: str) -> None:
    utcheckningarna = _utcheckningarna(_jobbet(flodet, jobbet))

    assert utcheckningarna
    for utcheckning in utcheckningarna:
        assert utcheckning.get("with", {}).get("persist-credentials") is False, utcheckning


# --- Jobben som publicerar --------------------------------------------------------------


@pytest.mark.scenario("002", "us6_s8")
@pytest.mark.parametrize(("flodet", "jobbet"), JOBBEN, ids=ID)
def test_002_us6_s8_ett_annat_jobb_publicerar_och_far_skriva_kommentarer(
    flodet: str, jobbet: str
) -> None:
    for namn in _publiceringsjobben(flodet, jobbet):
        assert "pull-requests" in _skrivratter(_ratterna(flodet, namn)), namn


@pytest.mark.scenario("002", "us6_s8")
@pytest.mark.parametrize(("flodet", "jobbet"), JOBBEN, ids=ID)
def test_002_us6_s8_publiceringen_har_inte_pr_ens_kod_utcheckad(flodet: str, jobbet: str) -> None:
    for namn in _publiceringsjobben(flodet, jobbet):
        referenserna = [_referensen(u) for u in _utcheckningarna(_jobbet(flodet, namn))]

        assert set(referenserna) <= GRENAR_SOM_INTE_AR_PR_ENS, (namn, referenserna)
        assert set(referenserna) & REFERENSER_TILL_MAIN, (namn, referenserna)


@pytest.mark.scenario("002", "us6_s8")
@pytest.mark.parametrize(("flodet", "jobbet"), JOBBEN, ids=ID)
def test_002_us6_s8_publiceringen_kor_skriptet_med_resultatet_fran_artefakten(
    flodet: str, jobbet: str
) -> None:
    for namn in _publiceringsjobben(flodet, jobbet):
        publiceringen = _jobbet(flodet, namn)

        assert _anvander(publiceringen, "actions/download-artifact"), namn
        assert SKRIPTEN[flodet] in _kommandona(publiceringen), namn
