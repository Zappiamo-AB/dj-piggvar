"""Håller subagenterna till att läsa repot och PR:en (research R35, T201, T206).

Subagenterna `forgranskare` och `utforskare` (`.claude/agents/`) ska bara läsa. Fältet `tools`
kan bara ge eller ta bort hela verktyg, så det här skriptet är en `PreToolUse`-hook i
agentdefinitionerna och gäller bara dem. Claude Code skickar anropet som JSON på standard in.
Skriptet svarar 0 för att tillåta och 2 för att neka, med skälet på standard fel.

- `Read`, `Grep` och `Glob` får bara läsa inne i repot (`CLAUDE_PROJECT_DIR`), så att en text
  i en PR inte kan få en subagent att läsa till exempel `~/.aws` och återge det.
- `Bash` får bara läsa PR:en med `gh pr view|diff|checks` och historiken med
  `git log|diff|show`, ett kommando i taget.

Claude Code nekar bara när hooken svarar 2, så skyddet nekar när det inte kan avgöra: ett anrop
som inte går att läsa, ett okänt verktyg eller en saknad projektkatalog. Hookkommandot i
agentdefinitionerna svarar 2 om skriptet kraschar eller inte startar (`|| exit 2`). Skriptet
använder bara standardbiblioteket, så att hooken kan köras utan `uv`.
"""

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
    }
)
# Tecken som kopplar ihop kommandon, styr om utdata eller kör ett kommando inne i ett annat.
SKALTECKEN = frozenset(";&|<>`$\n\\")
# Fälten som är sökvägar. Grep har också `pattern`, men det är ett reguljärt uttryck.
SOKVAGSFALT = {"Read": ("file_path",), "Grep": ("path",), "Glob": ("path", "pattern")}
# Read måste ange en fil. Grep och Glob söker i repot när `path` saknas.
KRAVS = {"Read": "file_path"}
NEKA = 2


def skal_att_neka(kommando: str) -> str | None:
    """Skälet att neka Bash-kommandot, eller None om det bara läser PR:en."""
    if SKALTECKEN.intersection(kommando):
        return "ett kommando i taget, utan omdirigering"
    try:
        ord_ = shlex.split(kommando)
    except ValueError:
        return "kommandot går inte att tolka"
    if tuple(ord_[:2]) not in TILLATNA and tuple(ord_[:3]) not in TILLATNA:
        return "bara gh pr view|diff|checks och git log|diff|show"
    if any(o.startswith("--output") for o in ord_):
        return "inga utdatafiler"
    return None


def ligger_i_projektet(sokvag: str, projekt: Path) -> bool:
    """Sant om sökvägen, med `~`, `..` och symboliska länkar upplösta, ligger i projektet."""
    fullstandig = Path(sokvag).expanduser()
    if not fullstandig.is_absolute():
        fullstandig = projekt / fullstandig
    return fullstandig.resolve().is_relative_to(projekt.resolve())


def skal_att_neka_lasning(verktyg: str, indata: dict[str, str], projekt: Path) -> str | None:
    """Skälet att neka Read, Grep eller Glob, eller None om sökvägarna ligger i repot."""
    kravt_falt = KRAVS.get(verktyg)
    if kravt_falt is not None and kravt_falt not in indata:
        return "sökvägen saknas"
    for falt in SOKVAGSFALT[verktyg]:
        if falt in indata and not ligger_i_projektet(str(indata[falt]), projekt):
            return "bara filer i repot"
    return None


def skal_att_neka_anrop(anrop: dict[str, object], projekt: Path) -> str | None:
    """Skälet att neka verktygsanropet, eller None om det får köras."""
    verktyg = str(anrop.get("tool_name", ""))
    indata = anrop.get("tool_input")
    if not isinstance(indata, dict):
        return "anropet går inte att läsa"
    if verktyg == "Bash":
        return skal_att_neka(str(indata.get("command", "")))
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
