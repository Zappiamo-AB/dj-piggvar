"""Håller subagenterna till att läsa repot och PR:en (research R35, T201, T206, T212).

Subagenterna `forgranskare` och `utforskare` (`.claude/agents/`) ska bara läsa. Fältet `tools`
kan bara ge eller ta bort hela verktyg, så det här skriptet är en `PreToolUse`-hook i
agentdefinitionerna och gäller bara dem. Claude Code skickar anropet som JSON på standard in.
Skriptet svarar 0 för att tillåta och 2 för att neka, med skälet på standard fel.

- `Read`, `Grep` och `Glob` får bara läsa inne i repot (`CLAUDE_PROJECT_DIR`), så att en text
  i en PR inte kan få en subagent att läsa till exempel `~/.aws` och återge det.
- `Bash` får bara läsa PR:en med `gh pr view|diff|checks`, historiken med
  `git log|diff|show` och söka i filer med `grep` (T222), ett kommando i taget, och bara med
  sökvägar i repot. `rg` tillåts inte, eftersom flaggan `--pre` kör ett kommando.
- `grep` får bara ha flaggorna på tillåtlistan (`GREPS_KORTA_FLAGGOR` och
  `GREPS_LANGA_FLAGGOR`). `grep` i Claude Codes `Bash` är ugrep, där `--filter` kör ett
  kommando och `--save-config` skriver en fil. Alla andra ord som börjar med `-` nekas, också
  `-f` och `--file=`, som läser mönster ur en fil, och `--`.
- Klamrarna `{` och `}` är skaltecken och nekas i hela kommandot, också för `gh` och `git`.
  Skalet gör `{/utanför,src}` till två ord först när kommandot körs, efter att sökvägarna
  har prövats.
- I `grep` och `git` nekas ett ord som inte är en flagga och som börjar med `*`, `?` eller
  `[` (`JOKERTECKEN`), också inom citattecken. Skalet byter ut `*` mot filnamnen efter att
  hooken har prövat kommandot, och en fil vars namn börjar med `--filter=` blir då en flagga.
  `src/*` tillåts, eftersom det blir sökvägar som börjar med `src/`.
- Kända rester för `grep`: skaltecken nekas också inom citattecken, så ett mönster med `|`,
  `$`, omvänt snedstreck eller klamrar går inte, ett mönster som börjar med ett jokertecken,
  som `[X]`, går inte, och ett mönster som ser ut som en sökväg utanför repot nekas.
- `SubagentHandback` släpps igenom. Med det lämnar subagenten sitt svar till sessionen som
  startade den. Det läser och skriver inga filer (issue #74, T212).

Claude Code nekar bara när hooken svarar 2, så skyddet nekar när det inte kan avgöra: ett anrop
som inte går att läsa, ett okänt verktyg eller en saknad projektkatalog. Hookkommandot i
agentdefinitionerna svarar 2 om skriptet kraschar eller inte startar (`|| exit 2`). Skriptet
använder bara standardbiblioteket, så att hooken kan köras utan `uv`.
"""

# Så att skriptet går att läsa in med äldre python3, till exempel macOS egen 3.9.
from __future__ import annotations

import json
import os
import shlex
import sys
from pathlib import Path

TILLATNA = frozenset(
    {
        ("gh", "pr", "view"),
        ("gh", "pr", "diff"),
        ("gh", "pr", "checks"),
        ("git", "log"),
        ("git", "diff"),
        ("git", "show"),
        ("grep",),
    }
)
# Så många ord kan ett tillåtet kommando börja med: `grep`, `git log` eller `gh pr view`.
LANGSTA_BORJAN = 3
# Tecken som kopplar ihop kommandon, styr om utdata eller kör ett kommando inne i ett annat.
# Klamrarna är med eftersom skalet gör `{a,b}` till två ord efter att sökvägarna har prövats.
SKALTECKEN = frozenset(";&|<>`$\n\\{}")
# Flaggorna som `grep` får ha (research R35 punkt 2). Korta flaggor får stå ihop, som `-rn`
# och `-A3`. Alla andra ord som börjar med `-` nekas, eftersom `grep` i `Bash` är ugrep, som
# har flaggor som kör kommandon och skriver filer.
GREPS_KORTA_FLAGGOR = frozenset("rRnclLiwxvohHsEFeABCm0123456789")
GREPS_LANGA_FLAGGOR = ("--include=", "--exclude=", "--exclude-dir=")
# Tecknen som skalet byter ut mot filnamn. Ett ord i `grep` eller `git` får inte börja med
# något av dem, eftersom ett filnamn som börjar med `-` då blir en flagga efter prövningen.
JOKERTECKEN = ("*", "?", "[")
KOMMANDON_UTAN_JOKERTECKEN = frozenset({"grep", "git"})
# Fälten som är sökvägar. Grep har också `pattern`, men det är ett reguljärt uttryck.
SOKVAGSFALT = {"Read": ("file_path",), "Grep": ("path",), "Glob": ("path", "pattern")}
# Verktyget som subagenten lämnar sitt svar med. Claude Code lägger till det själv, så det står
# inte i `tools` i agentdefinitionerna, men det går genom hooken som alla andra verktyg.
SVARSVERKTYG = "SubagentHandback"
# Flaggor som skriver till en fil, eller som låter `git diff` läsa filer utanför repot.
FORBJUDNA_FLAGGOR = ("--output", "--no-index")
NEKA = 2


def tolka(kommando: str) -> list[str]:
    """Orden i kommandot, eller en tom lista om det har skaltecken eller inte går att tolka."""
    if SKALTECKEN.intersection(kommando):
        return []
    try:
        return shlex.split(kommando)
    except ValueError:
        return []


def ar_tillatet(ord_: list[str]) -> bool:
    """Sant om kommandot börjar med något av de tillåtna, till exempel `gh pr view` eller `grep`."""
    return any(tuple(ord_[:antal]) in TILLATNA for antal in range(1, LANGSTA_BORJAN + 1))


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


def skal_att_neka(kommando: str) -> str | None:
    """Skälet att neka Bash-kommandot, eller None om det bara läser PR:en och repot."""
    ord_ = tolka(kommando)
    if not ar_tillatet(ord_):
        return "bara gh pr view|diff|checks, git log|diff|show och grep, ett kommando i taget"
    if any(o.startswith(FORBJUDNA_FLAGGOR) for o in ord_):
        return "inga utdatafiler och inte --no-index"
    if har_otillaten_grepflagga(ord_):
        return "grep får bara ha flaggorna på tillåtlistan"
    if har_ord_som_borjar_med_jokertecken(ord_):
        return "i grep och git får ett ord inte börja med *, ? eller ["
    return None


def ligger_i_projektet(sokvag: str, projekt: Path) -> bool:
    """Sant om sökvägen, med `~`, `..` och symboliska länkar upplösta, ligger i projektet."""
    fullstandig = Path(sokvag).expanduser()
    if not fullstandig.is_absolute():
        fullstandig = projekt / fullstandig
    return fullstandig.resolve().is_relative_to(projekt.resolve())


def skal_om_utanfor_projektet(sokvagar: list[str], projekt: Path) -> str | None:
    """None om alla sökvägar ligger i projektet, annars skälet att neka."""
    if all(ligger_i_projektet(s, projekt) for s in sokvagar):
        return None
    return "bara filer i repot"


def skal_att_neka_bash(kommando: str, projekt: Path) -> str | None:
    """Som `skal_att_neka`, och dessutom inga sökvägar utanför repot.

    git växlar själv till läget `--no-index`, som läser vilka filer som helst, när en sökväg
    ligger utanför repot, och `grep` läser de filer det får. Därför prövas varje ord som inte
    är en flagga, också sökmönstret till `grep`. Revisioner som `origin/main..HEAD` och
    `HEAD:fil` blir sökvägar i repot och tillåts.
    """
    skal = skal_att_neka(kommando)
    if skal is not None:
        return skal
    return skal_om_utanfor_projektet([o for o in tolka(kommando) if not o.startswith("-")], projekt)


def skal_att_neka_lasning(verktyg: str, indata: dict[str, str], projekt: Path) -> str | None:
    """Skälet att neka Read, Grep eller Glob, eller None om sökvägarna ligger i repot."""
    return skal_om_utanfor_projektet(
        [str(indata[f]) for f in SOKVAGSFALT[verktyg] if f in indata], projekt
    )


def skal_att_neka_anrop(anrop: dict[str, object], projekt: Path) -> str | None:
    """Skälet att neka verktygsanropet, eller None om det får köras."""
    verktyg = str(anrop.get("tool_name", ""))
    indata = anrop.get("tool_input")
    if not isinstance(indata, dict):
        return "anropet går inte att läsa"
    if verktyg == SVARSVERKTYG:
        return None
    if verktyg == "Bash":
        return skal_att_neka_bash(str(indata.get("command", "")), projekt)
    if verktyg in SOKVAGSFALT:
        return skal_att_neka_lasning(verktyg, indata, projekt)
    return f"verktyget {verktyg or 'saknas'} är inte tillåtet"


def las_anrop() -> dict[str, object]:
    """Anropet från standard in, eller ett tomt anrop (som nekas) om det inte går att läsa."""
    try:
        anrop = json.load(sys.stdin)
    except ValueError:
        return {}
    return anrop if isinstance(anrop, dict) else {}


def main() -> int:
    projekt = os.environ.get("CLAUDE_PROJECT_DIR", "")
    skal = skal_att_neka_anrop(las_anrop(), Path(projekt)) if projekt else "projektet saknas"
    if skal is None:
        return 0
    print(f"Subagenten får bara läsa repot och PR:en: {skal}.", file=sys.stderr)
    return NEKA


if __name__ == "__main__":
    sys.exit(main())
