"""Gränserna för vad hooken prövar: klamrar som inte går att pröva och tiden som prövningen får
ta (research R34 punkt 3, T408). Går ett kommando inte att pröva nekas det. Proven för vad ett
mönster kan träffa står i test_jokertecken.py.
"""

from __future__ import annotations

import io
import json
import signal
import sys
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import agentsession
import agentskydd as skript


def _klamrar(antal: int) -> str:
    """Klamrar med så många alternativ: `{a0,a1,...}`."""
    return "{" + ",".join(f"a{nummer}" for nummer in range(antal)) + "}"


SEXTIOFYRA = _klamrar(64)
FOR_MANGA = _klamrar(65)
DJUPT = "{" * 1001 + "a" + "}" * 1001


@pytest.fixture
def projekt(tmp_path: Path) -> Path:
    """En tom worktree."""
    rot = tmp_path.resolve() / "worktree"
    rot.mkdir()
    return rot


def _bash(kommando: str, projekt: Path) -> str | None:
    session = skript.Session(projekt=projekt, katalog=projekt, tiden_ar_slut=False)
    anrop = {"tool_name": "Bash", "tool_input": {"command": kommando}}
    return skript.skal_att_neka_anrop(anrop, session)


def _nekas_med_fraga(kommando: str, projekt: Path) -> None:
    skal = _bash(kommando, projekt)
    assert skal is not None
    assert "fråga ägaren" in skal


# --- Klamrar som inte går att pröva ----------------------------------------------------------


@pytest.mark.parametrize(
    "ordet",
    [
        pytest.param(f"src/{FOR_MANGA}.py", id="fler an 64 alternativ"),
        pytest.param("src/{a,b}{c,d}{e,f}{g,h}{i,j}{k,l}{m,n}", id="128 kombinationer"),
        pytest.param("src/{a,b", id="en klammer som inte stangs"),
        pytest.param("src/a,b}", id="en klammer som inte oppnas"),
        pytest.param(f"src/{DJUPT}", id="mycket djup nastling"),
    ],
)
def test_klamrar_som_inte_gar_att_prova_nekas(ordet: str, projekt: Path) -> None:
    _nekas_med_fraga(f"rm {ordet}", projekt)


@pytest.mark.parametrize(
    "kommando",
    [
        pytest.param(f"rm src/{SEXTIOFYRA}.py", id="64 alternativ"),
        pytest.param(f"git commit -m 'docs: {FOR_MANGA}'", id="git commit"),
        pytest.param(f"gh api repos/x/y/pulls -f body='{FOR_MANGA}'", id="gh api"),
        pytest.param("sed -i '' 's/{/x/' src/a.py", id="sed"),
    ],
)
def test_text_med_klamrar_och_sokvagar_inom_gransen_gar(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is None


@pytest.mark.parametrize("fore", ["", "env ", "LC_ALL=C "])
def test_ett_programnamn_i_klamrar_som_inte_gar_att_prova_nekas(fore: str, projekt: Path) -> None:
    _nekas_med_fraga(f"{fore}{FOR_MANGA} src/a.py", projekt)


def test_ett_skal_i_klamrar_provas_som_ett_skal(projekt: Path) -> None:
    _nekas_med_fraga("{bash,-c,'rm config/prisregler.toml'}", projekt)


def test_en_adress_till_gh_provas_ocksa_med_klamrar_som_ar_kvar(projekt: Path) -> None:
    assert _bash("gh api -X PUT 'repos/x/y/pulls/1/merge?{,'", projekt) is not None


# --- Omdirigeringar --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "kommando",
    [
        "echo x > config/{egen,prisregler}.toml",
        "cp src/a dist/ > {a,config/prisregler.toml}",
        "cp src/Makefile . > {a,b}",
        f"echo x > {FOR_MANGA}",
    ],
)
def test_klamrar_i_malet_for_en_omdirigering_provas(kommando: str, projekt: Path) -> None:
    _nekas_med_fraga(kommando, projekt)


@pytest.mark.parametrize("kommando", ["cp src/a dist/ > {a,b}", "echo x > dist/{a,b}.txt"])
def test_oskyddade_klamrar_i_en_omdirigering_gar(kommando: str, projekt: Path) -> None:
    assert _bash(kommando, projekt) is None


# --- Prövningens tid -------------------------------------------------------------------------


@pytest.fixture
def aterstalld_klocka() -> Iterator[None]:
    """Ger tillbaka signalhanteraren och klockan, som pytest-timeout också använder."""
    hanteraren = signal.getsignal(signal.SIGALRM)
    kvar, intervall = signal.getitimer(signal.ITIMER_REAL)
    yield
    signal.signal(signal.SIGALRM, hanteraren)
    signal.setitimer(signal.ITIMER_REAL, kvar, intervall)


@pytest.mark.usefixtures("aterstalld_klocka")
def test_tidsgransen_avbryter_det_som_tar_for_lang_tid() -> None:
    borjade = time.monotonic()
    with pytest.raises(agentsession.TogForLangTid), agentsession.tidsgrans(1):
        time.sleep(10)
    assert time.monotonic() - borjade < 5


def _tidigare_hanterare(_signal: int, _ram: object) -> None:
    """Står för den som pytest-timeout har satt."""


@pytest.mark.usefixtures("aterstalld_klocka")
def test_tidsgransen_aterstaller_den_tidigare_hanteraren_och_klockan() -> None:
    signal.signal(signal.SIGALRM, _tidigare_hanterare)
    signal.setitimer(signal.ITIMER_REAL, 1000)
    with agentsession.tidsgrans(60):
        assert signal.getitimer(signal.ITIMER_REAL)[0] <= 60
    assert signal.getsignal(signal.SIGALRM) is _tidigare_hanterare
    assert 900 < signal.getitimer(signal.ITIMER_REAL)[0] <= 1000


@pytest.mark.usefixtures("aterstalld_klocka")
def test_tidsgransen_stanger_av_sin_klocka_nar_ingen_gick_fore() -> None:
    signal.setitimer(signal.ITIMER_REAL, 0)
    with agentsession.tidsgrans(60):
        assert signal.getitimer(signal.ITIMER_REAL)[0] > 0
    assert signal.getitimer(signal.ITIMER_REAL)[0] == 0


def _tar(sekunder: float) -> Callable[[object, object], None]:
    """Står för ett steg i hooken som tar så lång tid och inte hittar något."""
    return lambda _anrop, _session: time.sleep(sekunder)


def _kor_hooken(projekt: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[int, dict[str, str]]:
    """Hookens svar på `git status` med en sekunds gräns, och raden i revisionsspåret."""
    logg = projekt.parent / "revisionsspar.jsonl"
    anrop = {"tool_name": "Bash", "tool_input": {"command": "git status"}, "cwd": str(projekt)}
    monkeypatch.setattr(skript, "PROVNING_TIDSGRANS", 1)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(anrop)))
    svaret = skript.main(["hook", str(projekt), str(int(time.time())), str(logg)])
    (raden,) = logg.read_text(encoding="utf-8").splitlines()
    return svaret, json.loads(raden)


@pytest.mark.usefixtures("aterstalld_klocka")
@pytest.mark.parametrize("steget", ["skal_att_neka_anrop", "fragan_i_anropet"])
def test_hooken_nekar_och_loggar_ett_anrop_som_tar_for_lang_tid(
    steget: str,
    projekt: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(skript, steget, _tar(10))
    borjade = time.monotonic()
    svaret, raden = _kor_hooken(projekt, monkeypatch)
    assert time.monotonic() - borjade < 5
    assert svaret == 2
    assert skript.TOG_FOR_LANG_TID in capsys.readouterr().err
    assert raden["regel"] == skript.TOG_FOR_LANG_TID


@pytest.mark.usefixtures("aterstalld_klocka")
def test_provningen_och_fragan_delar_pa_tiden(
    projekt: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(skript, "skal_att_neka_anrop", _tar(0.7))
    monkeypatch.setattr(skript, "fragan_i_anropet", _tar(0.7))
    svaret, raden = _kor_hooken(projekt, monkeypatch)
    assert svaret == 2
    assert raden["regel"] == skript.TOG_FOR_LANG_TID


def test_hooken_hinner_svara_innan_claude_code_avbryter_den() -> None:
    assert skript.HOOK_TIDSGRANS > skript.PROVNING_TIDSGRANS
