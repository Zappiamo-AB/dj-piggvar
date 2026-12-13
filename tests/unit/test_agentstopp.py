"""Stop-hooken i en autonom session (research R34, *Så slutar en session*, T198)."""

import io
import json
import shlex
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import agentsession
import agentskydd
import agentstopp as skript

MINUT = 60.0


@pytest.fixture
def projekt(tmp_path: Path) -> Path:
    """En worktree. Revisionsspåret ligger bredvid den."""
    rot = tmp_path / "worktree"
    rot.mkdir()
    return rot.resolve()


def _logg(projekt: Path) -> Path:
    return projekt.parent / "revisionsspar.jsonl"


def _rader(projekt: Path) -> list[dict[str, Any]]:
    return [json.loads(rad) for rad in _logg(projekt).read_text(encoding="utf-8").splitlines()]


# --- Stop-hooken ---------------------------------------------------------------------------

GRON = ("sh", "-c", "echo allt gick bra")
ROD = ("sh", "-c", "for n in $(seq 1 100); do echo rad $n; done; echo FAILED test_pris; exit 2")


def _stopp(
    projekt: Path, monkeypatch: pytest.MonkeyPatch, kontroll: tuple[str, ...], minuter: float = 5
) -> int:
    """Stop-hooken så många minuter in i sessionen, med `kontroll` i stället för `make check`."""
    borjade = time.time() - minuter * MINUT
    monkeypatch.setattr(skript, "KONTROLL", kontroll)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": "abc-123"})))
    return skript.main(["stopp", str(projekt), str(borjade), str(_logg(projekt))])


def _markerar(projekt: Path) -> tuple[str, ...]:
    """En kontroll som lämnar en fil efter sig, så att testet ser om den kördes."""
    return ("touch", str(projekt.parent / "kontrollen-kordes"))


def _kontrollen_kordes(projekt: Path) -> bool:
    return (projekt.parent / "kontrollen-kordes").exists()


def test_sessionen_far_sluta_nar_make_check_ar_gron(
    projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _stopp(projekt, monkeypatch, GRON) == 0
    (rad,) = _rader(projekt)
    assert rad["session"] == "abc-123"
    assert rad["verktyg"] == "Stop"
    assert rad["beslut"] == "tillåtet"
    assert rad["regel"] == "make check är grön"


def test_kontrollen_ar_make_check_i_worktreen(
    projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert skript.KONTROLL == ("make", "check")
    (projekt / "Makefile").write_text("check:\n\ttouch kordes-har\n", encoding="utf-8")
    monkeypatch.chdir(projekt.parent)
    assert _stopp(projekt, monkeypatch, skript.KONTROLL) == 0
    assert (projekt / "kordes-har").exists()


def test_sessionen_far_inte_sluta_nar_make_check_ar_rod(
    projekt: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _stopp(projekt, monkeypatch, ROD) == 2
    besked = capsys.readouterr().err
    assert "make check är röd" in besked
    assert "FAILED test_pris" in besked
    assert "rad 1\n" not in besked, "bara slutet av utskriften visas"
    assert "python3 scripts/agentskydd.py fraga '<frågan>'" in besked
    (rad,) = _rader(projekt)
    assert rad["beslut"] == "nekat"
    assert rad["regel"] == "make check är röd"


def test_efter_en_fraga_far_sessionen_sluta_pa_rott(
    projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fraga = {**agentsession.rad({}, "Bash", True, ""), "fraga": "Ska priset ändras?"}
    assert agentsession.skriv_rad(str(_logg(projekt)), fraga)
    assert _stopp(projekt, monkeypatch, _markerar(projekt)) == 0
    assert not _kontrollen_kordes(projekt)
    assert _rader(projekt)[-1]["regel"] == "fråga till ägaren"


def test_rader_som_inte_gar_att_lasa_ar_ingen_fraga(
    projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _logg(projekt).write_text('inte json\n[]\n{"fraga": ""}\n', encoding="utf-8")
    assert _stopp(projekt, monkeypatch, ROD) == 2


def test_nar_tiden_ar_slut_far_sessionen_sluta_utan_make_check(
    projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _stopp(projekt, monkeypatch, _markerar(projekt), minuter=30) == 0
    assert not _kontrollen_kordes(projekt)
    assert _rader(projekt)[-1]["regel"] == "tiden är slut"


def test_make_check_avbryts_nar_tiden_tar_slut(
    projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Kontrollen och det den har startat stoppas, och sessionen får lämna över."""
    efterat = projekt.parent / "levde-vidare"
    langsam = ("sh", "-c", f"(sleep 1; touch {shlex.quote(str(efterat))}) & wait")
    assert _stopp(projekt, monkeypatch, langsam, minuter=30 - 0.2 / 60) == 0
    assert _rader(projekt)[-1]["regel"] == "tiden är slut"
    assert not efterat.exists(), "hooken väntade inte på kontrollen"
    time.sleep(1.2)
    assert not efterat.exists(), "det kontrollen startade stoppades också"


@pytest.mark.parametrize("start", ["", "nyss"])
def test_stop_hooken_slapper_inte_igenom_nar_starttiden_inte_gar_att_lasa(
    start: str, projekt: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(skript, "KONTROLL", _markerar(projekt))
    monkeypatch.setattr(sys, "stdin", io.StringIO("{}"))
    assert skript.main(["stopp", str(projekt), start, str(_logg(projekt))]) == 2
    assert not _kontrollen_kordes(projekt)
    besked = capsys.readouterr().err
    assert "starttid" in besked
    assert "make check" not in besked, "kontrollen kördes aldrig, så beskedet nämner den inte"


@pytest.mark.parametrize(
    "argument", [[], ["stopp"], ["stopp", "/w", "1"], ["hook", "/w", "1", "/l"]]
)
def test_fel_argument_later_inte_sessionen_sluta(argument: list[str]) -> None:
    assert skript.main(argument) == 2


def test_stop_hooken_slapper_igenom_pa_gront_aven_utan_revisionsspar(
    projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Loggen styr inte om sessionen får sluta. Det gör `make check`."""
    monkeypatch.setattr(skript, "KONTROLL", GRON)
    monkeypatch.setattr(sys, "stdin", io.StringIO("{}"))
    saknas = str(projekt.parent / "saknas" / "spar.jsonl")
    assert skript.main(["stopp", str(projekt), str(time.time()), saknas]) == 0


def test_stop_kommandot_fran_installningarna_gar_att_kora(projekt: Path) -> None:
    """Hela kedjan för Stop-hooken, med en Makefile vars `check` är röd och sedan grön."""
    plats = agentsession.Plats(str(projekt), str(int(time.time())), str(_logg(projekt)))
    installningar = agentskydd.installningar(Path(agentskydd.__file__).resolve(), plats)
    kommando = str(installningar["hooks"]["Stop"][0]["hooks"][0]["command"])
    kommando = kommando.replace("/usr/bin/python3", shlex.quote(sys.executable), 1)
    (projekt / "Makefile").write_text("check:\n\ttest -f klar\n", encoding="utf-8")

    def kor() -> int:
        skal = ["/bin/sh", "-c", kommando]
        return subprocess.run(skal, input="{}", text=True, check=False).returncode

    assert kor() == 2
    (projekt / "klar").touch()
    assert kor() == 0
