"""Stop-hooken i en autonom agentsession (research R34 punkt 4 och *Så slutar en session*, T198).

Claude Code kör skriptet när sessionen vill sluta. Det svarar 0 när sessionen får sluta och 2
när den ska fortsätta, med skälet på standard fel. Sessionen får sluta på ett av tre sätt:

1. **Grön**: `make check` i worktreen går igenom.
2. **Fråga till ägaren**: revisionsspåret har en fråga, ställd med
   `python3 scripts/agentskydd.py fraga '<frågan>'`. Då körs inte `make check`.
3. **Tiden är slut**: 30 minuter har gått. En `make check` som pågår då avbryts.

Starten kopplar in skriptet från klonen av `main` med inställningarna från
`scripts/agentskydd.py installningar`. Beslutet skrivs i revisionsspåret
(`scripts/agentsession.py`). Skriptet använder bara standardbiblioteket och körs med datorns
egen `python3`.
"""

# Datorns egen `python3` på macOS är 3.9.
from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass

from agentsession import (
    NEKA,
    OLASLIG_SESSION,
    Plats,
    har_fragat,
    las_anrop,
    rad,
    sekunder_kvar,
    skriv_rad,
)

KONTROLL: tuple[str, ...] = ("make", "check")
SISTA_RADER = 40
TIDEN_SLUT = "tiden är slut"
HAR_FRAGAT = "fråga till ägaren"
GRON = "make check är grön"
ROD = "make check är röd"
EFTER_ROD = (
    "Rätta felen och kör make check igen. Går det inte utan ägaren (docs/autonomt.md): kör "
    "python3 scripts/agentskydd.py fraga '<frågan>' (enkla citattecken, ingen backtick), "
    "pusha det som är gjort och öppna ett utkast till PR med frågan överst"
)
EFTER_ANNAT = (
    "Hookkommandot från starten är trasigt, och det går inte att rätta i sessionen. Pusha "
    "det som är gjort och gör inget mer. Sessionen stoppas när tiden är slut"
)


@dataclass(frozen=True)
class Slut:
    """Stop-hookens beslut: om sessionen får sluta, och regeln bakom."""

    far_sluta: bool
    regel: str
    utskrift: str = ""  # slutet av utskriften från `make check` när den är röd


def kor_kontrollen(worktree: str, sekunder: float) -> tuple[int | None, str]:
    """Kör `make check` i worktreen. Svarar med slutkoden och slutet av utskriften, eller
    med None som slutkod om kontrollen inte hann klart på den tid som är kvar.

    Utskriften går till en fil och inte till ett rör, och kontrollen får en egen
    processgrupp. Då går den att avbryta tillsammans med allt den har startat.
    """
    with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as utskrift:
        kontroll = subprocess.Popen(
            KONTROLL,
            cwd=worktree,
            stdin=subprocess.DEVNULL,
            stdout=utskrift,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            slutkod = kontroll.wait(timeout=sekunder)
        except subprocess.TimeoutExpired:
            os.killpg(kontroll.pid, signal.SIGKILL)
            kontroll.wait()
            return None, ""
        utskrift.seek(0)
        return slutkod, "".join(utskrift.readlines()[-SISTA_RADER:])


def slut_efter_kontrollen(worktree: str, sekunder: float) -> Slut:
    slutkod, utskrift = kor_kontrollen(worktree, sekunder)
    if slutkod is None:
        return Slut(True, TIDEN_SLUT)
    if slutkod == 0:
        return Slut(True, GRON)
    return Slut(False, ROD, utskrift)


def slutet(plats: Plats, nu: float) -> Slut:
    """Om sessionen får sluta: på grönt, efter en fråga till ägaren eller när tiden är slut."""
    kvar = sekunder_kvar(plats, nu)
    if kvar is None:
        return Slut(False, OLASLIG_SESSION)
    if kvar <= 0:
        return Slut(True, TIDEN_SLUT)
    if har_fragat(plats.logg):
        return Slut(True, HAR_FRAGAT)
    return slut_efter_kontrollen(plats.worktree, kvar)


def provar_slutet(plats: Plats) -> int:
    """Läser Stop-händelsen på standard in och svarar 0 eller 2. Loggen avgör inte om
    sessionen får sluta, så en rad som inte går att skriva ändrar inte svaret."""
    anrop = las_anrop()
    slut = slutet(plats, time.time())
    skriv_rad(plats.logg, rad(anrop, "Stop", slut.far_sluta, slut.regel))
    if slut.far_sluta:
        return 0
    efter = EFTER_ROD if slut.regel == ROD else EFTER_ANNAT
    besked = f"Stoppat av agentskyddet: {slut.regel}. {efter}."
    print(f"{besked}\n{slut.utskrift}", file=sys.stderr)
    return NEKA


def main(argument: list[str]) -> int:
    """`stopp <worktree> <start> <logg>`. Allt annat svarar 2, så att en felskriven hook
    inte låter sessionen sluta."""
    if argument[:1] == ["stopp"] and len(argument) == 4:
        return provar_slutet(Plats(*argument[1:]))
    print("agentstopp: stopp <worktree> <start> <logg>", file=sys.stderr)
    return NEKA


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
