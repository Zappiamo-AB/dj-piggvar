"""Kräver ägarens godkännande på PR:er som agenten har skapat eller pushat till (research R34).

En autonom session arbetar som GitHub-appen `dj-piggvar-agent`. Appen behöver skrivrätt för att
pusha grenar, och med den går det också att merga. Skriptet sätter därför statusen
*Ägarens godkännande* på PR:ens senaste commit, och rulesetet `main` kräver att den är grön:

- Grön direkt när en ägare har skapat PR:en och bara ägare har pushat till grenen.
- Annars röd tills en ägare har godkänt PR:en. Godkännandet gäller bara den senaste commiten,
  så en ny push kräver ett nytt godkännande.
- Har en ägare skapat PR:en och någon annan, som appen, pushat till grenen, är statusen röd med
  ett eget besked (research R34, *Ägaren som författare*). GitHub låter inte författaren
  godkänna sin egen PR, så PR:en ska stängas och appen öppnar en ny från samma gren. En annan
  ägares godkännande av den senaste commiten gör den ändå grön.

Ägare är de inblandade som har rollen administratör i repot. Körs av
`.github/workflows/agarens-godkannande.yml`, som alltid tar skriptet från `main`, så att en PR
inte kan ändra sin egen kontroll:

    python3 scripts/agarens_godkannande.py 57

Skriptet använder bara standardbiblioteket, så att arbetsflödet kan köra det utan `uv sync`.
"""

import json
import subprocess
import sys
from dataclasses import dataclass
from typing import Any

STATUS = "Ägarens godkännande"
GRON = "success"
ROD = "failure"
GODKAND = "APPROVED"
# En kommentar ändrar inte ett tidigare godkännande. De här lägena gör det.
AVGORANDE_LAGEN = frozenset({GODKAND, "CHANGES_REQUESTED", "DISMISSED"})
# Författaren kan inte godkänna sin egen PR (research R34, *Ägaren som författare*).
STANG_OCH_OPPNA_NY = (
    "Appen har pushat till ägarens PR: stäng den, appen öppnar en ny från samma gren"
)


@dataclass(frozen=True)
class Granskning:
    granskare: str
    lage: str
    commit: str


@dataclass(frozen=True)
class Pr:
    forfattare: str
    huvud: str  # PR:ens senaste commit
    fran_repot: bool  # False för en PR från en fork
    pushare: frozenset[str]
    granskningar: tuple[Granskning, ...]  # äldst först


@dataclass(frozen=True)
class Beslut:
    lage: str
    beskrivning: str


def bara_agare_har_andrat(pr: Pr, agare: frozenset[str]) -> bool:
    """Sant när en ägare skapade PR:en och ingen annan har pushat till grenen."""
    if not pr.fran_repot or not pr.pushare:
        return False
    return pr.forfattare in agare and pr.pushare <= agare


def agarens_pr_som_andra_har_pushat_till(pr: Pr, agare: frozenset[str]) -> bool:
    """Sant när en ägare skapade PR:en och någon annan än ägarna har pushat till grenen."""
    return pr.fran_repot and pr.forfattare in agare and not pr.pushare <= agare


def senaste_per_granskare(granskningar: tuple[Granskning, ...]) -> dict[str, Granskning]:
    senaste = {}
    for granskning in granskningar:
        if granskning.lage in AVGORANDE_LAGEN:
            senaste[granskning.granskare] = granskning
    return senaste


def godkand_av_agare(pr: Pr, agare: frozenset[str]) -> bool:
    """Sant när en ägares senaste granskning godkänner PR:ens senaste commit."""
    return any(
        granskning.granskare in agare
        and granskning.lage == GODKAND
        and granskning.commit == pr.huvud
        for granskning in senaste_per_granskare(pr.granskningar).values()
    )


def bedom(pr: Pr, agare: frozenset[str]) -> Beslut:
    if bara_agare_har_andrat(pr, agare):
        return Beslut(GRON, "Ägarens egen PR, inget godkännande behövs")
    if godkand_av_agare(pr, agare):
        return Beslut(GRON, "Ägaren har godkänt den senaste commiten")
    if agarens_pr_som_andra_har_pushat_till(pr, agare):
        return Beslut(ROD, STANG_OCH_OPPNA_NY)
    return Beslut(ROD, "Kräver ägarens godkännande av den senaste commiten")


def inblandade(pr: Pr) -> set[str]:
    granskare = {granskning.granskare for granskning in pr.granskningar}
    return {pr.forfattare} | pr.pushare | granskare


def platta(sidor_json: str) -> list[dict[str, Any]]:
    """Slår ihop sidorna från `gh api --paginate --slurp` till en lista."""
    return [rad for sida in json.loads(sidor_json) for rad in sida]


def las_pr(pr_json: str, aktivitet_json: str, granskningar_json: str) -> Pr:
    """Tolkar svaren från GitHub. Aktiviteten och granskningarna kommer sida för sida."""
    pr = json.loads(pr_json)
    kallrepo = pr["head"]["repo"] or {}
    return Pr(
        forfattare=pr["user"]["login"],
        huvud=pr["head"]["sha"],
        fran_repot=kallrepo.get("full_name") == pr["base"]["repo"]["full_name"],
        pushare=frozenset(handelse["actor"]["login"] for handelse in platta(aktivitet_json)),
        granskningar=tuple(
            Granskning(
                granskare=granskning["user"]["login"],
                lage=granskning["state"],
                commit=granskning["commit_id"],
            )
            for granskning in platta(granskningar_json)
        ),
    )


def _gh(*argument: str) -> str:
    return subprocess.run(("gh", *argument), check=True, capture_output=True, text=True).stdout


def _alla_sidor(sokvag: str) -> str:
    return _gh("api", "--paginate", "--slurp", sokvag)


def _hamta_pr(nummer: str) -> Pr:
    pr_json = _gh("api", f"repos/{{owner}}/{{repo}}/pulls/{nummer}")
    gren = json.loads(pr_json)["head"]["ref"]
    return las_pr(
        pr_json=pr_json,
        aktivitet_json=_alla_sidor(f"repos/{{owner}}/{{repo}}/activity?ref=refs/heads/{gren}"),
        granskningar_json=_alla_sidor(f"repos/{{owner}}/{{repo}}/pulls/{nummer}/reviews"),
    )


def _ar_administrator(namn: str) -> bool:
    """Appar och okända konton har ingen roll i repot och ger ett fel, som räknas som nej."""
    svar = subprocess.run(
        ("gh", "api", f"repos/{{owner}}/{{repo}}/collaborators/{namn}/permission"),
        check=False,
        capture_output=True,
        text=True,
    )
    return svar.returncode == 0 and json.loads(svar.stdout)["permission"] == "admin"


def _satt_status(commit: str, beslut: Beslut) -> None:
    _gh(
        "api",
        "-X",
        "POST",
        f"repos/{{owner}}/{{repo}}/statuses/{commit}",
        "-f",
        f"state={beslut.lage}",
        "-f",
        f"context={STATUS}",
        "-f",
        f"description={beslut.beskrivning}",
    )


def main() -> None:
    nummer = sys.argv[1]
    pr = _hamta_pr(nummer)
    agare = frozenset(namn for namn in inblandade(pr) if _ar_administrator(namn))
    beslut = bedom(pr, agare)
    _satt_status(pr.huvud, beslut)
    print(f"#{nummer}: {beslut.lage}, {beslut.beskrivning}")


if __name__ == "__main__":
    main()
