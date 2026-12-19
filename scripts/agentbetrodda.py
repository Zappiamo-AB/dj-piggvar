"""Innehållet i sessionens `.claude.json` för en autonom agentsession (research R35, T279).

Starten (`agent/i_sandladan.sh`) skriver filen innan Claude Code startar, så att Claude Code
inte frågar om välkomstdialogen och om mappen är betrodd. Både worktreen och huvudklonen
betros. Claude Code räknar subagenternas definitioner i `.claude/agents/` som komna från
huvudklonen, och kör en rolls egna hooks bara när den mappen är betrodd (research R35,
*Orsaken till att rollens hook inte körde*).

Kommandot `betrodda` i `scripts/agentskydd.py` kör `skriver_betrodda`. Skriptet använder bara
standardbiblioteket och körs med datorns egen `python3`.
"""

# Datorns egen `python3` på macOS är 3.9.
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from agentsession import NEKA


def huvudklonen(worktree: str) -> Path | None:
    """Huvudklonen för worktreen, tagen ur `git rev-parse --git-common-dir`, eller None om
    worktreen inte är ett git-repo. Git svarar med en relativ sökväg i huvudklonen själv."""
    try:
        svar = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"],
            cwd=worktree,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    if svar.returncode != 0:
        return None
    return (Path(worktree) / svar.stdout.strip()).resolve().parent


def betrodda_mappar(worktree: str, huvud: Path) -> list[str]:
    """Worktreen som den gavs, och huvudklonen om den är en annan mapp."""
    if Path(worktree).resolve() == huvud:
        return [worktree]
    return [worktree, str(huvud)]


def claude_json(worktree: str) -> dict[str, Any] | None:
    """Hela innehållet i sessionens `.claude.json`, eller None om worktreen inte är ett
    git-repo, så att ingen session startar."""
    huvud = huvudklonen(worktree)
    if huvud is None:
        return None
    projekt = {mapp: {"hasTrustDialogAccepted": True} for mapp in betrodda_mappar(worktree, huvud)}
    return {"hasCompletedOnboarding": True, "projects": projekt}


def skriver_betrodda(worktree: str) -> int:
    """Kommandot `betrodda`: skriver innehållet i `.claude.json` på standard ut och svarar 0,
    eller svarar 2 med felet på standard fel om worktreen inte är ett git-repo."""
    innehall = claude_json(worktree)
    if innehall is None:
        print(f"agentskydd: {worktree} är inte ett git-repo", file=sys.stderr)
        return NEKA
    print(json.dumps(innehall))
    return 0
