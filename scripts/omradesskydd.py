"""Håller subagenterna i R36 till sina områden (research R36 punkt 3 och 6, T216).

Subagenterna `testskrivare`, `implementerare` och `efterarbetare` (`.claude/agents/`) har var
sitt område. Det här skriptet är en `PreToolUse`-hook i agentdefinitionerna. Rollen är första
argumentet, och Claude Code skickar anropet som JSON på standard in. Skriptet svarar 0 för att
tillåta och 2 för att neka, med skälet på standard fel.

- `testskrivare` får bara skriva (`Edit`, `Write`) under `tests/`.
- `implementerare` får skriva i repot, men inte under `tests/` och inte i de styrande
  dokumenten (`specs/`, `.specify/`, `.claude/` och `CLAUDE.md`).
- De två får köra CodeScenes `code_health_review` (T224), eftersom de skriver filer.
  `efterarbetare` får det inte.
- Första ledet i sökvägen jämförs utan hänsyn till stora och små bokstäver för båda, så
  `Tests/` är testskrivarens område och stängt för implementeraren.
- Ingen av dem får köra `git commit`, `git push` eller `gh` i `Bash`, inte heller som en del
  av en kedja med `;`, `&&`, `||` eller `|`, eller på en egen rad. En radbrytning utanför
  citattecken skiljer kommandon. En radbrytning inom citattecken gör det inte. En kommentar
  med `#` döljer ingenting: radbrytningen efter den skiljer fortfarande kommandon, och ett
  nekat kommando efter `#` på samma rad nekas också.
- `efterarbetare` ändrar inga filer. Dess `Bash` får bara köra kommandona i
  `EFTERARBETARENS_KOMMANDON`, ett kommando i taget. Där finns inte `gh pr merge`,
  `gh pr close` eller `gh issue close`. Dess git-kommandon får inte ha flaggorna i
  `FORBJUDNA_FLAGGOR`, som skriver till en fil eller läser filer utanför repot.
- På listan står också `grep` (T222), eftersom efterarbetaren inte får verktygen `Grep` och
  `Glob` när den har `Bash`. `rg` står inte där, eftersom flaggan `--pre` kör ett kommando.
  `grep` får bara ha flaggorna på tillåtlistan (`GREPS_KORTA_FLAGGOR` och
  `GREPS_LANGA_FLAGGOR`, samma som i `scripts/subagentskydd.py`). `grep` i Claude Codes `Bash`
  är ugrep, där `--filter` kör ett kommando och `--save-config` skriver en fil. Alla andra
  ord som börjar med `-` nekas, också `-f` och `--file=`, som läser mönster ur en fil, och
  `--`. Tillåtlistan gäller bara `grep`, inte `gh` och `git`.
- Efterarbetarens kommando prövas tecken för tecken (`FORBJUDNA_TECKEN`). Utanför
  citattecken nekas skaltecknen, alltså `;`, `&`, `|`, `<`, `>`, backtick, `$`, `#`,
  radbrytning, omvänt snedstreck och klamrarna `{` och `}`. Inom enkla citattecken tillåts
  alla tecken, eftersom skalet inte kör något där. Inom dubbla citattecken nekas backtick
  och `$`, som kör kommandon, och omvänt snedstreck, som annars kunde dölja var citatet
  slutar.
- Klamrarna nekas utanför citattecken, också för `gh` och `git`, eftersom skalet gör
  `{'--filter=…',specs}` till en flagga och en sökväg först när kommandot körs, efter att
  ordet har prövats mot tillåtlistan. Inom enkla och dubbla citattecken expanderar skalet
  inte klamrar, så där tillåts de, till exempel i `--jq`.
- I `grep` och `git` nekas ett ord som inte är en flagga och som börjar med `*`, `?` eller
  `[` (`JOKERTECKEN`), också inom citattecken. Skalet byter ut `*` mot filnamnen efter att
  hooken har prövat kommandot, och en fil vars namn börjar med `--filter=` blir då en flagga.
  `src/*` tillåts, eftersom det blir sökvägar som börjar med `src/`. Regeln gäller inte `gh`,
  eftersom kortens titlar börjar med `[NNN]`.
- `Read`, `Grep`, `Glob` och `SubagentHandback` (svaret till sessionen som startade
  subagenten) släpps igenom för alla tre.

Känd begränsning: för `testskrivare` och `implementerare` nekas bara de namngivna kommandona.
`Bash` kan skriva filer på andra sätt, till exempel med omdirigering eller ett eget skript, och
det stoppar inte hooken. Sökvägsreglerna gäller alltså `Edit` och `Write`, inte `Bash`.
Efterarbetarens git-kommandon och `grep` prövas inte heller mot sökvägar utanför repot. För
git nekas bara flaggan `--no-index`.

Claude Code nekar bara när hooken svarar 2, så skyddet nekar när det inte kan avgöra: en okänd
roll, ett anrop som inte går att läsa, ett okänt verktyg eller en saknad projektkatalog.
Skriptet använder bara standardbiblioteket, så att hooken kan köras utan `uv`.
"""

# Så att skriptet går att läsa in med äldre python3, till exempel macOS egen 3.9.
from __future__ import annotations

import json
import os
import shlex
import sys
from pathlib import Path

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

# Första ledet i sökvägen, räknat från repots rot. Det jämförs med små bokstäver, eftersom
# `Tests` och `tests` är samma katalog på ett filsystem som inte skiljer på stora och små
# bokstäver, till exempel macOS.
TESTKATALOG = "tests"
STYRANDE_DOKUMENT = frozenset({"specs", ".specify", ".claude", "claude.md"})
STANGT_FOR_IMPLEMENTERAREN = STYRANDE_DOKUMENT | {TESTKATALOG}

# Det testskrivaren och implementeraren inte får börja ett kommando med.
FORBJUDNA_KOMMANDON = (("git", "commit"), ("git", "push"), ("gh",))
# Tecknen som skiljer kommandona i en kedja, till exempel `;`, `&&`, `||`, `|` och radbrytning.
KEDJETECKEN = ";&|\n"
# Det som skiljer orden i ett kommando. Radbrytningen är inte med, den är ett kedjetecken.
MELLANRUM = " \t\r"

EFTERARBETARENS_KOMMANDON = frozenset(
    {
        ("gh", "project", "field-list"),
        ("gh", "project", "item-list"),
        ("gh", "project", "item-edit"),
        ("gh", "pr", "view"),
        ("gh", "pr", "diff"),
        ("gh", "pr", "checks"),
        ("gh", "run", "list"),
        ("gh", "run", "view"),
        ("gh", "issue", "view"),
        ("gh", "issue", "list"),
        ("gh", "issue", "create"),
        ("git", "log"),
        ("git", "diff"),
        ("git", "show"),
        ("git", "fetch"),
        ("grep",),
    }
)
# Så många ord kan ett av efterarbetarens kommandon börja med: `grep`, `git log` eller
# `gh pr view`.
LANGSTA_BORJAN = 3
# Tecken som kopplar ihop kommandon, styr om utdata eller kör ett kommando inne i ett annat.
# `#` är med eftersom skalet slutar läsa raden där, så att ett citattecken efter det inte gäller.
# Klamrarna är med eftersom skalet gör `{a,b}` till två ord efter att orden har prövats.
SKALTECKEN = frozenset(";&|<>`$\n\\#{}")
# Lägena när efterarbetarens kommando läses tecken för tecken: utanför citattecken, eller
# citattecknet som är öppet.
UTANFOR_CITAT = ""
ENKELT_CITAT = "'"
DUBBELT_CITAT = '"'
# Tecknen som nekas i varje läge. Inom enkla citattecken kör skalet ingenting. Inom dubbla
# kör det det som står efter backtick och `$`, och `\\"` avslutar inte citatet. Klamrar
# expanderar skalet bara utanför citattecken.
FORBJUDNA_TECKEN = {
    UTANFOR_CITAT: SKALTECKEN,
    ENKELT_CITAT: frozenset(),
    DUBBELT_CITAT: frozenset("`$\\"),
}
# Flaggor som skriver till en fil, eller som låter `git diff` läsa filer utanför repot.
FORBJUDNA_FLAGGOR = ("--output", "--no-index")
# Flaggorna som `grep` får ha (research R35 punkt 2 och R36 punkt 6). Korta flaggor får stå
# ihop, som `-rn` och `-A3`. Alla andra ord som börjar med `-` nekas, eftersom `grep` i `Bash`
# är ugrep, som har flaggor som kör kommandon och skriver filer.
GREPS_KORTA_FLAGGOR = frozenset("rRnclLiwxvohHsEFeABCm0123456789")
GREPS_LANGA_FLAGGOR = ("--include=", "--exclude=", "--exclude-dir=")
# Tecknen som skalet byter ut mot filnamn. Ett ord i `grep` eller `git` får inte börja med
# något av dem, eftersom ett filnamn som börjar med `-` då blir en flagga efter prövningen.
JOKERTECKEN = ("*", "?", "[")
KOMMANDON_UTAN_JOKERTECKEN = frozenset({"grep", "git"})
NEKA = 2


def led_i_projektet(sokvag: str, projekt: Path) -> tuple[str, ...] | None:
    """Sökvägens led räknat från repots rot, eller None om den ligger utanför repot.

    `~`, `..` och symboliska länkar löses upp först, så att `tests/../src/kod.py` ger
    `("src", "kod.py")`.
    """
    fullstandig = Path(sokvag).expanduser()
    if not fullstandig.is_absolute():
        fullstandig = projekt / fullstandig
    upplost = fullstandig.resolve()
    rot = projekt.resolve()
    if not upplost.is_relative_to(rot):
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
    led = led_i_projektet(sokvag, projekt) if sokvag else None
    if not led:
        return "bara filer i repot"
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


def lage_efter_tecknet(lage: str, tecken: str) -> str:
    """Läget efter tecknet: ett citattecken öppnar ett citat, och samma tecken stänger det."""
    if lage == UTANFOR_CITAT:
        return tecken if tecken in (ENKELT_CITAT, DUBBELT_CITAT) else UTANFOR_CITAT
    return UTANFOR_CITAT if tecken == lage else lage


def har_forbjudet_tecken(kommando: str) -> bool:
    """Sant om kommandot har ett tecken som är förbjudet där det står (`FORBJUDNA_TECKEN`)."""
    lage = UTANFOR_CITAT
    for tecken in kommando:
        if tecken in FORBJUDNA_TECKEN[lage]:
            return True
        lage = lage_efter_tecknet(lage, tecken)
    return False


def tolka_ett_kommando(kommando: str) -> list[str]:
    """Orden i kommandot, eller en tom lista om det har ett förbjudet tecken eller är otolkbart."""
    if har_forbjudet_tecken(kommando):
        return []
    try:
        return shlex.split(kommando)
    except ValueError:
        return []


def star_pa_efterarbetarens_lista(ord_: list[str]) -> bool:
    """Sant om kommandot börjar med något av efterarbetarens, som `gh pr view` eller `grep`."""
    return any(
        tuple(ord_[:antal]) in EFTERARBETARENS_KOMMANDON for antal in range(1, LANGSTA_BORJAN + 1)
    )


def har_forbjuden_flagga(ord_: list[str]) -> bool:
    """Sant om ett git-kommando har en flagga som börjar med någon av de förbjudna."""
    return ord_[:1] == ["git"] and any(ordet.startswith(FORBJUDNA_FLAGGOR) for ordet in ord_)


def ar_tillaten_grepflagga(flagga: str) -> bool:
    """Sant om flaggan står på tillåtlistan: `--include=*.py`, eller korta flaggor som `-rn`."""
    if flagga.startswith(GREPS_LANGA_FLAGGOR):
        return True
    korta = flagga[1:]
    return bool(korta) and GREPS_KORTA_FLAGGOR.issuperset(korta)


def har_otillaten_grepflagga(ord_: list[str]) -> bool:
    """Sant om kommandot är `grep` och har ett ord som börjar med `-` utanför tillåtlistan."""
    if ord_[:1] != ["grep"]:
        return False
    flaggor = [ordet for ordet in ord_[1:] if ordet.startswith("-")]
    return not all(ar_tillaten_grepflagga(flagga) for flagga in flaggor)


def har_ord_som_borjar_med_jokertecken(ord_: list[str]) -> bool:
    """Sant om kommandot är `grep` eller `git` och ett ord börjar med `*`, `?` eller `[`."""
    if not KOMMANDON_UTAN_JOKERTECKEN.intersection(ord_[:1]):
        return False
    return any(ordet.startswith(JOKERTECKEN) for ordet in ord_[1:])


def skal_att_neka_efterarbetaren(kommando: str) -> str | None:
    """Skälet att neka efterarbetarens Bash-kommando, eller None om det får köras."""
    ord_ = tolka_ett_kommando(kommando)
    if not star_pa_efterarbetarens_lista(ord_):
        return "efterarbetaren kör bara sina gh-kommandon, läsande git och grep, ett i taget"
    if har_forbjuden_flagga(ord_):
        return "efterarbetarens git-kommandon skriver inte till en fil och har inte --no-index"
    if har_otillaten_grepflagga(ord_):
        return "grep får bara ha flaggorna på tillåtlistan"
    if har_ord_som_borjar_med_jokertecken(ord_):
        return "i grep och git får ett ord inte börja med *, ? eller ["
    return None


def skal_att_neka_bash(roll: str, kommando: str) -> str | None:
    """Skälet att neka rollens Bash-kommando, eller None om det får köras."""
    if roll == EFTERARBETARE:
        return skal_att_neka_efterarbetaren(kommando)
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
