"""Måtten i repot: historiken, jobbet `tackning` i CI och *Bocka av* (T292, R43 punkt 11–14).

Jobbet `tackning` väntar på `kvalitet` och `sajt` och kör grinden. Sedan T316 skriver ett
annat jobb kommentaren med `scripts/matt.py` (FR-017, FR-023, `test_jobb_utan_skrivratter.py`).
*Bocka av* lägger till raden i `docs/matt/historik.json` före avbockningens commit, så att
raden kommer med i samma commit (FR-018).
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

ROT = Path(__file__).resolve().parents[2]
ARBETSFLODEN = ROT / ".github" / "workflows"
HISTORIKEN = ROT / "docs" / "matt" / "historik.json"


def _jobbet(arbetsflodet: str, jobbet: str) -> dict[str, Any]:
    flodet = yaml.safe_load((ARBETSFLODEN / arbetsflodet).read_text(encoding="utf-8"))
    data: dict[str, Any] = flodet["jobs"][jobbet]
    return data


def _stegens_kommandon(jobbet: dict[str, Any]) -> str:
    return "\n".join(str(steg.get("run", "")) for steg in jobbet["steps"])


def _jobben_med_stegen(arbetsflodet: str) -> list[tuple[str, str]]:
    """Jobbets namn och kommandona i varje steg, för alla jobb i arbetsflödet."""
    flodet = yaml.safe_load((ARBETSFLODEN / arbetsflodet).read_text(encoding="utf-8"))
    return [
        (namn, str(steg.get("run", "")))
        for namn, jobb in flodet["jobs"].items()
        for steg in jobb.get("steps", [])  # ett jobb som anropar underlag.yml saknar steg
    ]


def test_historiken_finns_i_repot_som_en_lista() -> None:
    assert isinstance(json.loads(HISTORIKEN.read_text(encoding="utf-8")), list)


def test_jobbet_tackning_vantar_pa_kvalitet_och_sajt() -> None:
    behover = _jobbet("ci.yml", "tackning")["needs"]

    assert {"kvalitet", "sajt"} <= set(behover), behover


@pytest.mark.parametrize("kommandot", ["make tackningsgrind", "make kravmatrisgrind"])
def test_jobbet_tackning_kor_grinderna(kommandot: str) -> None:
    assert kommandot in _stegens_kommandon(_jobbet("ci.yml", "tackning"))


def _jobbet_och_steget_som_soker_kommentaren() -> tuple[str, str]:
    """Jobbet i `ci.yml` och kommandona i steget som söker kommentaren med `gh api --paginate`."""
    stegen = _jobben_med_stegen("ci.yml")
    sokande = [
        (namn, kommandona) for namn, kommandona in stegen if "gh api --paginate" in kommandona
    ]
    assert len(sokande) == 1, stegen
    return sokande[0]


def _steget_som_soker_kommentaren() -> str:
    return _jobbet_och_steget_som_soker_kommentaren()[1]


@pytest.mark.scenario("002", "us5_s13")
def test_002_us5_s13_misslyckad_sokning_efter_kommentaren_faller_steget() -> None:
    """T294 och edge case i spec 002 US5: ett tomt id från en misslyckad sökning skulle ge en
    ny kommentar. Utan `pipefail` räknas bara det sista kommandot i röret."""
    kommandona = _steget_som_soker_kommentaren()

    assert "set -o pipefail" in kommandona, kommandona
    assert kommandona.index("set -o pipefail") < kommandona.index("gh api --paginate")


@pytest.mark.scenario("002", "us5_s13")
def test_002_us5_s13_sokningen_tar_med_vem_som_skrev_kommentaren() -> None:
    """T294: `kommentar_att_uppdatera` räknar bara kommentarer från `github-actions[bot]`."""
    assert ".user.login" in _steget_som_soker_kommentaren()


def test_jobbet_som_skriver_kommentaren_far_skriva_pa_pr_en() -> None:
    jobbet = _jobbet("ci.yml", _jobbet_och_steget_som_soker_kommentaren()[0])

    assert jobbet["permissions"]["pull-requests"] == "write", jobbet.get("permissions")


@pytest.mark.scenario("002", "us5_s14")
def test_002_us5_s14_bocka_av_skriver_historiken_fore_commiten() -> None:
    kommandona = _stegens_kommandon(_jobbet("bocka-av.yml", "bocka-av"))

    assert "scripts/matt.py" in kommandona, kommandona
    assert kommandona.index("scripts/matt.py") < kommandona.index("git commit"), kommandona


# --- Kommentaren när artefakten saknas (T323) ----------------------------------------------
# När `tackning` fallerar innan artefakten `matt` laddas upp ska `matt_kommentar` inte bli en
# andra röd kontroll. Testet godtar två lösningar:
#
# 1. Jobbets `if` kräver en utdata från `tackning` (`needs.tackning.outputs.<namn>`) som ett
#    steg på eller efter uppladdningen av `matt` sätter, så att jobbet hoppas över utan den.
# 2. Steget som hämtar `matt` får misslyckas (`continue-on-error: true`) eller körs bara efter
#    ett steg som har sett att artefakten finns (ett `if` med `steps.`), och varje steg efter
#    hämtningen har ett `if` med `steps.`, så att de hoppas över när måtten saknas.

ARTEFAKTEN = "matt"
STEGETS_ID = re.compile(r"steps\.([\w-]+)\.")
TACKNINGENS_UTDATA = re.compile(r"needs\.tackning\.outputs\.([\w-]+)")


def _platsen_for_artefakten(stegen: list[dict[str, Any]], action: str) -> int:
    """Platsen för steget som använder `action` med artefakten `matt`."""
    platser = [
        plats
        for plats, steg in enumerate(stegen)
        if action in str(steg.get("uses", "")) and steg.get("with", {}).get("name") == ARTEFAKTEN
    ]
    assert len(platser) == 1, stegen
    return platser[0]


def _villkoret(del_av_flodet: dict[str, Any]) -> str:
    return str(del_av_flodet.get("if", ""))


def _stegets_plats(stegen: list[dict[str, Any]], stegets_id: str) -> int:
    platser = [plats for plats, steg in enumerate(stegen) if steg.get("id") == stegets_id]
    return platser[0] if platser else -1


def _utdatan_satts_efter_uppladdningen(namn: str) -> bool:
    """Sant när utdatan `namn` i `tackning` kommer från ett steg på eller efter uppladdningen."""
    tackning = _jobbet("ci.yml", "tackning")
    traff = STEGETS_ID.search(str(tackning.get("outputs", {}).get(namn, "")))
    if traff is None:
        return False
    uppladdningen = _platsen_for_artefakten(tackning["steps"], "actions/upload-artifact")
    return _stegets_plats(tackning["steps"], traff.group(1)) >= uppladdningen


def _jobbet_hoppas_over_utan_matten(jobbet: dict[str, Any]) -> bool:
    """Lösning 1: jobbets villkor kräver en utdata som sätts när artefakten finns."""
    namnen = TACKNINGENS_UTDATA.findall(_villkoret(jobbet))
    return any(_utdatan_satts_efter_uppladdningen(namn) for namn in namnen)


def _hamtningen_far_sakna_artefakten(hamtningen: dict[str, Any]) -> bool:
    return hamtningen.get("continue-on-error") is True or "steps." in _villkoret(hamtningen)


def _stegen_hoppas_over_utan_matten(jobbet: dict[str, Any]) -> bool:
    """Lösning 2: hämtningen får sakna artefakten, och stegen efter den är villkorade."""
    stegen = jobbet["steps"]
    plats = _platsen_for_artefakten(stegen, "actions/download-artifact")
    efter = stegen[plats + 1 :]
    villkorade = all("steps." in _villkoret(steg) for steg in efter)
    return _hamtningen_far_sakna_artefakten(stegen[plats]) and villkorade


def test_kommentaren_blir_inte_rod_nar_tackning_fallerade_fore_artefakten() -> None:
    jobbet = _jobbet("ci.yml", "matt_kommentar")

    hoppas_over = _jobbet_hoppas_over_utan_matten(jobbet) or _stegen_hoppas_over_utan_matten(jobbet)

    assert hoppas_over, jobbet
