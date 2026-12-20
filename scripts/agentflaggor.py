"""Flaggorna och målen i ett kommando, för hooken i en autonom session (`scripts/agentskydd.py`,
research R34).

`cp` och `ln` skriver bara till målet, så en skyddad fil får vara källan (T297, ägarens beslut
2026-12-20). Målet är det sista argumentet. Är det en katalog hamnar källornas namn i den, så
de räknas också. `ln` med bara en källa skriver länken i katalogen som kommandot står i. Med en
flagga som tar ett värde (`-t`, `-S`, `--target-directory`, `--suffix`) går målet inte att peka
ut, och då prövar hooken alla argument.

Skriptet använder bara standardbiblioteket och körs med datorns egen `python3`.
"""

# Datorns egen `python3` på macOS är 3.9.
from __future__ import annotations

import os
import re

KORT_FLAGGA = re.compile(r"-[A-Za-z]+")
KOPIERAR = frozenset({"cp", "ln"})
KOPIERAR_KORTA_MED_VARDE = frozenset({"t", "S"})
KOPIERAR_LANGA_MED_VARDE = ("--t", "--su")


def utan_flaggor(argument: list[str]) -> list[str]:
    return [ett for ett in argument if not ett.startswith("-")]


def korta_flaggor(argument: list[str]) -> str:
    """Bokstäverna i alla korta flaggor, så att `-uf` räknas som både `-u` och `-f`."""
    return "".join(ett[1:] for ett in argument if KORT_FLAGGA.fullmatch(ett))


def langa_flaggor(argument: list[str]) -> set[str]:
    """De långa flaggorna utan värde, så att `--force-with-lease=gren` räknas som flaggan."""
    return {ett.split("=")[0] for ett in argument if ett.startswith("--")}


def har_flagga_med_varde(argument: list[str]) -> bool:
    """Sant om `cp` eller `ln` har en flagga som tar ett värde och kan flytta målet."""
    korta = KOPIERAR_KORTA_MED_VARDE & set(korta_flaggor(argument))
    langa = [ett for ett in langa_flaggor(argument) if ett.startswith(KOPIERAR_LANGA_MED_VARDE)]
    return bool(korta) or bool(langa)


def _namnet(sokvag: str) -> str:
    return os.path.basename(sokvag.rstrip("/"))


def kopians_mal(argument: list[str]) -> list[str] | None:
    """Filerna som `cp` eller `ln` kan skriva, eller None när målet inte går att peka ut."""
    if har_flagga_med_varde(argument):
        return None
    operander = utan_flaggor(argument)
    if len(operander) < 2:
        return [_namnet(kallan) for kallan in operander]
    *kallorna, malet = operander
    return [malet, *(os.path.join(malet, _namnet(kallan)) for kallan in kallorna)]
