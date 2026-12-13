"""Begränsar förgranskarens Bash till kommandon som läser PR:en (research R35, T201).

Subagenten `forgranskare` (`.claude/agents/forgranskare.md`) behöver `Bash` för `gh`, men
fältet `tools` kan bara ge hela verktyget. Det här skriptet är en `PreToolUse`-hook i
agentdefinitionen och gäller bara förgranskaren. Claude Code skickar anropet som JSON på
standard in. Skriptet svarar 0 för att tillåta och 2 för att neka, med skälet på standard fel.

Tillåtet är bara att läsa PR:en med `gh pr view|diff|checks` och historiken med
`git log|diff|show`, ett kommando i taget. Skriptet använder bara standardbiblioteket, så att
hooken kan köras utan `uv`.

Claude Code nekar bara när hooken svarar 2, så skyddet måste neka när det inte kan avgöra.
Ett anrop som inte går att läsa nekas här, och hookkommandot i agentdefinitionen svarar 2 om
skriptet kraschar eller inte startar (`|| exit 2`).
"""

import json
import shlex
import sys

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
NEKA = 2


def skal_att_neka(kommando: str) -> str | None:
    """Skälet att neka kommandot, eller None om det bara läser PR:en."""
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


def las_kommando() -> str:
    """Kommandot i anropet, eller en tom sträng (som nekas) om anropet inte går att läsa."""
    try:
        return str(json.load(sys.stdin)["tool_input"]["command"])
    except (ValueError, KeyError, TypeError):
        return ""


def main() -> int:
    skal = skal_att_neka(las_kommando())
    if skal is None:
        return 0
    print(f"Förgranskaren får bara läsa PR:en: {skal}.", file=sys.stderr)
    return NEKA


if __name__ == "__main__":
    sys.exit(main())
