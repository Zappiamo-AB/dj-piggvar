"""Hooken som begränsar förgranskarens Bash till att läsa PR:en (research R35, T201)."""

import io
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import forgranskarskydd as skript


@pytest.mark.parametrize(
    "kommando",
    [
        "gh pr view 61 --json title,body,files",
        "gh pr diff 61",
        "gh pr checks 61",
        "git log --oneline origin/main..HEAD",
        "git diff origin/main...HEAD -- src/",
        "git show HEAD:specs/001-webbplats-pris-bokning/tasks.md",
        'gh pr view 61 --json "title,body"',
    ],
)
def test_kommandon_som_bara_laser_pr_en_tillats(kommando: str) -> None:
    assert skript.skal_att_neka(kommando) is None


@pytest.mark.parametrize(
    "kommando",
    [
        "gh pr comment 61 --body hej",
        "gh pr merge 61",
        "gh pr review 61 --approve",
        "gh api repos/Zappiamo-AB/dj-piggvar/pulls/61",
        "git push origin HEAD",
        "git commit -m fel",
        "rm -rf src",
        "uv run pytest",
        "python3 scripts/uppgifter.py nasta",
    ],
)
def test_kommandon_som_andrar_eller_kor_kod_nekas(kommando: str) -> None:
    assert skript.skal_att_neka(kommando) is not None


@pytest.mark.parametrize(
    "kommando",
    [
        "gh pr view 61; rm -rf src",
        "gh pr view 61 && git push",
        "gh pr diff 61 | sh",
        "gh pr diff 61 > fil.txt",
        "gh pr view $(git push)",
        "gh pr view `git push`",
        "gh pr view 61\ngit push",
    ],
)
def test_ett_tillatet_kommando_kan_inte_bara_med_sig_ett_annat(kommando: str) -> None:
    assert skript.skal_att_neka(kommando) is not None


def test_git_diff_far_inte_skriva_till_en_fil() -> None:
    assert skript.skal_att_neka("git diff --output=fil.txt") is not None


def test_flaggor_fore_underkommandot_nekas() -> None:
    assert skript.skal_att_neka("git -c core.pager=sh log") is not None


def test_trasiga_citattecken_nekas() -> None:
    assert skript.skal_att_neka('gh pr view "61') is not None


def test_tomt_kommando_nekas() -> None:
    assert skript.skal_att_neka("   ") is not None


def kor_hooken(monkeypatch: pytest.MonkeyPatch, kommando: str) -> int:
    anrop = {"tool_name": "Bash", "tool_input": {"command": kommando}}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(anrop)))
    return skript.main()


def test_hooken_svarar_0_for_ett_tillatet_kommando(monkeypatch: pytest.MonkeyPatch) -> None:
    assert kor_hooken(monkeypatch, "gh pr diff 61") == 0


def test_hooken_svarar_2_och_forklarar_nar_den_nekar(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert kor_hooken(monkeypatch, "git push") == 2
    assert "Förgranskaren" in capsys.readouterr().err


@pytest.mark.parametrize(
    "indata",
    [json.dumps({"tool_input": {}}), "inte json", json.dumps({"tool_input": "gh pr diff 61"})],
)
def test_hooken_nekar_nar_den_inte_kan_lasa_kommandot(
    monkeypatch: pytest.MonkeyPatch, indata: str
) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO(indata))
    assert skript.main() == 2
