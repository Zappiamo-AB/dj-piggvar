"""Hooken som nekar andra läsvägar än skriptet för betrodd text (T309, spec 002 US6 scenario 4
och 5, FR-021, research R47 punkt 2).

`scripts/betrodd_text.py hook` är en PreToolUse-hook. Claude Code skickar anropet som JSON på
standard in. Hooken svarar 0 för att tillåta och 2 för att neka, med skälet på standard fel.
Funktionen `skal_att_neka(anrop)` ger skälet, eller `None` när anropet tillåts. Skälet
hänvisar till `scripts/betrodd_text.py`.

Listorna nedan är den exakta listan i R47 punkt 2: `gh`-kommandon som läser titlar, texter,
kommentarer, granskningar eller commit-meddelanden nekas, också i en kedja, och `WebFetch`
mot en issue eller PR. Kommandon som inte läser andras text tillåts.
"""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import betrodd_text as skript

ROT = Path(__file__).resolve().parents[2]
SKRIPTET = ROT / "scripts" / "betrodd_text.py"
HANVISNINGEN = "scripts/betrodd_text.py"

TILLAT = 0
NEKA = 2

REPOT = "repos/Zappiamo-AB/dj-piggvar"

NEKADE_KOMMANDON = [
    # Exemplen i scenario 4, ordagrant.
    "gh pr view 12 --comments",
    f"gh api {REPOT}/issues/12/comments",
    "gh api repos/{owner}/{repo}/issues/12/comments",
    # Utan --json.
    "gh pr view 12",
    "gh pr list",
    "gh issue view 12",
    "gh issue view 12 --comments",
    "gh issue list",
    # Med textfälten.
    "gh pr view 12 --json title",
    "gh pr view 12 --json body",
    "gh pr view 12 --json comments",
    "gh pr view 12 --json reviews",
    "gh pr view 12 --json latestReviews",
    "gh pr view 12 --json commits",
    "gh pr view 12 --json number,body",
    "gh pr list --json number,title",
    "gh issue view 12 --json title,body",
    "gh issue list --json number,title",
    # gh api mot issues, PR:er, kommentarer, granskningar, sökning och GraphQL.
    f"gh api {REPOT}/issues/12",
    f"gh api {REPOT}/pulls/12",
    f"gh api {REPOT}/pulls/12/reviews",
    f"gh api {REPOT}/pulls/12/comments",
    f"gh api {REPOT}/pulls/12/commits",
    f"gh api {REPOT}/issues/comments/34",
    f"gh api --paginate {REPOT}/issues/12/comments",
    "gh api search/issues?q=repo:Zappiamo-AB/dj-piggvar",
    "gh api graphql -f query='{ viewer { login } }'",
    # I en kedja.
    "cd /tmp && gh pr view 12 --comments",
    "gh pr view 12 --comments | head -20",
]

TILLATNA_KOMMANDON = [
    # Exemplen i scenario 5, ordagrant.
    "gh pr checks 12",
    "gh pr diff 12",
    "gh pr create --draft",
    "gh pr comment 12 --body-file f.md",
    "gh pr view 12 --json number,headRefName,isDraft",
    # Resten av listan i R47 punkt 2.
    "gh pr edit 12 --body-file f.md",
    "gh pr ready 12",
    "gh issue create --title Fel --body-file f.md",
    "gh issue comment 12 --body-file f.md",
    "gh run list",
    "gh project item-edit --id X",
    "gh label list",
    "gh pr view 12 --json state,statusCheckRollup,files,author",
    "gh pr list --json number,headRefName",
    "gh issue view 12 --json number,state",
    "gh issue list --json number,state",
    # Det som inte är gh, och skriptet självt.
    "git status",
    "uv run pytest tests/unit",
    "uv run python scripts/betrodd_text.py pr 12",
]

NEKADE_ADRESSER = [
    "https://github.com/Zappiamo-AB/dj-piggvar/issues/12",
    "https://github.com/Zappiamo-AB/dj-piggvar/pull/12",
    "https://api.github.com/repos/Zappiamo-AB/dj-piggvar/issues/12/comments",
]


def _bash(kommando: str) -> dict[str, Any]:
    return {"tool_name": "Bash", "tool_input": {"command": kommando}}


def _webfetch(adress: str) -> dict[str, Any]:
    return {"tool_name": "WebFetch", "tool_input": {"url": adress, "prompt": "Sammanfatta."}}


def _ar_nekat_med_hanvisning(skalet: str | None) -> bool:
    return skalet is not None and HANVISNINGEN in skalet


@pytest.mark.scenario("002", "us6_s4")
@pytest.mark.parametrize("kommando", NEKADE_KOMMANDON)
def test_002_us6_s4_gh_som_laser_andras_text_nekas(kommando: str) -> None:
    skalet = skript.skal_att_neka(_bash(kommando))

    assert _ar_nekat_med_hanvisning(skalet), skalet


@pytest.mark.scenario("002", "us6_s4")
@pytest.mark.parametrize("adress", NEKADE_ADRESSER)
def test_002_us6_s4_webfetch_av_en_issue_eller_pr_nekas(adress: str) -> None:
    skalet = skript.skal_att_neka(_webfetch(adress))

    assert _ar_nekat_med_hanvisning(skalet), skalet


@pytest.mark.scenario("002", "us6_s5")
@pytest.mark.parametrize("kommando", TILLATNA_KOMMANDON)
def test_002_us6_s5_gh_som_inte_laser_andras_text_tillats(kommando: str) -> None:
    assert skript.skal_att_neka(_bash(kommando)) is None


def test_webfetch_av_annat_an_issues_och_pr_er_tillats() -> None:
    assert skript.skal_att_neka(_webfetch("https://docs.github.com/en/rest")) is None


def test_andra_verktyg_tillats() -> None:
    anrop = {"tool_name": "Read", "tool_input": {"file_path": str(SKRIPTET)}}

    assert skript.skal_att_neka(anrop) is None


def _kor_hooken(anrop: dict[str, Any]) -> subprocess.CompletedProcess[str]:
    """Kör hooken som Claude Code gör, med anropet på standard in."""
    return subprocess.run(
        [sys.executable, str(SKRIPTET), "hook"],
        input=json.dumps(anrop),
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.scenario("002", "us6_s4")
def test_002_us6_s4_hooken_nekar_med_kod_2_och_hanvisar_till_skriptet() -> None:
    anrop = _bash("gh pr view 12 --comments")

    resultat = _kor_hooken(anrop)

    assert resultat.returncode == NEKA, resultat
    assert str(skript.skal_att_neka(anrop)) in resultat.stderr, resultat.stderr


DATORNS_PYTHON = Path("/usr/bin/python3")


def _kor_hooken_med_datorns_python(anrop: dict[str, Any]) -> subprocess.CompletedProcess[str]:
    """Hookarna körs med datorns `python3` (3.9), utan `uv` (T210)."""
    return subprocess.run(
        [str(DATORNS_PYTHON), str(SKRIPTET), "hook"],
        input=json.dumps(anrop),
        capture_output=True,
        text=True,
        check=False,
    )


UTAN_DATORNS_PYTHON = pytest.mark.skipif(
    not DATORNS_PYTHON.exists(), reason="datorn saknar /usr/bin/python3"
)


@UTAN_DATORNS_PYTHON
def test_hooken_nekar_med_datorns_python() -> None:
    anrop = _bash("gh pr view 12 --comments")

    resultat = _kor_hooken_med_datorns_python(anrop)

    assert resultat.returncode == NEKA, resultat.stderr
    assert str(skript.skal_att_neka(anrop)) in resultat.stderr, resultat.stderr


@UTAN_DATORNS_PYTHON
def test_hooken_tillater_med_datorns_python() -> None:
    resultat = _kor_hooken_med_datorns_python(_bash("gh pr checks 12"))

    assert resultat.returncode == TILLAT, resultat.stderr


@pytest.mark.scenario("002", "us6_s5")
def test_002_us6_s5_hooken_tillater_med_kod_0() -> None:
    resultat = _kor_hooken(_bash("gh pr checks 12"))

    assert resultat.returncode == TILLAT, resultat
