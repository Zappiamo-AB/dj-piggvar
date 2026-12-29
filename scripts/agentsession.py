"""Det som hookarna i en autonom agentsession delar (research R34, T197 och T198): platsen
som starten bestämmer, tidsgränsen, anropet från Claude Code och revisionsspåret.

**Revisionsspåret** är en loggfil utanför worktreen med en rad JSON per beslut: tid, session,
verktyg, tillåtet eller nekat, regel, anropet i korthet och frågan till ägaren, och subagentens
id och typ när anropet kommer från en subagent (`subagent` och `subagenttyp`, T298). Hookarna körs i
sandlådan, så sessionen kan själv skriva i filen. Loggen är underlag för att justera reglerna,
inte ett bevis.

Används av `scripts/agentskydd.py` (hooken före varje verktygsanrop) och `scripts/agentstopp.py`
(Stop-hooken). Skriptet använder bara standardbiblioteket och körs med datorns egen `python3`.
"""

# Datorns egen `python3` på macOS är 3.9.
from __future__ import annotations

import json
import signal
import sys
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

GRANS_MINUTER = 30
NEKA = 2
ANROP_LANGD = 500
ANROPSFALT = ("command", "file_path", "notebook_path")
# Fälten som Claude Code sätter i hookens indata när anropet kommer från en subagent (T298),
# och nycklarna de får i revisionsspåret.
SUBAGENTENS_FALT = (("agent_id", "subagent"), ("agent_type", "subagenttyp"))
OLASLIG_SESSION = "sessionens worktree eller starttid går inte att läsa"


@dataclass(frozen=True)
class Plats:
    """Det som starten bestämmer och som står i hookkommandona, inte i miljön."""

    worktree: str
    start: str  # sekunder sedan 1970, som text
    logg: str  # revisionsspåret, en fil utanför worktreen


def starttid(text: str) -> float | None:
    try:
        return float(text)
    except ValueError:
        return None


def sekunder_kvar(plats: Plats, nu: float) -> float | None:
    """Tiden som är kvar till gränsen, noll eller mindre när tiden är slut. None om platsen
    inte går att läsa: worktreen ska vara en hel sökväg och starttiden ett tal."""
    borjade = starttid(plats.start)
    if borjade is None or not plats.worktree.startswith("/"):
        return None
    return borjade + GRANS_MINUTER * 60 - nu


class TogForLangTid(Exception):
    """Det som stod i `tidsgrans` blev inte klart i tid."""


def _avbryt(_signal: int, _ram: object) -> None:
    raise TogForLangTid


@contextmanager
def tidsgrans(sekunder: int) -> Iterator[None]:
    """Avbryter det som står i `with`-satsen med `TogForLangTid` efter så många sekunder.
    Signalhanteraren och klockan från tidigare gäller igen efteråt."""
    hanteraren = signal.signal(signal.SIGALRM, _avbryt)
    klockan = signal.setitimer(signal.ITIMER_REAL, sekunder)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, hanteraren)
        signal.setitimer(signal.ITIMER_REAL, *klockan)


def las_anrop() -> dict[str, Any]:
    """Anropet från standard in, eller ett tomt anrop (som nekas) om det inte går att läsa."""
    try:
        anrop = json.load(sys.stdin)
    except ValueError:
        return {}
    return anrop if isinstance(anrop, dict) else {}


def i_korthet(anrop: Mapping[str, Any]) -> str:
    """Kommandot eller filen i anropet, kortat. Tom text om anropet inte har något av dem."""
    indata = anrop.get("tool_input")
    if not isinstance(indata, dict):
        return ""
    return next((str(indata[ett]) for ett in ANROPSFALT if ett in indata), "")[:ANROP_LANGD]


def subagenten(anrop: Mapping[str, Any]) -> dict[str, str]:
    """Subagentens id och typ, de av dem som finns i anropet (T298). Tomt för huvudsessionen."""
    return {nyckel: str(anrop[falt]) for falt, nyckel in SUBAGENTENS_FALT if falt in anrop}


def rad(anrop: Mapping[str, Any], verktyg: str, tillatet: bool, regel: str) -> dict[str, str]:
    """En rad i revisionsspåret, utan frågan. Subagentens id och typ står sist när de finns."""
    raden = {
        # `time` och inte `datetime.UTC`, som saknas i datorns Python 3.9.
        "tid": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time())),
        "session": str(anrop.get("session_id", "")),
        "verktyg": verktyg,
        "beslut": "tillåtet" if tillatet else "nekat",
        "regel": regel,
        "anrop": i_korthet(anrop),
        "fraga": "",
    }
    return raden | subagenten(anrop)


def skriv_rad(logg: str, raden: Mapping[str, str]) -> bool:
    """Lägger raden sist i revisionsspåret. Falskt om den inte gick att skriva."""
    if not logg.startswith("/"):
        return False
    try:
        with Path(logg).open("a", encoding="utf-8") as fil:
            fil.write(json.dumps(raden, ensure_ascii=False) + "\n")
    except OSError:
        return False
    return True


def ar_fraga(text: str) -> bool:
    """Sant om raden i revisionsspåret är en fråga till ägaren."""
    try:
        raden = json.loads(text)
    except ValueError:
        return False
    return isinstance(raden, dict) and bool(raden.get("fraga"))


def har_fragat(logg: str) -> bool:
    """Sant om sessionen har ställt en fråga till ägaren med kommandot `fraga`."""
    try:
        rader = Path(logg).read_text(encoding="utf-8").splitlines()
    except OSError:
        return False
    return any(ar_fraga(text) for text in rader)
