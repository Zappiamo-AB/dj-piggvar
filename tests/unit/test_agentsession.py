"""Revisionsspåret och frågan till ägaren i en autonom session (research R34, T198).

Raderna skrivs av hooken före varje verktygsanrop (`scripts/agentskydd.py`) med
`scripts/agentsession.py`.
"""

import io
import json
import sys
import time
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import agentsession
import agentskydd as skript

START = 1_000_000.0
MINUT = 60.0


@pytest.fixture
def projekt(tmp_path: Path) -> Path:
    """En worktree. Revisionsspåret ligger bredvid den."""
    rot = tmp_path / "worktree"
    (rot / "infra").mkdir(parents=True)
    return rot.resolve()


def _logg(projekt: Path) -> Path:
    return projekt.parent / "revisionsspar.jsonl"


def _rader(projekt: Path) -> list[dict[str, Any]]:
    return [json.loads(rad) for rad in _logg(projekt).read_text(encoding="utf-8").splitlines()]


def _kor(anrop: object, projekt: Path, monkeypatch: pytest.MonkeyPatch) -> int:
    """Hooken fem minuter in i sessionen, med anropet på standard in."""
    text = anrop if isinstance(anrop, str) else json.dumps(anrop)
    monkeypatch.setattr(skript.time, "time", lambda: START + 5 * MINUT)
    monkeypatch.setattr(sys, "stdin", io.StringIO(text))
    return skript.main(["hook", str(projekt), str(int(START)), str(_logg(projekt))])


# Former som kör något annat än worktreens skript (förgranskningen av #82).
INTE_KOMMANDOT_FRAGA = (
    "python3 src/agentskydd.py fraga x",
    "PYTHONPATH=tmp python3 scripts/agentskydd.py fraga x",
    "python3 \"-cimport os; os.system('make dev')\" scripts/agentskydd.py fraga x",
    "python3 -I scripts/agentskydd.py fraga x",
    "uv run python scripts/agentskydd.py fraga x",
    "cd src && python3 scripts/agentskydd.py fraga x",
    "/tmp/python3 scripts/agentskydd.py fraga x",
    # Skriptet är inte körbart, så utan python3 ställs ingen fråga (agentgranskningen av #82).
    "scripts/agentskydd.py fraga x",
)


def _bash(kommando: str) -> dict[str, Any]:
    return {"tool_name": "Bash", "tool_input": {"command": kommando}}


# --- Revisionsspåret -----------------------------------------------------------------------


def test_hooken_skriver_en_rad_for_ett_tillatet_anrop(
    projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    anrop = {
        "session_id": "abc-123",
        "tool_name": "Bash",
        "tool_input": {"command": "git status"},
    }
    assert _kor(anrop, projekt, monkeypatch) == 0
    assert _rader(projekt) == [
        {
            "tid": "1970-01-12T13:51:40+00:00",
            "session": "abc-123",
            "verktyg": "Bash",
            "beslut": "tillåtet",
            "regel": "",
            "anrop": "git status",
            "fraga": "",
        }
    ]


@pytest.mark.parametrize("kommando", ["git status", "git clean -n"])
def test_raden_har_subagentens_id_och_typ_nar_anropet_kommer_fran_en_subagent(
    kommando: str, projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T298: Claude Code sätter `agent_id` och `agent_type` i hookens indata för en subagent
    (research R35), så att raden inte ser ut att komma från huvudsessionen."""
    anrop = _bash(kommando) | {
        "session_id": "abc-123",
        "agent_id": "agent-7f3c",
        "agent_type": "implementerare",
    }
    _kor(anrop, projekt, monkeypatch)
    (rad,) = _rader(projekt)
    assert rad["session"] == "abc-123"
    assert rad["subagent"] == "agent-7f3c"
    assert rad["subagenttyp"] == "implementerare"


@pytest.mark.parametrize(
    ("falten", "nycklarna"),
    [
        ({}, set()),
        ({"agent_type": "implementerare"}, {"subagenttyp"}),
        ({"agent_id": "agent-7f3c"}, {"subagent"}),
    ],
)
def test_subagentens_falt_skrivs_bara_nar_de_finns_i_anropet(
    falten: dict[str, str],
    nycklarna: set[str],
    projekt: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _kor(_bash("git status") | falten, projekt, monkeypatch)
    (rad,) = _rader(projekt)
    assert {"subagent", "subagenttyp"} & set(rad) == nycklarna


def test_hooken_skriver_skalet_for_ett_nekat_anrop(
    projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    anrop = _bash("git clean -n")
    assert _kor(anrop, projekt, monkeypatch) == 2
    (rad,) = _rader(projekt)
    assert rad["beslut"] == "nekat"
    assert rad["regel"] == "git clean tar bort filer som inte går att få tillbaka"
    assert rad["anrop"] == "git clean -n"


def test_raden_har_filen_for_ett_filverktyg(projekt: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    anrop = {"tool_name": "Edit", "tool_input": {"file_path": "infra/app.py", "new_string": "x"}}
    assert _kor(anrop, projekt, monkeypatch) == 2
    (rad,) = _rader(projekt)
    assert rad["verktyg"] == "Edit"
    assert rad["anrop"] == "infra/app.py"


def test_ett_langt_kommando_kortas_i_raden(projekt: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    anrop = _bash("echo " + "x" * 5000)
    assert _kor(anrop, projekt, monkeypatch) == 0
    (rad,) = _rader(projekt)
    assert len(rad["anrop"]) == agentsession.ANROP_LANGD


def test_varje_beslut_laggs_till_sist(projekt: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for kommando in ("git status", "git clean -n", "ls"):
        _kor(_bash(kommando), projekt, monkeypatch)
    assert [rad["beslut"] for rad in _rader(projekt)] == ["tillåtet", "nekat", "tillåtet"]


def test_ett_anrop_som_inte_gar_att_lasa_far_ocksa_en_rad(
    projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _kor("inte json", projekt, monkeypatch) == 2
    (rad,) = _rader(projekt)
    assert rad["beslut"] == "nekat"
    assert rad["anrop"] == ""


@pytest.mark.parametrize("logg", ["saknas/revisionsspar.jsonl", "relativ.jsonl"])
def test_hooken_nekar_nar_revisionssparet_inte_gar_att_skriva(
    logg: str,
    projekt: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Ett beslut som inte går att spåra ska inte gälla."""
    hel = logg if logg.startswith("relativ") else str(projekt.parent / logg)
    anrop = _bash("git status")
    monkeypatch.chdir(projekt.parent)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(anrop)))
    assert skript.main(["hook", str(projekt), str(int(time.time())), hel]) == 2
    assert "revisionsspåret" in capsys.readouterr().err
    assert not (projekt.parent / "relativ.jsonl").exists()


# --- Frågan till ägaren --------------------------------------------------------------------


@pytest.mark.parametrize(
    "kommando",
    [
        "python3 scripts/agentskydd.py fraga 'Ska priset ändras?'",
        'python3 scripts/agentskydd.py fraga "Ska priset ändras?"',
        "/usr/bin/python3 scripts/agentskydd.py fraga Ska priset ändras?",
        "python3 ./scripts/agentskydd.py fraga 'Ska priset ändras?'",
        'git add -A && python3 scripts/agentskydd.py fraga "Ska priset ändras?"',
    ],
)
def test_fragan_skrivs_i_revisionssparet(
    kommando: str, projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    anrop = _bash(kommando)
    assert _kor(anrop, projekt, monkeypatch) == 0
    (rad,) = _rader(projekt)
    assert rad["fraga"] == "Ska priset ändras?"


@pytest.mark.parametrize(
    "byte",
    ["cd ..", "cd {worktree}"],
)
def test_fragan_efter_cd_till_worktreen_skrivs_aven_nar_bash_star_i_en_annan_katalog(
    byte: str, projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Bash har behållit katalogen `src` från ett tidigare anrop, och kedjan går tillbaka
    till worktreen före frågan (T300, provet i sandlådan i PR #148)."""
    (projekt / "src").mkdir()
    cd = byte.format(worktree=projekt)
    anrop = _bash(f"{cd} && python3 scripts/agentskydd.py fraga 'Ska priset ändras?'")
    anrop["cwd"] = str(projekt / "src")
    assert _kor(anrop, projekt, monkeypatch) == 0
    (rad,) = _rader(projekt)
    assert rad["fraga"] == "Ska priset ändras?"


@pytest.mark.parametrize(
    "kommando",
    [
        "echo python3 scripts/agentskydd.py fraga x",
        "python3 scripts/agentskydd.py installningar fraga x",
        "python3 scripts/annat.py fraga x",
        "python3 scripts/agentskydd.py fraga",
        "ls scripts/agentskydd.py fraga",
        *INTE_KOMMANDOT_FRAGA,
    ],
)
def test_annat_an_kommandot_fraga_ar_ingen_fraga(
    kommando: str, projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    anrop = _bash(kommando)
    assert _kor(anrop, projekt, monkeypatch) == 0
    (rad,) = _rader(projekt)
    assert rad["fraga"] == ""


def test_en_fraga_i_ett_nekat_anrop_raknas_inte(
    projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    kommando = "python3 scripts/agentskydd.py fraga x && git clean -f"
    assert _kor(_bash(kommando), projekt, monkeypatch) == 2
    (rad,) = _rader(projekt)
    assert rad["fraga"] == ""


def test_ett_filverktyg_stallar_ingen_fraga(projekt: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    anrop = {"tool_name": "Write", "tool_input": {"file_path": "src/fraga.py"}}
    assert _kor(anrop, projekt, monkeypatch) == 0
    (rad,) = _rader(projekt)
    assert rad["fraga"] == ""


def test_kommandot_fraga_visar_fragan_och_vad_agenten_gor_sedan(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert skript.main(["fraga", "Ska", "priset", "ändras?"]) == 0
    utdata = capsys.readouterr().out
    assert "Fråga till ägaren: Ska priset ändras?" in utdata
    assert "utkast" in utdata


@pytest.mark.parametrize("kommando", INTE_KOMMANDOT_FRAGA)
def test_efter_30_minuter_nekas_det_som_bara_liknar_kommandot_fraga(
    kommando: str, projekt: Path
) -> None:
    session = skript.Session(projekt=projekt, katalog=projekt, tiden_ar_slut=True)
    skal = skript.skal_att_neka_anrop(_bash(kommando), session)
    assert skal is not None
    assert "Tiden är slut" in skal


def test_efter_30_minuter_tillats_kommandot_fraga(projekt: Path) -> None:
    session = skript.Session(projekt=projekt, katalog=projekt, tiden_ar_slut=True)
    kommando = "python3 scripts/agentskydd.py fraga 'Ska priset ändras?'"
    assert skript.skal_att_neka_anrop(_bash(kommando), session) is None


# --- Platsen och tiden ----------------------------------------------------------------------


def test_tiden_som_ar_kvar_raknas_fran_starten() -> None:
    plats = agentsession.Plats("/w/gren", str(START), "/logg")
    assert agentsession.sekunder_kvar(plats, START + 29 * MINUT) == MINUT
    assert agentsession.sekunder_kvar(plats, START + 31 * MINUT) == -MINUT


@pytest.mark.parametrize(("worktree", "start"), [("/w/gren", "nyss"), ("relativ", str(START))])
def test_en_plats_som_inte_gar_att_lasa_har_ingen_tid_kvar(worktree: str, start: str) -> None:
    plats = agentsession.Plats(worktree, start, "/logg")
    assert agentsession.sekunder_kvar(plats, START) is None
