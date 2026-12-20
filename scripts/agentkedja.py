"""Var ett enkelt kommando står i ett sammansatt kommando, för hooken i en autonom session
(`scripts/agentskydd.py`, research R34, T297).

Ett `cd` på översta nivån som följs av `&&` flyttar katalogen för resten av kedjan, eftersom
resten bara körs när `cd` lyckades. Efter `||` och `|` kan `cd` hoppas över eller köras i ett
eget skal medan resten körs ändå, så `cd` ska stå först eller efter `;`, `&` eller `&&`. Ett
`cd` i en parentes, med variabler framför eller som ett program (`/usr/bin/cd`) flyttar inte
katalogen för kommandona efter. När kedjan slutar kan nästa kommando stå i katalogen där den
började också, eftersom `cd` kan ha misslyckats.

Här finns också sessionen som hooken prövar ett anrop i, med katalogerna som en relativ
sökväg räknas från.

Skriptet använder bara standardbiblioteket och körs med datorns egen `python3`.
"""

# Datorns egen `python3` på macOS är 3.9.
from __future__ import annotations

import dataclasses
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from agentflaggor import utan_flaggor

SKILJETECKEN = "();<>|&"
OCH = "&&"
FORE_CD_SOM_FLYTTAR = frozenset({"", ";", "&", OCH})


@dataclass(frozen=True)
class Session:
    projekt: Path  # sessionens worktree
    katalog: Path  # katalogen som anropet körs i
    tiden_ar_slut: bool
    # Katalogerna som kommandot kan stå i efter `cd` tidigare i samma kommando.
    efter_cd: tuple[Path, ...] = ()


def kataloger(session: Session) -> list[Path]:
    """Alla kataloger som en relativ sökväg kan räknas från: anropets, och varje katalog som
    ett `cd` tidigare i kommandot kan ha lett till.

    Hooken vet oftast inte om ett `cd` gäller nästa kommando, till exempel när det står i en
    parentes. Därför läggs kataloger bara till, och en sökväg prövas från var och en.
    Undantaget är kedjan ovan.
    """
    return [session.katalog, *session.efter_cd]


def ar_omdirigering(ett: str) -> bool:
    return ">" in ett and set(ett) <= set("<>&|")


def ar_skiljetecken(ett: str) -> bool:
    """Sant för `;`, `&&`, `|` och parenteser. Ett tomt ord (`''`) är ett vanligt argument."""
    return bool(ett) and set(ett) <= set(SKILJETECKEN) and not ar_omdirigering(ett)


@dataclass(frozen=True)
class Platsen:
    """Var ett enkelt kommando står på översta nivån: skiljetecknen före och efter det, och om
    det står i en parentes. Ett tomt skiljetecken är början eller slutet av kommandot."""

    fore: str
    efter: str
    i_parentes: bool


def foljden(alla_ord: list[str]) -> list[str]:
    """Skiljetecknen i ordning, med ett tomt ord för varje enkelt kommando."""
    foljd: list[str] = []
    for ett in alla_ord:
        if ar_skiljetecken(ett):
            foljd.append(ett)
        elif not foljd or foljd[-1]:
            foljd.append("")
    return foljd


def platserna(alla_ord: list[str]) -> list[Platsen]:
    """Platsen för varje enkelt kommando på översta nivån, i samma ordning som orden."""
    foljd = ["", *foljden(alla_ord), ""]
    platser = []
    djup = 0
    for plats in range(1, len(foljd) - 1):
        ett = foljd[plats]
        if not ett:
            platser.append(Platsen(foljd[plats - 1], foljd[plats + 1], djup > 0))
        djup += ett.count("(") - ett.count(")")
    return platser


def flyttar_katalogen(enkelt: list[str], platsen: Platsen) -> bool:
    """Sant för `cd` utan variabler framför, utanför parenteser, i en kedja med `&&`."""
    return (
        enkelt[0] == "cd"
        and not platsen.i_parentes
        and platsen.efter == OCH
        and platsen.fore in FORE_CD_SOM_FLYTTAR
    )


def med_platserna(
    kommandon: list[list[str]], alla_ord: list[str]
) -> list[tuple[list[str], Platsen | None]]:
    """De enkla kommandona med sina platser. Kommandona på översta nivån, med orden `alla_ord`,
    kommer först, och kommandona i andra skal efter dem får ingen plats."""
    platser = platserna(alla_ord)
    # Utan `zip`, vars `strict=` saknas i datorns Python 3.9.
    return [
        (enkelt, platser[plats] if plats < len(platser) else None)
        for plats, enkelt in enumerate(kommandon)
    ]


def efter_cd_till(malet: Path) -> set[Path]:
    """Katalogen som `cd` går till, räknad både som bash gör (logiskt, där `l/..` tas bort som
    text) och fysiskt genom länkarna, som `cd -P` gör. Hooken prövar båda."""
    return {Path(os.path.normpath(malet)), malet.resolve()}


def flyttad(enkelt: list[str], session: Session) -> Session:
    """Sessionen i katalogen som `cd` går till, räknat från varje katalog som den kan stå i."""
    mal = utan_flaggor(enkelt[1:])
    malet = Path(mal[0] if mal else "~").expanduser()
    nya = sorted({ny for katalog in kataloger(session) for ny in efter_cd_till(katalog / malet)})
    return dataclasses.replace(session, katalog=nya[0], efter_cd=tuple(nya[1:]))


def forenad(forsta: Session, andra: Session) -> Session:
    """Sessionen som kan stå i katalogerna i båda, med den förstas katalog först."""
    alla = set(kataloger(forsta)) | set(kataloger(andra))
    return dataclasses.replace(forsta, efter_cd=tuple(sorted(alla - {forsta.katalog})))


@dataclass(frozen=True)
class Kedjan:
    """Sessionen där en kedja av kommandon med `&&` började, och sessionen nu."""

    borjan: Session
    nu: Session


# Hur sessionen följer ett `cd` som inte flyttar katalogen: en katalog läggs till.
FoljerCd = Callable[[list[str], Session], Session]


def efter_kommandot(
    kedjan: Kedjan, enkelt: list[str], platsen: Platsen | None, efter_cd: FoljerCd
) -> Kedjan:
    """Kedjan efter kommandot. Ett kommando i ett annat skal har ingen plats."""
    if platsen is None:
        return Kedjan(kedjan.borjan, efter_cd(enkelt, kedjan.nu))
    if flyttar_katalogen(enkelt, platsen):
        nu = flyttad(enkelt, kedjan.nu)
    else:
        nu = efter_cd(enkelt, kedjan.nu)
    if platsen.efter == OCH:
        return Kedjan(kedjan.borjan, nu)
    slutet = forenad(kedjan.borjan, nu)
    return Kedjan(slutet, slutet)
