"""Håller subagenterna i R36 till sina områden (research R36 punkt 3, 6 och 13, R37 punkt 6).

Subagenterna `testskrivare`, `implementerare` och `efterarbetare` (`.claude/agents/`) har var
sitt område. Det här skriptet är en `PreToolUse`-hook i agentdefinitionerna. Rollen är första
argumentet, och Claude Code skickar anropet som JSON på standard in. Skriptet svarar 0 för att
tillåta och 2 för att neka, med skälet på standard fel.

- Repot är varje worktree som `git worktree list` visar från projektkatalogen
  (`CLAUDE_PROJECT_DIR`), inte bara projektkatalogen (research R36 punkt 13, T246). Områdena
  räknas från roten i den worktree där filen ligger. Ligger en worktree inuti en annan, till
  exempel under `.claude/worktrees/`, räknas de från den inre. En sökväg utanför alla
  worktrees nekas. Går `git` inte att köra, eller är projektkatalogen inte en av worktreerna,
  är bara projektkatalogen repot.
- `testskrivare` får bara skriva (`Edit`, `Write`) under `tests/`.
- `implementerare` får skriva i repot, men inte under `tests/` och inte i de styrande
  dokumenten (`specs/`, `.specify/`, `.claude/` och `CLAUDE.md`).
- De två får köra CodeScenes `code_health_review` (T224), eftersom de skriver filer.
  `efterarbetare` får det inte.
- Första ledet i sökvägen jämförs utan hänsyn till stora och små bokstäver för båda, så
  `Tests/` är testskrivarens område och stängt för implementeraren. `~`, `..` och symboliska
  länkar löses upp innan ledet räknas.
- Ingen av dem får köra `git commit`, `git push` eller `gh` i `Bash`, inte heller som en del
  av en kedja med `;`, `&&`, `||` eller `|`, eller på en egen rad. En radbrytning utanför
  citattecken skiljer kommandon. En radbrytning inom citattecken gör det inte. En kommentar
  med `#` döljer ingenting: radbrytningen efter den skiljer fortfarande kommandon, och ett
  nekat kommando efter `#` på samma rad nekas också.
- `efterarbetare` ändrar inga filer. Dess `Bash` har samma spärrlista som förgranskaren och
  utforskaren (research R37 punkt 6, `skal_att_neka_kommando` i `scripts/subagentskydd.py`):
  läsande kommandon tillåts med valfria flaggor, pipes, kedjor och citattecken, och
  kommandona på spärrlistan nekas när de står först i ett led eller i `$(…)` och backtick.
  Spärrlistan är exempel på det som ändrar repot, GitHub eller filer, inte allt. Den nekar
  till exempel `gh pr merge`, `gh pr close`, `gh issue close`, skrivande `git`, `rm` och
  omdirigering till en fil. Utöver de läsande `gh`-kommandona får efterarbetaren
  `gh issue create` och `gh project item-edit` (`EFTERARBETARENS_GH_KOMMANDON`).
- `Read`, `Grep`, `Glob` och `SubagentHandback` (svaret till sessionen som startade
  subagenten) släpps igenom för alla tre. Efterarbetarens `Read` prövar inga sökvägar.

Känd begränsning: för `testskrivare` och `implementerare` nekas bara de namngivna kommandona.
`Bash` kan skriva filer på andra sätt, till exempel med omdirigering eller ett eget skript, och
det stoppar inte hooken. Sökvägsreglerna gäller alltså `Edit` och `Write`, inte `Bash`.
Efterarbetarens spärrlista går också att komma runt, till exempel med `| sh`. Det är
avsiktligt: hooken är ett skyddsräcke mot misstag, inte en gräns (research R37 punkt 6).
Spärrlistan har också de två resterna från förgranskningen av #107, som står i
`scripts/subagentskydd.py`: kommandon som ändrar något men inte står på listan tillåts (till
exempel `git rm` och `touch`), och ett kommando efter ett skalord eller ett omslagskommando
prövas inte (till exempel `… | xargs rm` och `env git push`). Hooken vet inte heller om en
annan session arbetar i en worktree. Det är en skriven regel för huvudagenten (research R36
punkt 13).

Claude Code nekar bara när hooken svarar 2, så skyddet nekar när det inte kan avgöra: en okänd
roll, ett anrop som inte går att läsa, ett okänt verktyg eller en saknad projektkatalog.
Skriptet använder bara standardbiblioteket och `scripts/subagentskydd.py`, så att hooken kan
köras utan `uv`.
"""

# Så att skriptet går att läsa in med äldre python3, till exempel macOS egen 3.9.
from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

from subagentskydd import skal_att_neka_kommando

TESTSKRIVARE = "testskrivare"
IMPLEMENTERARE = "implementerare"
EFTERARBETARE = "efterarbetare"
ROLLER = frozenset({TESTSKRIVARE, IMPLEMENTERARE, EFTERARBETARE})

# Verktyg som alla roller får använda. `SubagentHandback` lämnar svaret till sessionen som
# startade subagenten. Claude Code lägger till det själv, men det går genom hooken.
FRIA_VERKTYG = frozenset({"Read", "Grep", "Glob", "SubagentHandback"})
SKRIVVERKTYG = frozenset({"Edit", "Write"})
KODHALSOGRANSKNING = "mcp__codescene__code_health_review"
# De två som skriver filer granskar dem själva (T224). Efterarbetaren skriver inga filer.
ROLLER_SOM_GRANSKAR_KODHALSA = frozenset({TESTSKRIVARE, IMPLEMENTERARE})

# Första ledet i sökvägen, räknat från roten i filens worktree. Det jämförs med små bokstäver,
# eftersom `Tests` och `tests` är samma katalog på ett filsystem som inte skiljer på stora och
# små bokstäver, till exempel macOS.
TESTKATALOG = "tests"
STYRANDE_DOKUMENT = frozenset({"specs", ".specify", ".claude", "claude.md"})
STANGT_FOR_IMPLEMENTERAREN = STYRANDE_DOKUMENT | {TESTKATALOG}

# Raden i `git worktree list --porcelain` som har en worktrees rot, och hur många sekunder
# git får ta på sig innan hooken räknar med bara projektkatalogen.
WORKTREE_RAD = "worktree "
GITS_TIDSGRANS = 5

# Det testskrivaren och implementeraren inte får börja ett kommando med.
FORBJUDNA_KOMMANDON = (("git", "commit"), ("git", "push"), ("gh",))
# Tecknen som skiljer kommandona i en kedja, till exempel `;`, `&&`, `||`, `|` och radbrytning.
KEDJETECKEN = ";&|\n"
# Det som skiljer orden i ett kommando. Radbrytningen är inte med, den är ett kedjetecken.
MELLANRUM = " \t\r"

# Det efterarbetaren får göra på GitHub utöver att läsa (research R37 punkt 6).
EFTERARBETARENS_GH_KOMMANDON = frozenset({("issue", "create"), ("project", "item-edit")})
NEKA = 2


def worktrees_enligt_git(projekt: Path) -> list[Path]:
    """Rötterna i worktreerna som git visar från projektkatalogen, eller en tom lista.

    `git` hittas via PATH. Listan är tom när git saknas, inte svarar i tid eller inte känner
    projektkatalogen som ett repo.
    """
    kommando = ["git", "-C", str(projekt), "worktree", "list", "--porcelain"]
    try:
        svar = subprocess.run(
            kommando, capture_output=True, text=True, check=False, timeout=GITS_TIDSGRANS
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if svar.returncode != 0:
        return []
    rader = svar.stdout.splitlines()
    return [
        Path(rad[len(WORKTREE_RAD) :]).resolve() for rad in rader if rad.startswith(WORKTREE_RAD)
    ]


def repots_rotter(projekt: Path) -> list[Path]:
    """Rötterna i repots alla worktrees, eller bara projektkatalogen om git inte känner den.

    Projektkatalogen ska själv vara en av worktreerna. Annars gäller bara den, så att en
    katalog inuti ett annat repo inte öppnar hela det repot.
    """
    projektets_rot = projekt.resolve()
    rotter = worktrees_enligt_git(projekt)
    if projektets_rot not in rotter:
        return [projektets_rot]
    return rotter


def innersta_rot(upplost: Path, rotter: list[Path]) -> Path | None:
    """Den innersta roten som innehåller sökvägen, eller None om ingen gör det."""
    innehaller = [rot for rot in rotter if upplost.is_relative_to(rot)]
    if not innehaller:
        return None
    return max(innehaller, key=lambda rot: len(rot.parts))


def led_i_repot(sokvag: str, projekt: Path) -> tuple[str, ...] | None:
    """Sökvägens led från roten i den worktree där den ligger, eller None utanför repot.

    `~`, `..` och symboliska länkar löses upp först, så att `tests/../src/kod.py` ger
    `("src", "kod.py")`. En relativ sökväg räknas från projektkatalogen. Ligger en worktree
    inuti en annan räknas ledet från den inre, eftersom filen hör till den.
    """
    fullstandig = Path(sokvag).expanduser()
    if not fullstandig.is_absolute():
        fullstandig = projekt / fullstandig
    upplost = fullstandig.resolve()
    rot = innersta_rot(upplost, repots_rotter(projekt))
    if rot is None:
        return None
    return upplost.relative_to(rot).parts


def skal_att_neka_omradet(roll: str, forsta_ledet: str) -> str | None:
    """Skälet att neka rollen att skriva under första ledet, eller None om det är dess område."""
    ledet = forsta_ledet.lower()
    if roll == TESTSKRIVARE and ledet != TESTKATALOG:
        return "testskrivaren skriver bara under tests/"
    if roll == IMPLEMENTERARE and ledet in STANGT_FOR_IMPLEMENTERAREN:
        return "implementeraren skriver inte under tests/ eller i de styrande dokumenten"
    return None


def skal_att_neka_skrivning(roll: str, sokvag: str, projekt: Path) -> str | None:
    """Skälet att neka Edit eller Write, eller None om filen ligger i rollens område."""
    if roll == EFTERARBETARE:
        return "efterarbetaren ändrar inga filer"
    led = led_i_repot(sokvag, projekt) if sokvag else None
    if not led:
        return "bara filer i repots worktrees"
    return skal_att_neka_omradet(roll, led[0])


def ord_i_kedjan(kommando: str) -> list[str]:
    """Orden i kommandot med kedjetecknen som egna ord, eller en tom lista om det inte går.

    Ett kedjetecken inom citattecken hör till ordet och blir inget eget ord. `#` läses som ett
    vanligt tecken. Annars skulle tolken hoppa över kommentaren och radbrytningen efter den,
    så att kommandot på nästa rad inte blev ett eget kommando.
    """
    tolk = shlex.shlex(kommando, posix=True, punctuation_chars=KEDJETECKEN)
    tolk.commenters = ""
    tolk.whitespace = MELLANRUM
    tolk.whitespace_split = True
    try:
        return list(tolk)
    except ValueError:
        return []


def ar_kedjetecken(ordet: str) -> bool:
    """Sant om ordet bara består av kedjetecken, till exempel `&&`."""
    return all(tecken in KEDJETECKEN for tecken in ordet)


def delkommandon(kommando: str) -> list[list[str]]:
    """Kommandona i kedjan, vart och ett som en lista av ord. Tom om inget går att tolka."""
    delar: list[list[str]] = [[]]
    for ordet in ord_i_kedjan(kommando):
        if ar_kedjetecken(ordet):
            delar.append([])
        else:
            delar[-1].append(ordet)
    return [del_ for del_ in delar if del_]


def ar_forbjudet(ord_: list[str]) -> bool:
    """Sant om kommandot börjar med `git commit`, `git push` eller `gh`."""
    return any(tuple(ord_[: len(borjan)]) == borjan for borjan in FORBJUDNA_KOMMANDON)


def skal_att_neka_skrivande_roll(kommando: str) -> str | None:
    """Skälet att neka testskrivarens eller implementerarens Bash-kommando, eller None."""
    delar = delkommandon(kommando)
    if not delar:
        return "kommandot är tomt eller går inte att tolka"
    if any(ar_forbjudet(del_) for del_ in delar):
        return "inte git commit, git push eller gh, det gör huvudagenten"
    return None


def skal_att_neka_bash(roll: str, kommando: str) -> str | None:
    """Skälet att neka rollens Bash-kommando, eller None om det får köras.

    Efterarbetaren har samma spärrlista som förgranskaren och utforskaren, och får dessutom
    skapa issues och flytta kort (`EFTERARBETARENS_GH_KOMMANDON`).
    """
    if roll == EFTERARBETARE:
        return skal_att_neka_kommando(kommando, EFTERARBETARENS_GH_KOMMANDON)
    return skal_att_neka_skrivande_roll(kommando)


def skal_att_neka_kodhalsa(roll: str) -> str | None:
    """Testskrivaren och implementeraren, som skriver filer, kör kodhälsogranskningen (T224)."""
    if roll in ROLLER_SOM_GRANSKAR_KODHALSA:
        return None
    return "bara testskrivaren och implementeraren kör kodhälsogranskningen"


def skal_att_neka_verktyg(
    roll: str, verktyg: str, indata: dict[str, object], projekt: Path
) -> str | None:
    """Skälet att neka rollen verktyget med de här indata, eller None om det får köras."""
    if verktyg in FRIA_VERKTYG:
        return None
    if verktyg == KODHALSOGRANSKNING:
        return skal_att_neka_kodhalsa(roll)
    if verktyg == "Bash":
        return skal_att_neka_bash(roll, str(indata.get("command", "")))
    if verktyg in SKRIVVERKTYG:
        return skal_att_neka_skrivning(roll, str(indata.get("file_path", "")), projekt)
    return f"verktyget {verktyg or 'saknas'} är inte tillåtet"


def skal_att_neka_anrop(roll: str, anrop: dict[str, object], projekt: Path) -> str | None:
    """Skälet att neka verktygsanropet, eller None om det får köras."""
    if roll not in ROLLER:
        return f"rollen {roll or 'saknas'} är okänd"
    indata = anrop.get("tool_input")
    if not isinstance(indata, dict):
        return "anropet går inte att läsa"
    return skal_att_neka_verktyg(roll, str(anrop.get("tool_name", "")), indata, projekt)


def las_anrop() -> dict[str, object]:
    """Anropet från standard in, eller ett tomt anrop (som nekas) om det inte går att läsa."""
    try:
        anrop = json.load(sys.stdin)
    except ValueError:
        return {}
    return anrop if isinstance(anrop, dict) else {}


def main() -> int:
    roll = sys.argv[1] if len(sys.argv) > 1 else ""
    projekt = os.environ.get("CLAUDE_PROJECT_DIR", "")
    skal = skal_att_neka_anrop(roll, las_anrop(), Path(projekt)) if projekt else "projektet saknas"
    if skal is None:
        return 0
    print(f"Subagenten får bara arbeta i sitt område: {skal}.", file=sys.stderr)
    return NEKA


if __name__ == "__main__":
    sys.exit(main())
