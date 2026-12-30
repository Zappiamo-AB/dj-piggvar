"""Märker öppna PR:er som har konflikt med `main`, eller en id- eller research-krock (research R33).

När en PR har konflikt kör GitHub inte arbetsflödena för `pull_request`. PR:en ser då bara ut att
sakna kontroller. Skriptet sätter etiketten `konflikt` och skriver en kommentar som förklarar
varför och vad som ska göras.

Samma etikett sätts vid en id-krock (T231): PR:en lägger till ett uppgifts-id i en `tasks.md`
som redan finns i någon `specs/*/tasks.md` på `main`, eftersom id:na är unika i hela repot
(research R37 punkt 4, T238). Det ger ingen textkonflikt, och testet för unika id körs
när PR:en pushas, inte när den mergas, så två gröna PR:er kan ge en röd `main`. Kommentaren
namnger då id:na. Etiketten varnar men spärrar inte merge. En tillagd rad som ordagrant finns
på `main`, bortsett från bockrutan, är ingen krock: en staplad PR vars bas har squash-mergats
har kvar basens rader i sin diff tills den ombaseras med `--onto`.

Etiketten sätts också vid en research-krock (T328): PR:en lägger till ett beslut
`specs/<spec>/research/R<nummer>-<namn>.md` med ett nummer som ett annat beslut på `main` har,
i vilken spec som helst, eftersom research-numren också är unika i hela repot (research R37
punkt 4). Ett beslut med samma sökväg som på `main` är ingen krock, av samma skäl som raderna
ovan.

Etiketten tas bort först när PR:en varken har textkonflikt eller id-krock. Kommentaren skrivs
bara när etiketten sätts.
Körs av `.github/workflows/konflikter.yml`, som checkar ut `main`. Filerna `specs/*/tasks.md` och
`specs/*/research/` i arbetskatalogen är därför de på `main`:

    python3 scripts/konflikter.py          # efter push till main: alla öppna PR:er
    python3 scripts/konflikter.py 51       # när PR #51 uppdateras: bara den PR:en

En PR med konflikt startar inga `pull_request`-körningar, så PR:ens egen körning behövs bara för
att ta bort etiketten. Att den bara rör sin egen PR gör att två samtidiga körningar inte märker
samma PR och postar kommentaren två gånger (T192).

Skriptet använder bara standardbiblioteket och `scripts/uppgifter.py`, så att arbetsflödet kan
köra det utan `uv sync`.
"""

import dataclasses
import enum
import json
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from uppgifter import (
    borttagna_research_filer_i_diff,
    borttagna_uppgifter_i_diff,
    research_filer_i_diff,
    research_filer_i_katalog,
    researchnummer_i_filer,
    tasks_filer_i_diff,
    tillagda_rader_i_diff,
    uppgifter_i_text,
)

BOCKRUTA = re.compile(r"^- \[[ Xx]\] ")
ETIKETT = "konflikt"
FARG = "d93f0b"
# GitHub tar högst 100 tecken i etikettens beskrivning.
BESKRIVNING = (
    "Konflikt med main (CI körs inte), eller uppgifts-id eller research-nummer som finns på main"
)
FORSOK = 6  # GitHub räknar ut konflikterna i efterhand, så läget kan vara UNKNOWN en stund
VANTAN_SEKUNDER = 10
# Kommentaren skrivs av github-actions[bot], som är betrodd bara för en kommentar som börjar med
# en känd markör (config/betrodda.toml, research R48 punkt 1).
MARKOR = "<!-- djpiggvar-konflikt -->"
KOMMENTAR = f"""\
{MARKOR}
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
ID_KROCK = """\
**Uppgifts-id som redan finns på `main`: {id_lista}.** PR:en lägger till uppgifter med id som en
annan PR har hunnit ta. Mergas PR:en så här får `main` dubbla id, och testet för unika id
fallerar där. Ta ett nytt id för varje uppgift och byt det i PR:en, också i PR-beskrivningen:

```sh
git fetch origin && git rebase origin/main
uv run python scripts/uppgifter.py nasta              # ett nytt id i taget
uv run pytest tests/unit/test_uppgifter.py            # fångar dubbla uppgifts-id
git push --force-with-lease
```
"""
RESEARCH_KROCK = """\
**Research-nummer som redan finns på `main`: {nummer_lista}.** PR:en lägger till beslut i
`specs/*/research/` med nummer som en annan PR har hunnit ta. Numren är unika i hela repot. Ta
ett nytt nummer för varje beslut och byt det i filnamnet, i `research.md` och i hänvisningarna:

```sh
git fetch origin && git rebase origin/main
uv run python scripts/uppgifter.py nasta-research     # ett nytt nummer i taget
uv run python scripts/uppgifter.py kontrollera-research
git push --force-with-lease
```
"""
KROCKARNAS_SLUT = """\
Etiketten `konflikt` varnar men spärrar inte merge. Den tas bort automatiskt när PR:en varken
har konflikt med `main` eller uppgifts-id eller research-nummer som finns på `main` (research
R33).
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
    id_krockar: tuple[str, ...] = ()  # uppgifts-id som PR:en lägger till och som finns på main
    research_krockar: tuple[str, ...] = ()  # research-nummer som PR:en tar och som finns på main


def _har_krock(pr: Pr) -> bool:
    return bool(pr.id_krockar or pr.research_krockar)


def _ska_ha_etikett(pr: Pr) -> bool:
    return pr.mergeable == "CONFLICTING" or _har_krock(pr)


def _ar_utan_fel(pr: Pr) -> bool:
    """Varken textkonflikt eller krock. UNKNOWN räknas inte, för då vet GitHub inte än."""
    return pr.mergeable == "MERGEABLE" and not _har_krock(pr)


def atgard(pr: Pr) -> Atgard:
    markerad = ETIKETT in pr.etiketter
    if _ska_ha_etikett(pr) and not markerad:
        return Atgard.MARK
    if _ar_utan_fel(pr) and markerad:
        return Atgard.AVMARK
    return Atgard.INGEN


def _utan_bockruta(rad: str) -> str:
    """Raden med bockrutan som öppen, så att en avbockning inte räknas som en skillnad."""
    return BOCKRUTA.sub("- [ ] ", rad, count=1)


def _nya_rader(diff: str, fil: str, rader_pa_main: set[str]) -> list[str]:
    """Raderna som diffen lägger till i `fil` och som inte redan finns ordagrant på `main`."""
    tillagda = tillagda_rader_i_diff(diff, fil)
    return [rad for rad in tillagda if _utan_bockruta(rad) not in rader_pa_main]


def _tillagda_id(diff: str, filer: list[str], rader_pa_main: set[str]) -> set[str]:
    """Id:n på nya rader i någon av `filer`, utan de id som diffen också tar bort."""
    nya: set[str] = set()
    borttagna: set[str] = set()
    for fil in filer:
        nya |= uppgifter_i_text("\n".join(_nya_rader(diff, fil, rader_pa_main)))
        borttagna |= borttagna_uppgifter_i_diff(diff, fil)
    return nya - borttagna


def krockande_id(diff: str, pa_main: dict[str, str]) -> list[str]:
    """Id:n som diffen lägger till i en `tasks.md` och som finns i någon `tasks.md` på `main`.

    Uppgifts-id är unika i hela repot, så samma id i en annan spec är också en krock (research
    R37 punkt 4, T238). `pa_main` är texten i varje `tasks.md` på `main`, med sökvägen från
    roten som nyckel. En rad som bara formuleras om eller flyttas, också till en annan spec
    (samma id tas bort och läggs till), räknas inte. En tillagd rad som ordagrant finns i någon
    `tasks.md` på `main`, bortsett från bockrutan, räknas inte heller: en staplad PR vars bas
    har squash-mergats har kvar basens rader i sin diff.
    """
    text_pa_main = "\n".join(pa_main.values())
    rader_pa_main = {_utan_bockruta(rad) for rad in text_pa_main.splitlines()}
    filer = sorted(set(pa_main) | set(tasks_filer_i_diff(diff)))
    krockar = _tillagda_id(diff, filer, rader_pa_main) & uppgifter_i_text(text_pa_main)
    return sorted(krockar, key=lambda id_: int(id_[1:]))


def krockande_researchnummer(diff: str, pa_main: list[str]) -> list[str]:
    """Numren på beslut som diffen lägger till och som ett annat beslut på `main` har.

    `pa_main` är sökvägarna från roten till besluten i `specs/*/research/` på `main`. Numren är
    unika i hela repot, så samma nummer i en annan spec är också en krock. Ett beslut med samma
    sökväg som på `main` räknas inte: en staplad PR vars bas har squash-mergats har kvar basens
    filer i sin diff. Ett beslut som diffen tar bort eller byter namn på räknas inte heller bland
    dem på `main`, så ett omdöpt beslut som behåller sitt nummer är ingen krock (T334). Ett beslut
    som bara ändras räknas kvar, så ett nytt beslut med samma nummer är en krock. Ett beslut som
    döps om till ett nytt nummer räknas som nytt, också utan ändrat innehåll (T416).
    """
    nya_filer = [fil for fil in research_filer_i_diff(diff) if fil not in pa_main]
    borttagna = borttagna_research_filer_i_diff(diff)
    kvar_pa_main = [fil for fil in pa_main if fil not in borttagna]
    krockar = researchnummer_i_filer(nya_filer) & researchnummer_i_filer(kvar_pa_main)
    return sorted(krockar, key=lambda nummer: int(nummer[1:]))


def _om_krockarna(pr: Pr) -> str:
    """Avsnitten om id- och research-krockarna, eller en tom sträng när PR:en inte har någon."""
    avsnitt = []
    if pr.id_krockar:
        avsnitt.append(ID_KROCK.format(id_lista=", ".join(pr.id_krockar)))
    if pr.research_krockar:
        avsnitt.append(RESEARCH_KROCK.format(nummer_lista=", ".join(pr.research_krockar)))
    return "\n".join([*avsnitt, KROCKARNAS_SLUT]) if avsnitt else ""


def kommentar(pr: Pr) -> str:
    """Den enda kommentaren som skrivs när etiketten sätts."""
    om_krockarna = _om_krockarna(pr)
    if not om_krockarna:
        return KOMMENTAR
    if pr.mergeable == "CONFLICTING":
        return f"{KOMMENTAR}\n{om_krockarna}"
    return f"{MARKOR}\n{om_krockarna}"


def las_pr(data: str) -> list[Pr]:
    return [
        Pr(
            nummer=pr["number"],
            mergeable=pr["mergeable"],
            etiketter=frozenset(etikett["name"] for etikett in pr["labels"]),
        )
        for pr in json.loads(data)
    ]


def valj_pr(pr_lista: list[Pr], nummer: int | None) -> list[Pr]:
    """Alla PR:er, eller bara den med numret när körningen gäller en enda PR."""
    if nummer is None:
        return pr_lista
    return [pr for pr in pr_lista if pr.nummer == nummer]


def las_nummer(argument: list[str]) -> int | None:
    return int(argument[0]) if argument and argument[0] else None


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


def _uppgifter_pa_main() -> dict[str, str]:
    """Texten i varje `specs/*/tasks.md`. Arbetsflödet har checkat ut `main`."""
    filer = sorted(Path("specs").glob("*/tasks.md"))
    return {fil.as_posix(): fil.read_text() for fil in filer}


@dataclass(frozen=True)
class PaMain:
    """Det på `main` som en PR:s nya uppgifts-id och beslut jämförs med."""

    uppgifter: dict[str, str]  # texten i varje `specs/*/tasks.md`, med sökvägen som nyckel
    beslut: list[str]  # sökvägarna till besluten i `specs/*/research/`


def _las_main() -> PaMain:
    """Det som finns på `main`. Arbetsflödet har checkat ut `main`."""
    beslut = sorted(research_filer_i_katalog(Path.cwd()))
    return PaMain(uppgifter=_uppgifter_pa_main(), beslut=beslut)


def _med_krockar(pr: Pr, pa_main: PaMain) -> Pr:
    """PR:en med id- och research-krockarna ur dess diff. Går diffen inte att hämta räknas den
    som utan krock."""
    try:
        diff = _gh("pr", "diff", str(pr.nummer))
    except subprocess.CalledProcessError as fel:
        print(f"Varning: #{pr.nummer}: diffen gick inte att hämta: {fel.stderr}", file=sys.stderr)
        return pr
    return dataclasses.replace(
        pr,
        id_krockar=tuple(krockande_id(diff, pa_main.uppgifter)),
        research_krockar=tuple(krockande_researchnummer(diff, pa_main.beslut)),
    )


def _utfor(pr: Pr, vad: Atgard) -> None:
    nummer = str(pr.nummer)
    if vad is Atgard.MARK:
        _gh("pr", "edit", nummer, "--add-label", ETIKETT)
        _gh("pr", "comment", nummer, "--body", kommentar(pr))
    elif vad is Atgard.AVMARK:
        _gh("pr", "edit", nummer, "--remove-label", ETIKETT)
    id_krockar = ", ".join(pr.id_krockar) or "inga"
    research_krockar = ", ".join(pr.research_krockar) or "inga"
    print(
        f"#{nummer}: {pr.mergeable}, id-krockar: {id_krockar}, "
        f"research-krockar: {research_krockar}, {vad.value}"
    )


def main() -> None:
    _gh("label", "create", ETIKETT, "--color", FARG, "--force", "--description", BESKRIVNING)
    pa_main = _las_main()
    for pr in valj_pr(_hamta_pr(), las_nummer(sys.argv[1:])):
        med_krockar = _med_krockar(pr, pa_main)
        _utfor(med_krockar, atgard(med_krockar))


if __name__ == "__main__":
    main()
