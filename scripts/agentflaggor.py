"""Flaggorna och målen i ett kommando, för hooken i en autonom session (`scripts/agentskydd.py`,
research R34).

`cp` och `ln` skriver bara till målet, så en skyddad fil får vara källan (T297, ägarens beslut
2026-12-20). `mv` ändrar också källan. Målet är det sista argumentet. Är det en katalog hamnar
källornas namn i den, så de räknas också. `ln` med bara en källa skriver länken i katalogen som
kommandot står i. Med en flagga som tar ett värde (`-t`, `-S`, `--target-directory`, `--suffix`)
går målet inte att peka ut, och då prövar hooken alla argument.

`git checkout`, `git reset` och `git restore` kan hämta sökvägar från en annan version. Vilka det
är läses ur argumenten (`fran_en_annan_version`, T408).

Skriptet använder bara standardbiblioteket och körs med datorns egen `python3`.
"""

# Datorns egen `python3` på macOS är 3.9.
from __future__ import annotations

import os
import re
from dataclasses import dataclass

KORT_FLAGGA = re.compile(r"-[A-Za-z]+")
# Målkatalogen direkt efter flaggan: `--target-directory=x`, `--target=x`, `-tx` och `-rtx`.
MALKATALOG = re.compile(r"(?:--t[^=]*=|-[A-Za-z]*?t)(.+)", re.DOTALL)
KOPIERAR = frozenset({"cp", "ln"})
# Versionen för `git restore`: `--source=x`, `-sx` och `-Wsx`. Utan värde är den nästa ord.
KALLVERSION = re.compile(r"--so[a-z]*(?:=(?P<lang>.*))?|-[A-Za-z]*?s(?P<kort>.*)", re.DOTALL)
GIT_FLAGGOR_MED_VARDE = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace"})
GIT_TVANG = frozenset({"--force", "--force-with-lease", "--force-if-includes", "--mirror"})
GIT_TAR_BORT = frozenset({"--delete", "--prune"})
GIT_HAMTAR = frozenset({"checkout", "restore", "reset"})
SAMMA_VERSION = frozenset({"HEAD", "@"})
PEKAR_PA_KATALOG = frozenset({".", ".."})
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


def malkataloger(argument: list[str]) -> list[str]:
    """Målkatalogerna som står i samma ord som flaggan."""
    traffar = [MALKATALOG.fullmatch(ett) for ett in argument]
    return [traff[1] for traff in traffar if traff]


def har_flagga_med_varde(argument: list[str]) -> bool:
    """Sant om `mv`, `cp` eller `ln` har en flagga som tar ett värde och kan flytta målet."""
    korta = KOPIERAR_KORTA_MED_VARDE & set(korta_flaggor(argument))
    langa = [ett for ett in langa_flaggor(argument) if ett.startswith(KOPIERAR_LANGA_MED_VARDE)]
    return any((korta, langa, malkataloger(argument)))


def _namnet(sokvag: str) -> str:
    return os.path.basename(sokvag.rstrip("/"))


@dataclass(frozen=True)
class Flytt:
    """Sökvägarna i ett `mv`, `cp` eller `ln`."""

    kallorna: list[str]
    malet: list[str]  # tomt när `ln` bara har en källa
    # Varje källa och dess namn i målet, som gäller när målet är en katalog.
    namnen_i_malet: list[tuple[str, str]]


def _ar_innehallet(kallan: str) -> bool:
    """Sant för `src/.`, `src/..` och `src/`, där `cp` kopierar innehållet i katalogen."""
    return kallan.endswith("/") or _namnet(kallan) in PEKAR_PA_KATALOG


def _namnet_i_malet(kallan: str, kopierar_innehall: bool) -> str:
    """Källans namn i målet, eller tom text. När innehållet i en katalog kopieras kan namnen
    vara vilka som helst, alltså `*`."""
    if kopierar_innehall and _ar_innehallet(kallan):
        return "*"
    namnet = _namnet(kallan)
    return "" if namnet in PEKAR_PA_KATALOG else namnet


def flytten(argument: list[str], kopierar_innehall: bool = False) -> Flytt | None:
    """Källorna och målet för `mv`, `cp` eller `ln`, eller None när målet inte går att peka ut.

    `.` och `..` ger inget namn i målet, utom för `cp`, som kopierar innehållet.
    """
    if har_flagga_med_varde(argument):
        return None
    operander = utan_flaggor(argument)
    delning = max(len(operander) - 1, 1)
    kallorna, malet = operander[:delning], operander[delning:]
    med_namn = [(kallan, _namnet_i_malet(kallan, kopierar_innehall)) for kallan in kallorna]
    namnen = [(kallan, os.path.join(*malet, namnet)) for kallan, namnet in med_namn if namnet]
    return Flytt(kallorna, malet, namnen)


def git_argument(enkelt: list[str]) -> list[str]:
    """Underkommandot och dess argument, utan gits egna flaggor före det (`-C`, `-c`)."""
    rest = enkelt[1:]
    while rest and rest[0].startswith("-"):
        rest = rest[2:] if rest[0] in GIT_FLAGGOR_MED_VARDE else rest[1:]
    return rest


def tvingar_push(argument: list[str]) -> bool:
    tvang = GIT_TVANG & langa_flaggor(argument) or "f" in korta_flaggor(argument)
    return bool(tvang) or any(ett.startswith("+") for ett in argument)


def push_tar_bort(argument: list[str]) -> bool:
    tar_bort = GIT_TAR_BORT & langa_flaggor(argument) or "d" in korta_flaggor(argument)
    return bool(tar_bort) or any(ett.startswith(":") for ett in argument)


def _galler_hela_worktreen(flaggor: list[str]) -> bool:
    """Sant när git inte får sökvägarna som argument: de står i en fil, eller väljs med `-p`."""
    langa = any(ett.startswith(("--pathspec-fr", "--patc")) for ett in flaggor)
    return langa or "p" in korta_flaggor(flaggor)


def _kallversioner(argument: list[str]) -> list[str]:
    """Versionerna som `git restore` hämtar från. Utan `--source` är det indexet eller HEAD."""
    versioner = []
    for plats, ett in enumerate(argument):
        traff = KALLVERSION.fullmatch(ett)
        if traff:
            nasta = "".join(argument[plats + 1 : plats + 2])
            versioner.append(traff["lang"] or traff["kort"] or nasta)
    return versioner


def _hamtade(fria: list[str], sokvagar: list[str]) -> tuple[list[str], list[str]]:
    """Versionen och sökvägarna för `git checkout` och `reset`, som har versionen först. Utan
    `--` kan det första ordet vara en sökväg, men finns det fler räknas det som en version."""
    har_sokvagar = bool(sokvagar) or len(fria) > 1
    return (fria[:1], [*fria[1:], *sokvagar]) if har_sokvagar else ([], [])


def fran_en_annan_version(underkommando: str, argument: list[str]) -> list[str]:
    """Sökvägarna som `git checkout`, `reset` eller `restore` hämtar från en annan version än
    HEAD och indexet. `checkout -b` byter gren och hämtar inget."""
    delning = argument.index("--") if "--" in argument else len(argument)
    fore, sokvagar = argument[:delning], argument[delning + 1 :]
    byter_gren = underkommando == "checkout" and bool({"b", "B"} & set(korta_flaggor(fore)))
    if underkommando not in GIT_HAMTAR or byter_gren:
        return []
    # `-` är grenen som var utcheckad förut.
    fria = [ett for ett in fore if ett == "-" or not ett.startswith("-")]
    fria += ["."] if _galler_hela_worktreen(fore) else []
    if underkommando == "restore":
        versioner, sokvagar = _kallversioner(fore), [*fria, *sokvagar]
    else:
        versioner, sokvagar = _hamtade(fria, sokvagar)
    return [] if set(versioner) <= SAMMA_VERSION else sokvagar
