"""Uppgifterna i `tasks.md` när flera sessioner arbetar parallellt (research R33).

`nasta` skriver ut nästa lediga id. Den räknar med uppgifterna på `main` och i arbetskopian och
med de uppgifter som öppna PR:er lägger till, så att två sessioner inte tar samma nummer:

    uv run python scripts/uppgifter.py nasta specs/001-webbplats-pris-bokning/tasks.md

`bocka-av` körs av `.github/workflows/bocka-av.yml` efter merge. Den läser raden
`Klara uppgifter: T169, T170` i PR-texten (miljövariabeln `PR_TEXT`) och bockar av uppgifterna
i `specs/*/tasks.md`. Bara arbetsflödet skriver avbockningar, så de kan inte ge konflikter:

    PR_TEXT="Klara uppgifter: T169" python3 scripts/uppgifter.py bocka-av

`framdrift` skriver klara/alla uppgifter i fasens issue (T178) och sist i titeln, till exempel
`[001] US1: Pris · 13/25` (T180), så att framdriften syns där issuen visas, till exempel på
korten i Orca. Fas-issuen heter `[NNN] ...` och hänvisar till sitt avsnitt
med `avsnittet "Phase 3: User Story 1"`. Körs också av `bocka-av.yml`:

    python3 scripts/uppgifter.py framdrift

Skriptet använder bara standardbiblioteket, så att arbetsflödena kan köra det utan `uv sync`.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

UPPGIFTSRAD = re.compile(r"^- \[[ Xx]\] (T\d+)\b", re.MULTILINE)
OPPEN_UPPGIFT = r"^- \[ \] {id}\b"
KLARA_RAD = re.compile(r"^Klara uppgifter:(.*)$", re.MULTILINE | re.IGNORECASE)
UPPGIFTS_ID = re.compile(r"\bT\d+\b")
AVSNITT_I_ISSUE = re.compile(r'avsnittet "([^"]+)"')
SPEC_I_TITEL = re.compile(r"^\[(\d{3})\]")
FRAMDRIFT_START = "<!-- framdrift -->"
FRAMDRIFT_SLUT = "<!-- /framdrift -->"
FRAMDRIFT_I_TITEL = re.compile(r" · \d+/\d+$")
FRAMDRIFT_BLOCK = re.compile(
    "\n*" + re.escape(FRAMDRIFT_START) + ".*?" + re.escape(FRAMDRIFT_SLUT), re.DOTALL
)


class OtydligtId(Exception):
    """Ett id finns som öppen uppgift i flera specar, så det går inte att veta vilken som avses."""


def uppgifter_i_text(text: str) -> set[str]:
    return set(UPPGIFTSRAD.findall(text))


def nya_uppgifter_i_diff(diff: str, fil: str) -> set[str]:
    """Id:n på uppgiftsrader som en diff lägger till i `fil`."""
    nya: set[str] = set()
    aktuell_fil = ""
    for rad in diff.splitlines():
        if rad.startswith("+++ "):
            aktuell_fil = rad.removeprefix("+++ b/")
        elif aktuell_fil == fil and rad.startswith("+"):
            nya |= uppgifter_i_text(rad[1:])
    return nya


def nasta_id(*kallor: set[str]) -> str:
    nummer = [int(id_[1:]) for kalla in kallor for id_ in kalla]
    return f"T{max(nummer, default=0) + 1:03d}"


def klara_uppgifter(pr_text: str) -> list[str]:
    """Id:n på raderna `Klara uppgifter: ...` i PR-texten, i den ordning de står."""
    id_lista: list[str] = []
    for rad in KLARA_RAD.findall(pr_text):
        id_lista += [id_ for id_ in UPPGIFTS_ID.findall(rad) if id_ not in id_lista]
    return id_lista


def bocka_av(text: str, id_lista: list[str]) -> tuple[str, list[str]]:
    """Bockar av de öppna uppgifterna i `id_lista`. Returnerar ny text och de id som bockades av."""
    bockade = []
    for id_ in id_lista:
        monster = re.compile(OPPEN_UPPGIFT.format(id=id_), re.MULTILINE)
        text, antal = monster.subn(f"- [X] {id_}", text)
        if antal:
            bockade.append(id_)
    return text, bockade


def kontrollera_entydiga(texter: dict[Path, str], id_lista: list[str]) -> None:
    """Varje id får vara öppen uppgift i högst en fil, annars går det inte att veta vilken."""
    for id_ in id_lista:
        monster = re.compile(OPPEN_UPPGIFT.format(id=id_), re.MULTILINE)
        traffar = [str(fil) for fil, text in texter.items() if monster.search(text)]
        if len(traffar) > 1:
            raise OtydligtId(f"{id_} är öppen i flera filer: {', '.join(traffar)}")


def bocka_av_i_filer(filer: list[Path], id_lista: list[str]) -> dict[Path, list[str]]:
    """Bockar av i de filer där uppgiften är öppen och skriver bara filer som ändras."""
    texter = {fil: fil.read_text() for fil in filer}
    kontrollera_entydiga(texter, id_lista)
    resultat: dict[Path, list[str]] = {}
    for fil, text in texter.items():
        ny_text, bockade = bocka_av(text, id_lista)
        if bockade:
            fil.write_text(ny_text)
            resultat[fil] = bockade
    return resultat


def framdrift_for_avsnitt(text: str, avsnitt: str) -> tuple[int, int] | None:
    """Klara och alla uppgifter från rubriken `## <avsnitt>` fram till nästa `## `-rubrik.

    Rubriken får fortsätta efter avsnittet, men bara efter mellanslag, `:`, `-`, `(` eller
    radslut, så att `Phase 1` inte träffar `Phase 10`.
    """
    delar = re.split(r"^## ", text, flags=re.MULTILINE)
    rubrik = re.compile(re.escape(avsnitt) + r"(?=[\s:(-]|$)")
    fas = next((del_ for del_ in delar if rubrik.match(del_)), None)
    if fas is None:
        return None
    rader = [traff.group(0) for traff in UPPGIFTSRAD.finditer(fas)]
    klara = [rad for rad in rader if not rad.startswith("- [ ]")]
    return len(klara), len(rader)


def avsnitt_i_issue(issue_text: str) -> str | None:
    traff = AVSNITT_I_ISSUE.search(issue_text)
    return traff.group(1) if traff else None


def tasks_fil_for_issue(titel: str, specar: Path) -> Path | None:
    """`specs/NNN-*/tasks.md` för en issue med titeln `[NNN] ...`."""
    traff = SPEC_I_TITEL.match(titel)
    if traff is None:
        return None
    return next(iter(sorted(specar.glob(f"{traff.group(1)}-*/tasks.md"))), None)


def med_framdrift(issue_text: str, framdrift: tuple[int, int]) -> str:
    """Issue-texten med ett uppdaterat block om framdriften sist."""
    klara, alla = framdrift
    block = (
        f"{FRAMDRIFT_START}\n**Framdrift:** {klara}/{alla} uppgifter klara "
        f"(räknas från `tasks.md` på `main` efter varje merge).\n{FRAMDRIFT_SLUT}"
    )
    utan = FRAMDRIFT_BLOCK.sub("", issue_text).rstrip()
    return f"{utan}\n\n{block}"


def med_framdrift_i_titel(titel: str, framdrift: tuple[int, int]) -> str:
    """Titeln med framdriften sist, till exempel `[001] US1: Pris · 13/25`."""
    klara, alla = framdrift
    utan = FRAMDRIFT_I_TITEL.sub("", titel)
    return f"{utan} · {klara}/{alla}"


def uppdaterad_issue(issue: dict[str, str]) -> dict[str, str] | None:
    """Ny titel och text för en fas-issue, eller None om den inte är en fas-issue eller stämmer."""
    fil = tasks_fil_for_issue(issue["title"], Path("specs"))
    avsnitt = avsnitt_i_issue(issue["body"])
    if fil is None or avsnitt is None:
        return None
    framdrift = framdrift_for_avsnitt(fil.read_text(), avsnitt)
    if framdrift is None:
        return None
    ny = {
        "title": med_framdrift_i_titel(issue["title"], framdrift),
        "body": med_framdrift(issue["body"], framdrift),
    }
    andrad = ny["title"] != issue["title"] or ny["body"] != issue["body"]
    return ny if andrad else None


def _kor(*kommando: str) -> str:
    return subprocess.run(kommando, check=True, capture_output=True, text=True).stdout


def _uppgifter_i_oppna_pr(fil: str) -> set[str]:
    nya: set[str] = set()
    pr_lista = json.loads(_kor("gh", "pr", "list", "--state", "open", "--json", "number"))
    for pr in pr_lista:
        nya |= nya_uppgifter_i_diff(_kor("gh", "pr", "diff", str(pr["number"])), fil)
    return nya


def _nasta(fil: str) -> None:
    _kor("git", "fetch", "--quiet", "origin", "main")
    pa_main = uppgifter_i_text(_kor("git", "show", f"origin/main:{fil}"))
    lokalt = uppgifter_i_text(Path(fil).read_text())
    print(nasta_id(pa_main, lokalt, _uppgifter_i_oppna_pr(fil)))


def _bocka_av() -> None:
    id_lista = klara_uppgifter(os.environ.get("PR_TEXT", ""))
    if not id_lista:
        print("PR-texten har ingen rad 'Klara uppgifter: ...'. Inget att bocka av.")
        return
    resultat = bocka_av_i_filer(sorted(Path("specs").glob("*/tasks.md")), id_lista)
    bockade = [id_ for lista in resultat.values() for id_ in lista]
    for fil, lista in resultat.items():
        print(f"{fil}: bockade av {', '.join(lista)}")
    redan = [id_ for id_ in id_lista if id_ not in bockade]
    if redan:
        print(f"Redan avbockade eller okända: {', '.join(redan)}")


def _framdrift() -> None:
    falt = "number,title,body"
    issues = json.loads(
        _kor("gh", "issue", "list", "--state", "all", "--limit", "500", "--json", falt)
    )
    for issue in issues:
        ny = uppdaterad_issue(issue)
        if ny is not None:
            nummer = str(issue["number"])
            _kor("gh", "issue", "edit", nummer, "--title", ny["title"], "--body", ny["body"])
            print(f"#{nummer}: framdriften uppdaterad")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    underkommandon = parser.add_subparsers(dest="kommando", required=True)
    nasta = underkommandon.add_parser("nasta", help="skriv ut nästa lediga uppgifts-id")
    nasta.add_argument("fil", help="sökvägen till tasks.md från repots rot")
    underkommandon.add_parser("bocka-av", help="bocka av uppgifterna i PR_TEXT")
    underkommandon.add_parser("framdrift", help="skriv framdriften i fasernas issues")
    argument = parser.parse_args()
    try:
        kommandon = {"bocka-av": _bocka_av, "framdrift": _framdrift}
        if argument.kommando == "nasta":
            _nasta(argument.fil)
        else:
            kommandon[argument.kommando]()
    except OtydligtId as fel:
        sys.exit(f"Fel: {fel}. Skriv avbockningen för hand.")


if __name__ == "__main__":
    main()
