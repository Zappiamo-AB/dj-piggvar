"""Uppgifterna i `tasks.md` när flera sessioner arbetar parallellt (research R33).

`nasta` skriver ut nästa lediga id. Uppgifts-id är unika i hela repot (research R37 punkt 4,
T237), så den räknar med alla `specs/*/tasks.md`: på `main`, i arbetskopian, de uppgifter som
öppna PR:er lägger till och i alla lokala worktrees (`git worktree list --porcelain`), också det
som inte är committat (T230). Då tar två sessioner inte samma nummer, inte heller innan någon av
dem har pushat:

    uv run python scripts/uppgifter.py nasta

Sökvägen till en `tasks.md` får stå som argument, som förut, men ändrar inte svaret. Den räknas
från repots rot, och en absolut sökväg utanför repot ger ett fel.
En worktree som saknar en av filerna eller inte går att läsa hoppas över för den filen, med en
varning på stderr. `nasta` skriver ändå ut ett id, och `scripts/konflikter.py` märker en krock
efter merge (T231).

Research-numren är också unika i hela repot (research R37 punkt 4, T328). Varje beslut är en
fil `specs/<spec>/research/R<nummer>-<namn>.md`. `kontrollera-research` läser besluten från
repots rot, också när den körs från en underkatalog, och fallerar när två filer har samma nummer
eller när den inte hittar något beslut (T332). Testet `test_researchnummer_ar_unika_i_alla_specar`
kör den i `make check` och `make check-dok`. `nasta-research` skriver ut nästa lediga nummer och
räknar med samma källor som `nasta`:

    uv run python scripts/uppgifter.py kontrollera-research
    uv run python scripts/uppgifter.py nasta-research

`bocka-av` körs av `.github/workflows/bocka-av.yml` efter merge. Den läser raden
`Klara uppgifter: T169, T170` i PR-texten (miljövariabeln `PR_TEXT`) och bockar av uppgifterna
i `specs/*/tasks.md`. Bara arbetsflödet skriver avbockningar, så de kan inte ge konflikter:

    PR_TEXT="Klara uppgifter: T169" python3 scripts/uppgifter.py bocka-av

`framdrift` skriver klara/alla uppgifter i fasens issue (T178) och sist i titeln, till exempel
`[001] US1: Pris · 13/25` (T180), så att framdriften syns där issuen visas, till exempel på
korten i Orca. Fas-issuen heter `[NNN] ...` och hänvisar till sitt avsnitt
med `avsnittet "Phase 3: User Story 1"`. Körs också av `bocka-av.yml`:

    python3 scripts/uppgifter.py framdrift

`boarden` skriver samma framdrift i fältet Framdrift på projektboarden (T173). `GITHUB_TOKEN`
når inte organisationens projekt, så arbetsflödet kör den med hemligheten `PROJEKT_TOKEN`:

    GH_TOKEN=<token med skrivrätt till projektet> python3 scripts/uppgifter.py boarden

Skriptet använder bara standardbiblioteket, så att arbetsflödena kan köra det utan `uv sync`.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

UPPGIFTSRAD = re.compile(r"^- \[[ Xx]\] (T\d+)\b", re.MULTILINE)
TASKS_FIL = re.compile(r"specs/[^/]+/tasks\.md")
TASKS_FIL_I_DIFF = re.compile(r"^\+\+\+ b/(specs/[^/]+/tasks\.md)$", re.MULTILINE)
RESEARCH_FIL = re.compile(r"specs/[^/]+/research/R(\d+)-[^/]*\.md")
# Filernas sökvägar i en diff, före och efter ändringen. En omdöpning utan ändrat innehåll har
# bara `rename`-raderna, som saknar `a/` och `b/`. Citattecknen finns när git citerar sökvägen.
SOKVAG_FORE = re.compile(r'^(?:--- "?a/|rename from "?)(.+?)"?$', re.MULTILINE)
SOKVAG_EFTER = re.compile(r'^(?:\+\+\+ "?b/|rename to "?)(.+?)"?$', re.MULTILINE)
# I en citerad sökväg skriver git å, ä och ö som byte i oktal form: å är `\303\245`.
OKTALA_BYTE = re.compile(r"(?:\\[0-3][0-7]{2})+")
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

# Projektboarden "dj-piggvar spec-kit" och kortens fält Framdrift (T173). Boarden har färre än
# 100 kort; fler kräver att frågan hämtar korten i flera omgångar.
PROJEKT_AGARE = "Zappiamo-AB"
PROJEKT_NUMMER = 1
BOARDEN = """
query($agare: String!, $nummer: Int!) {
  organization(login: $agare) {
    projectV2(number: $nummer) {
      id
      field(name: "Framdrift") { ... on ProjectV2Field { id } }
      items(first: 100) {
        nodes {
          id
          content { ... on Issue { title body } }
          framdrift: fieldValueByName(name: "Framdrift") {
            ... on ProjectV2ItemFieldTextValue { text }
          }
        }
      }
    }
  }
}
"""

# Ett kort på boarden: id, issuens titel och text, och fältet Framdrift (None om tomt).
Kort = dict[str, str | None]


class OtydligtId(Exception):
    """Ett id finns som öppen uppgift i flera specar, så det går inte att veta vilken som avses."""


class FaltetSaknas(Exception):
    """Boarden har inget textfält som heter Framdrift, till exempel för att det har döpts om."""


class UtanforRepot(Exception):
    """`nasta` fick en absolut sökväg som inte ligger i repot den körs i."""


class DubblaResearchnummer(Exception):
    """Två beslut i `specs/*/research/` har samma nummer."""


class IngaBeslut(Exception):
    """Kontrollen hittade inget beslut i `specs/*/research/`, så den har inget att kontrollera."""


def uppgifter_i_text(text: str) -> set[str]:
    return set(UPPGIFTSRAD.findall(text))


def _diffrader(diff: str, fil: str, tecken: str) -> list[str]:
    """Raderna i `fil` som börjar med `tecken`, utan tecknet: `+` är tillagda, `-` borttagna."""
    funna: list[str] = []
    aktuell_fil = ""
    for rad in diff.splitlines():
        if rad.startswith("+++ "):
            aktuell_fil = rad.removeprefix("+++ b/")
        elif aktuell_fil == fil and rad.startswith(tecken):
            funna.append(rad[1:])
    return funna


def tillagda_rader_i_diff(diff: str, fil: str) -> list[str]:
    """Raderna som en diff lägger till i `fil`, utan `+` först."""
    return _diffrader(diff, fil, "+")


def nya_uppgifter_i_diff(diff: str, fil: str) -> set[str]:
    """Id:n på uppgiftsrader som en diff lägger till i `fil`."""
    return uppgifter_i_text("\n".join(tillagda_rader_i_diff(diff, fil)))


def borttagna_uppgifter_i_diff(diff: str, fil: str) -> set[str]:
    """Id:n på uppgiftsrader som en diff tar bort ur `fil`."""
    return uppgifter_i_text("\n".join(_diffrader(diff, fil, "-")))


def tasks_filer_i_diff(diff: str) -> list[str]:
    """Sökvägarna till de `specs/*/tasks.md` som en diff ändrar eller skapar."""
    return sorted(set(TASKS_FIL_I_DIFF.findall(diff)))


def nya_uppgifter_i_alla_tasks(diff: str) -> set[str]:
    """Id:n på uppgiftsrader som en diff lägger till i någon `specs/*/tasks.md`."""
    funna: set[str] = set()
    for fil in tasks_filer_i_diff(diff):
        funna |= nya_uppgifter_i_diff(diff, fil)
    return funna


def sokvag_fran_roten(fil: str, rot: Path) -> str:
    """Sökvägen till `fil` från repots rot `rot`. En relativ sökväg räknas redan från roten.

    En absolut sökväg utanför roten ger `UtanforRepot`.
    """
    sokvag = Path(fil)
    if not sokvag.is_absolute():
        return fil
    if not sokvag.is_relative_to(rot):
        raise UtanforRepot(f"{fil} ligger inte i repot {rot}")
    return sokvag.relative_to(rot).as_posix()


def worktree_kataloger(utskrift: str) -> list[Path]:
    """Sökvägarna i utskriften från `git worktree list --porcelain`, i den ordning de står."""
    start = "worktree "
    return [Path(rad.removeprefix(start)) for rad in utskrift.splitlines() if rad.startswith(start)]


def uppgifter_i_worktrees(kataloger: list[Path], fil: str) -> set[str]:
    """Id:n i `fil` i varje worktree. En fil som inte går att läsa hoppas över (T230)."""
    funna: set[str] = set()
    for katalog in kataloger:
        try:
            funna |= uppgifter_i_text((katalog / fil).read_text())
        except (OSError, UnicodeDecodeError) as fel:
            print(f"Varning: hoppar över {fil} i worktreen {katalog}: {fel}", file=sys.stderr)
    return funna


def tasks_filer_i_katalog(katalog: Path) -> set[str]:
    """Sökvägarna från `katalog` till varje `specs/*/tasks.md` i den."""
    return {fil.relative_to(katalog).as_posix() for fil in katalog.glob("specs/*/tasks.md")}


def uppgifter_i_alla_worktrees(kataloger: list[Path], filer: set[str]) -> set[str]:
    """Id:n i varje fil i `filer`, i varje worktree (research R37 punkt 4)."""
    funna: set[str] = set()
    for fil in sorted(filer):
        funna |= uppgifter_i_worktrees(kataloger, fil)
    return funna


def nasta_id(*kallor: set[str]) -> str:
    nummer = [int(id_[1:]) for kalla in kallor for id_ in kalla]
    return f"T{max(nummer, default=0) + 1:03d}"


def researchnumret(fil: str) -> str | None:
    """Numret, till exempel `R47`, när `fil` är ett beslut i `specs/*/research/`, annars `None`."""
    traff = RESEARCH_FIL.fullmatch(fil)
    return None if traff is None else f"R{int(traff.group(1)):02d}"


def researchnummer_i_filer(filer: Iterable[str]) -> set[str]:
    """Numren på besluten bland `filer`. Andra filer räknas inte."""
    alla = (researchnumret(fil) for fil in filer)
    return {nummer for nummer in alla if nummer is not None}


def research_filer_i_katalog(katalog: Path) -> set[str]:
    """Sökvägarna från `katalog` till varje beslut i `specs/*/research/`."""
    filer = katalog.glob("specs/*/research/R*.md")
    return {fil.relative_to(katalog).as_posix() for fil in filer}


def _tecknen(oktala_byte: re.Match[str]) -> str:
    """Tecknen som en följd av byte i oktal form står för, till exempel `å`."""
    talen = oktala_byte.group(0).split("\\")[1:]
    return bytes(int(tal, base=8) for tal in talen).decode("utf-8", errors="replace")


def _besluten(sokvagar: Iterable[str]) -> set[str]:
    """Besluten i `specs/*/research/` bland sökvägarna ur en diff, med å, ä och ö i klartext."""
    i_klartext = {OKTALA_BYTE.sub(_tecknen, sokvag) for sokvag in sokvagar}
    return {sokvag for sokvag in i_klartext if RESEARCH_FIL.fullmatch(sokvag)}


def research_filer_i_diff(diff: str) -> list[str]:
    """Sökvägarna till de beslut som en diff ändrar, skapar eller byter namn på (nya namnet)."""
    return sorted(_besluten(SOKVAG_EFTER.findall(diff)))


def borttagna_research_filer_i_diff(diff: str) -> list[str]:
    """Sökvägarna till de beslut som diffen tar bort eller byter namn på (gamla namnet).

    Ett beslut som bara ändras har samma sökväg före och efter, och räknas inte (T416).
    """
    return sorted(_besluten(SOKVAG_FORE.findall(diff)) - set(research_filer_i_diff(diff)))


def dubbla_researchnummer(filer: Iterable[str]) -> dict[str, list[str]]:
    """Varje nummer som finns i mer än ett beslut, med besluten. Numren är unika i hela repot."""
    per_nummer: dict[str, list[str]] = {}
    for fil in sorted(filer):
        nummer = researchnumret(fil)
        if nummer is not None:
            per_nummer.setdefault(nummer, []).append(fil)
    return {nummer: lista for nummer, lista in per_nummer.items() if len(lista) > 1}


def nasta_researchnummer(filer: Iterable[str]) -> str:
    tal = [int(nummer[1:]) for nummer in researchnummer_i_filer(filer)]
    return f"R{max(tal, default=0) + 1:02d}"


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


def framdrift_for_issue(titel: str, text: str) -> tuple[int, int] | None:
    """Klara och alla uppgifter för en fas-issue, eller None om den inte är en fas-issue."""
    fil = tasks_fil_for_issue(titel, Path("specs"))
    avsnitt = avsnitt_i_issue(text)
    if fil is None or avsnitt is None:
        return None
    return framdrift_for_avsnitt(fil.read_text(), avsnitt)


def uppdaterad_issue(issue: dict[str, str]) -> dict[str, str] | None:
    """Ny titel och text för en fas-issue, eller None om den inte är en fas-issue eller stämmer."""
    framdrift = framdrift_for_issue(issue["title"], issue["body"])
    if framdrift is None:
        return None
    ny = {
        "title": med_framdrift_i_titel(issue["title"], framdrift),
        "body": med_framdrift(issue["body"], framdrift),
    }
    andrad = ny["title"] != issue["title"] or ny["body"] != issue["body"]
    return ny if andrad else None


def kort_pa_boarden(svar: dict[str, Any]) -> tuple[str, str, list[Kort]]:
    """Projektets id, fältet Framdrift och korten som är issues, ur svaret på `BOARDEN`."""
    projekt = svar["data"]["organization"]["projectV2"]
    if not projekt["field"]:
        raise FaltetSaknas("boarden har inget textfält som heter Framdrift")
    kort: list[Kort] = []
    for nod in projekt["items"]["nodes"]:
        innehall = nod["content"] or {}
        if "title" not in innehall:
            continue
        kort.append(
            {
                "id": nod["id"],
                "titel": innehall["title"],
                "text": innehall["body"],
                "framdrift": (nod["framdrift"] or {}).get("text"),
            }
        )
    return projekt["id"], projekt["field"]["id"], kort


def andringar_pa_boarden(kort: list[Kort]) -> list[tuple[str, str]]:
    """Kortens id och ny framdrift, för de fas-kort där fältet Framdrift inte stämmer."""
    andringar = []
    for ett_kort in kort:
        framdrift = framdrift_for_issue(str(ett_kort["titel"]), str(ett_kort["text"]))
        if framdrift is None:
            continue
        ny = f"{framdrift[0]}/{framdrift[1]}"
        if ny != ett_kort["framdrift"]:
            andringar.append((str(ett_kort["id"]), ny))
    return andringar


def _kor(*kommando: str) -> str:
    return subprocess.run(kommando, check=True, capture_output=True, text=True).stdout


def _diffar_i_oppna_pr() -> Iterator[str]:
    pr_lista = json.loads(_kor("gh", "pr", "list", "--state", "open", "--json", "number"))
    for pr in pr_lista:
        yield _kor("gh", "pr", "diff", str(pr["number"]))


def _uppgifter_i_oppna_pr() -> set[str]:
    nya: set[str] = set()
    for diff in _diffar_i_oppna_pr():
        nya |= nya_uppgifter_i_alla_tasks(diff)
    return nya


def _filer_pa_main(monster: re.Pattern[str]) -> list[str]:
    """Filerna under `specs/` på `origin/main` vars sökväg är hela `monster`.

    Med `-z` citerar git inte å, ä och ö, och sökvägarna skiljs åt med nolltecken (T416).
    """
    utskrift = _kor("git", "ls-tree", "-r", "-z", "--name-only", "origin/main", "--", "specs")
    return [fil for fil in utskrift.split("\0") if monster.fullmatch(fil)]


def _tasks_filer_pa_main() -> list[str]:
    return _filer_pa_main(TASKS_FIL)


def _uppgifter_pa_main(filer: list[str]) -> set[str]:
    funna: set[str] = set()
    for fil in filer:
        funna |= uppgifter_i_text(_kor("git", "show", f"origin/main:{fil}"))
    return funna


def _uppgifter_lokalt(kataloger: list[Path], filer_pa_main: list[str]) -> set[str]:
    """Id:n i arbetskopian och i alla worktrees, i varje `tasks.md` som finns någonstans."""
    filer = set(filer_pa_main)
    for katalog in kataloger:
        filer |= tasks_filer_i_katalog(katalog)
    return uppgifter_i_alla_worktrees(kataloger, filer)


def _nasta(sokvag: str | None) -> None:
    rot = Path(_kor("git", "rev-parse", "--show-toplevel").strip())
    if sokvag is not None:
        # Bara en kontroll: ger UtanforRepot om sökvägen ligger utanför repot.
        # Resultatet behövs inte, eftersom alla specs/*/tasks.md räknas ändå.
        sokvag_fran_roten(sokvag, rot)
    _kor("git", "fetch", "--quiet", "origin", "main")
    filer_pa_main = _tasks_filer_pa_main()
    # Listan har alla worktrees, också den här, så arbetskopian räknas med.
    kataloger = worktree_kataloger(_kor("git", "worktree", "list", "--porcelain"))
    pa_main = _uppgifter_pa_main(filer_pa_main)
    lokalt = _uppgifter_lokalt(kataloger, filer_pa_main)
    print(nasta_id(pa_main, lokalt, _uppgifter_i_oppna_pr()))


def _research_filer_i_oppna_pr() -> set[str]:
    filer: set[str] = set()
    for diff in _diffar_i_oppna_pr():
        filer |= set(research_filer_i_diff(diff))
    return filer


def _research_filer_lokalt() -> set[str]:
    """Besluten i arbetskopian och i alla worktrees, också de som inte är committade."""
    filer: set[str] = set()
    for katalog in worktree_kataloger(_kor("git", "worktree", "list", "--porcelain")):
        filer |= research_filer_i_katalog(katalog)
    return filer


def _nasta_research() -> None:
    _kor("git", "fetch", "--quiet", "origin", "main")
    pa_main = set(_filer_pa_main(RESEARCH_FIL))
    print(nasta_researchnummer(pa_main | _research_filer_lokalt() | _research_filer_i_oppna_pr()))


def _kontrollera_research() -> None:
    rot = Path(_kor("git", "rev-parse", "--show-toplevel").strip())
    filer = research_filer_i_katalog(rot)
    if not filer:
        raise IngaBeslut(f"inga beslut i {rot}/specs/*/research/")
    dubbla = dubbla_researchnummer(filer)
    if dubbla:
        rader = [f"{nummer} finns i {', '.join(lista)}" for nummer, lista in dubbla.items()]
        raise DubblaResearchnummer("; ".join(rader))
    print(f"Research-numren är unika i {len(filer)} beslut.")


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


def _boarden() -> None:
    svar = json.loads(
        _kor(
            "gh", "api", "graphql", "-f", f"query={BOARDEN}",
            "-f", f"agare={PROJEKT_AGARE}", "-F", f"nummer={PROJEKT_NUMMER}",
        )
    )  # fmt: skip
    projekt_id, falt_id, kort = kort_pa_boarden(svar)
    for kort_id, framdrift in andringar_pa_boarden(kort):
        _kor(
            "gh", "project", "item-edit", "--project-id", projekt_id, "--id", kort_id,
            "--field-id", falt_id, "--text", framdrift,
        )  # fmt: skip
        print(f"Kortet {kort_id}: Framdrift {framdrift}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    underkommandon = parser.add_subparsers(dest="kommando", required=True)
    nasta = underkommandon.add_parser("nasta", help="skriv ut nästa lediga uppgifts-id")
    nasta.add_argument(
        "fil", nargs="?", help="valfri: en tasks.md från repots rot; alla specar räknas ändå"
    )
    underkommandon.add_parser("nasta-research", help="skriv ut nästa lediga research-nummer")
    underkommandon.add_parser(
        "kontrollera-research", help="fallera när två beslut i specs/*/research/ har samma nummer"
    )
    underkommandon.add_parser("bocka-av", help="bocka av uppgifterna i PR_TEXT")
    underkommandon.add_parser("framdrift", help="skriv framdriften i fasernas issues")
    underkommandon.add_parser("boarden", help="skriv framdriften i fältet Framdrift på boarden")
    argument = parser.parse_args()
    try:
        kommandon = {
            "nasta-research": _nasta_research,
            "kontrollera-research": _kontrollera_research,
            "bocka-av": _bocka_av,
            "framdrift": _framdrift,
            "boarden": _boarden,
        }
        if argument.kommando == "nasta":
            _nasta(argument.fil)
        else:
            kommandon[argument.kommando]()
    except OtydligtId as fel:
        sys.exit(f"Fel: {fel}. Skriv avbockningen för hand.")
    except FaltetSaknas as fel:
        sys.exit(f"Fel: {fel}. Döp tillbaka fältet eller ändra BOARDEN i scripts/uppgifter.py.")
    except UtanforRepot as fel:
        sys.exit(f"Fel: {fel}. Kör nasta i repot, utan sökväg eller med en från roten.")
    except DubblaResearchnummer as fel:
        sys.exit(
            f"Fel: {fel}. Research-numren är unika i hela repot. Ge det nyaste beslutet ett nytt "
            "nummer med `uv run python scripts/uppgifter.py nasta-research`."
        )
    except IngaBeslut as fel:
        sys.exit(f"Fel: {fel}. Kör kontrollen i repot.")


if __name__ == "__main__":
    main()
