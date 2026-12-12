"""Märker öppna PR:er som har konflikt med `main` (research R33).

När en PR har konflikt kör GitHub inte arbetsflödena för `pull_request`. PR:en ser då bara ut att
sakna kontroller. Skriptet sätter etiketten `konflikt` och skriver en kommentar som förklarar
varför och vad som ska göras. Etiketten tas bort när konflikten är löst.
Körs av `.github/workflows/konflikter.yml`:

    python3 scripts/konflikter.py

Skriptet använder bara standardbiblioteket, så att arbetsflödet kan köra det utan `uv sync`.
"""

import enum
import json
import subprocess
import time
from dataclasses import dataclass

ETIKETT = "konflikt"
FARG = "d93f0b"
FORSOK = 6  # GitHub räknar ut konflikterna i efterhand, så läget kan vara UNKNOWN en stund
VANTAN_SEKUNDER = 10
KOMMENTAR = """\
**Konflikt med `main`.** GitHub kör inte CI-arbetsflödena för en PR som har konflikt, så
kontrollerna saknas tills grenen är ombaserad:

```sh
git fetch origin && git rebase origin/main
# lös konflikterna; i tasks.md behåller du båda sidornas rader
uv run pytest tests/unit/test_uppgifter.py   # fångar dubbla uppgifts-id
git push --force-with-lease
```

**Byggde grenen på en annan PR som nu är squash-mergad?** Då har `main` den PR:en som en enda
ny commit, och grenen har kvar de gamla commitarna. Flytta bara grenens egna commitar, annars
blir det onödiga konflikter:

```sh
git fetch origin
git rebase --onto origin/main <den-mergade-grenen>   # eller den mergade PR:ens sista commit
```

Etiketten `konflikt` tas bort automatiskt när konflikten är löst (research R33).
"""


class Atgard(enum.Enum):
    MARK = "markera"
    AVMARK = "avmarkera"
    INGEN = "ingen"


@dataclass(frozen=True)
class Pr:
    nummer: int
    mergeable: str  # MERGEABLE, CONFLICTING eller UNKNOWN
    etiketter: frozenset[str]


def atgard(pr: Pr) -> Atgard:
    markerad = ETIKETT in pr.etiketter
    if pr.mergeable == "CONFLICTING" and not markerad:
        return Atgard.MARK
    if pr.mergeable == "MERGEABLE" and markerad:
        return Atgard.AVMARK
    return Atgard.INGEN


def las_pr(data: str) -> list[Pr]:
    return [
        Pr(
            nummer=pr["number"],
            mergeable=pr["mergeable"],
            etiketter=frozenset(etikett["name"] for etikett in pr["labels"]),
        )
        for pr in json.loads(data)
    ]


def _gh(*argument: str) -> str:
    return subprocess.run(("gh", *argument), check=True, capture_output=True, text=True).stdout


def _hamta_pr() -> list[Pr]:
    """Öppna PR:er. Försöker igen så länge någon har läget UNKNOWN, högst FORSOK gånger."""
    for _ in range(FORSOK):
        pr_lista = las_pr(_gh("pr", "list", "--state", "open", "--json", "number,mergeable,labels"))
        if all(pr.mergeable != "UNKNOWN" for pr in pr_lista):
            break
        time.sleep(VANTAN_SEKUNDER)
    return pr_lista


def _utfor(pr: Pr, vad: Atgard) -> None:
    nummer = str(pr.nummer)
    if vad is Atgard.MARK:
        _gh("pr", "edit", nummer, "--add-label", ETIKETT)
        _gh("pr", "comment", nummer, "--body", KOMMENTAR)
    elif vad is Atgard.AVMARK:
        _gh("pr", "edit", nummer, "--remove-label", ETIKETT)
    print(f"#{nummer}: {pr.mergeable}, {vad.value}")


def main() -> None:
    _gh(
        "label",
        "create",
        ETIKETT,
        "--color",
        FARG,
        "--force",
        "--description",
        "Konflikt med main, CI körs inte",
    )
    for pr in _hamta_pr():
        _utfor(pr, atgard(pr))


if __name__ == "__main__":
    main()
