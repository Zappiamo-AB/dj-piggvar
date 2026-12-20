"""Måtten i repot: historiken, jobbet `tackning` i CI och *Bocka av* (T292, R43 punkt 11–14).

Jobbet `tackning` väntar på `kvalitet` och `sajt`, kör grinden och skriver kommentaren med
`scripts/matt.py` (FR-017). *Bocka av* lägger till raden i `docs/matt/historik.json` före
avbockningens commit, så att raden kommer med i samma commit (FR-018).
"""

import json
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


def test_historiken_finns_i_repot_som_en_lista() -> None:
    assert isinstance(json.loads(HISTORIKEN.read_text(encoding="utf-8")), list)


def test_jobbet_tackning_vantar_pa_kvalitet_och_sajt() -> None:
    behover = _jobbet("ci.yml", "tackning")["needs"]

    assert {"kvalitet", "sajt"} <= set(behover), behover


@pytest.mark.parametrize(
    "kommandot", ["make tackningsgrind", "make kravmatrisgrind", "scripts/matt.py"]
)
def test_jobbet_tackning_kor_grinden_och_skriver_kommentaren(kommandot: str) -> None:
    assert kommandot in _stegens_kommandon(_jobbet("ci.yml", "tackning"))


def _steget_som_soker_kommentaren() -> str:
    """Kommandona i steget i jobbet `tackning` som söker kommentaren med `gh api --paginate`."""
    stegen = [str(steg.get("run", "")) for steg in _jobbet("ci.yml", "tackning")["steps"]]
    sokande = [kommandona for kommandona in stegen if "gh api --paginate" in kommandona]
    assert len(sokande) == 1, stegen
    return sokande[0]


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


def test_jobbet_tackning_far_skriva_kommentarer_pa_pr_en() -> None:
    jobbet = _jobbet("ci.yml", "tackning")

    assert jobbet["permissions"]["pull-requests"] == "write", jobbet.get("permissions")


@pytest.mark.scenario("002", "us5_s14")
def test_002_us5_s14_bocka_av_skriver_historiken_fore_commiten() -> None:
    kommandona = _stegens_kommandon(_jobbet("bocka-av.yml", "bocka-av"))

    assert "scripts/matt.py" in kommandona, kommandona
    assert kommandona.index("scripts/matt.py") < kommandona.index("git commit"), kommandona
