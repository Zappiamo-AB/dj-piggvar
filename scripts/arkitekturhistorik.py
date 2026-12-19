"""Historiken i arkitekturmåtten: gitloggen per fil och per commit (T274, research R42).

Historiken läses med `git log --numstat` i projektets rot (research R42 punkt 1, 4 och 13):

- fönstret är de senaste commitarna (200 i baslinjen), utan avbockningarna, alltså commits
  vars meddelande börjar med `chore(tasks)`, och utan merge-commits, som inte ändrar något
  själva,
- ändringsfrekvensen är antalet commits i fönstret som har ändrat varje fil,
- ett par är två filer i olika kontexter under `src/<paket>/` som har ändrats i samma commit
  minst så många gånger som tröskeln anger. Kompositionsroten `ingangar` är ingen kontext,
- en testfil (`tests/**/test_*`) är ofta ändrad när den har ändrats i minst så många commits
  som tröskeln anger.

Grenens commits som inte finns på `main` (`origin/main..HEAD`) räknas som en enda commit, som
de blir efter squash-mergen. Saknas `origin/main`, som i ett temporärt repo, räknas varje
commit för sig.

En grund klon saknar historiken, och då stannar skriptet med ett fel som säger det.
"""

from __future__ import annotations

import subprocess
from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from typing import Any

KOMPOSITIONSROTEN = "ingangar"
AVBOCKNING = "chore(tasks)"
MAIN = "refs/remotes/origin/main"
COMMITENS_BORJAN = "\x1e"  # står före ämnesraden i varje commit i loggen

# Filerna som en commit ändrade, med sökvägarna relativt projektets rot.
Commit = list[str]


@dataclass(frozen=True)
class Trosklarna:
    """Historikens trösklar ur baslinjen (research R42 punkt 4)."""

    fonster: int = 200
    min_commits_par: int = 5
    min_commits_testfil: int = 20

    @classmethod
    def ur_baslinjen(cls, historik: dict[str, Any]) -> Trosklarna:
        """Trösklarna i baslinjens del `historik`, och standardvärdena för dem som saknas."""
        standard = cls()
        return cls(
            fonster=int(historik.get("fonster", standard.fonster)),
            min_commits_par=int(historik.get("min_commits_par", standard.min_commits_par)),
            min_commits_testfil=int(
                historik.get("min_commits_testfil", standard.min_commits_testfil)
            ),
        )


# --- Gitloggen ---------------------------------------------------------------


def _git(rot: Path, *argument: str) -> str:
    resultat = subprocess.run(
        ["git", *argument], cwd=rot, capture_output=True, text=True, check=False
    )
    if resultat.returncode != 0:
        raise SystemExit(f"git {argument[0]} misslyckades i {rot}:\n{resultat.stderr}")
    return resultat.stdout


def kontrollera_att_loggen_ar_hel(rot: Path) -> None:
    """Stannar med ett tydligt fel när projektet är en grund klon (spec 002 US4, Edge Cases)."""
    if _git(rot, "rev-parse", "--is-shallow-repository").strip() == "true":
        raise SystemExit(
            f"Historiken behöver hela gitloggen, men {rot} är en grund klon. Hämta hela "
            "loggen med `git fetch --unshallow` (i CI med `fetch-depth: 0`)."
        )


def _commiten(text: str) -> tuple[str, Commit]:
    """Ämnesraden och filerna ur en commit i loggen, där varje fil står som `+\t-\tfil`."""
    amne, *rader = text.split("\n")
    kolumner = (rad.split("\t", 2) for rad in rader)
    return amne, [kolumn[2] for kolumn in kolumner if len(kolumn) == 3]


def _main_finns(rot: Path) -> bool:
    """Om `origin/main` finns, som i en klon av repot men inte i ett temporärt repo."""
    resultat = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", f"{MAIN}^{{commit}}"],
        cwd=rot,
        capture_output=True,
        check=False,
    )
    return resultat.returncode == 0


def _commitarna_utan_avbockningar(rot: Path, *urval: str) -> list[Commit]:
    """Filerna i varje commit i urvalet, den nyaste först, utan avbockningarna."""
    loggen = _git(
        rot,
        "log",
        "--no-merges",
        "--no-renames",
        "--relative",
        "--numstat",
        f"--format={COMMITENS_BORJAN}%s",
        *urval,
        "--",
    )
    commitarna = [_commiten(text) for text in loggen.split(COMMITENS_BORJAN)[1:]]
    return [filer for amne, filer in commitarna if not amne.startswith(AVBOCKNING)]


def _grenens_commit(rot: Path) -> list[Commit]:
    """Grenens commits som inte finns på `main` som en enda commit, som efter squash-mergen.

    Commiten har alla filer som grenens commits ändrar. En gren utan egna ändringar ger
    ingen commit.
    """
    grenens_commits = _commitarna_utan_avbockningar(rot, f"{MAIN}..HEAD")
    filerna = sorted({fil for filer in grenens_commits for fil in filer})
    return [filerna] if filerna else []


def commitarna_i_fonstret(rot: Path, fonster: int) -> list[Commit]:
    """Filerna i varje commit i fönstret, den nyaste först, utan avbockningarna.

    Finns `origin/main` står grenens commits först som en enda commit, och sedan commitarna
    på `main` (research R42 punkt 13). Annars räknas varje commit för sig.
    """
    if not _main_finns(rot):
        return _commitarna_utan_avbockningar(rot)[:fonster]
    commitarna = _grenens_commit(rot) + _commitarna_utan_avbockningar(rot, MAIN)
    return commitarna[:fonster]


# --- Måtten ------------------------------------------------------------------


def _kontexten_for_filen(fil: str, paket: str) -> str | None:
    """Kontexten som filen ligger i under `src/<paket>/`, eller None utanför kontexterna."""
    delar = fil.split("/")
    if len(delar) < 4 or delar[:2] != ["src", paket]:
        return None
    if delar[2] == KOMPOSITIONSROTEN:
        return None
    return delar[2]


def _paren_i_commiten(filer: Commit, paket: str) -> set[tuple[str, str]]:
    """Paren av filer i olika kontexter, med filerna i bokstavsordning."""
    i_kontexterna = sorted(
        {(fil, kontext) for fil in filer if (kontext := _kontexten_for_filen(fil, paket))}
    )
    return {
        (forsta, andra)
        for (forsta, kontext_forsta), (andra, kontext_andra) in combinations(i_kontexterna, 2)
        if kontext_forsta != kontext_andra
    }


def paren(commitarna: list[Commit], paket: str, minst: int) -> list[dict[str, Any]]:
    """Paren som har ändrats ihop i minst `minst` commits, sorterade efter filerna."""
    antal = Counter(par for filer in commitarna for par in _paren_i_commiten(filer, paket))
    return [
        {"filer": list(par), "antal_commits": antal_commits}
        for par, antal_commits in sorted(antal.items())
        if antal_commits >= minst
    ]


def andringsfrekvensen(commitarna: list[Commit]) -> dict[str, int]:
    """Antalet commits per fil, sorterat efter filen."""
    antal = Counter(fil for filer in commitarna for fil in set(filer))
    return dict(sorted(antal.items()))


def _ar_testfil(fil: str) -> bool:
    return fil.startswith("tests/") and Path(fil).name.startswith("test_")


def ofta_andrade_testfiler(frekvensen: dict[str, int], minst: int) -> list[dict[str, Any]]:
    """Testfilerna som har ändrats i minst `minst` commits, de oftast ändrade först."""
    testfilerna = [
        (fil, antal) for fil, antal in frekvensen.items() if _ar_testfil(fil) and antal >= minst
    ]
    testfilerna.sort(key=lambda rad: (-rad[1], rad[0]))
    return [{"fil": fil, "antal_commits": antal} for fil, antal in testfilerna]


def historiken(rot: Path, paket: str, trosklarna: Trosklarna) -> dict[str, Any]:
    """Rapportens del om historiken, med trösklarna som den räknades med."""
    kontrollera_att_loggen_ar_hel(rot)
    commitarna = commitarna_i_fonstret(rot, trosklarna.fonster)
    frekvensen = andringsfrekvensen(commitarna)
    return {
        "andringsfrekvens": frekvensen,
        "fonster": trosklarna.fonster,
        "min_commits_par": trosklarna.min_commits_par,
        "min_commits_testfil": trosklarna.min_commits_testfil,
        "ofta_andrade_testfiler": ofta_andrade_testfiler(
            frekvensen, trosklarna.min_commits_testfil
        ),
        "par": paren(commitarna, paket, trosklarna.min_commits_par),
    }
