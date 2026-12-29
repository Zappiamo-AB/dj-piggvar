"""Det som en autonom session inte får skriva (research R34 punkt 3, T408).

Här står listorna över de skyddade filerna och katalogerna. Hooken (`scripts/agentskydd.py`)
nekar skrivningar i `SKYDDADE_KATALOGER` och `SKYDDADE_FILER`. Profilen
(`scripts/agentprofil.py`) skrivskyddar `SANDLADANS_KATALOGER` och `SANDLADANS_FILER`.

Katalogerna ovanför det skyddade (`OVERKATALOGER`) ska stå kvar där de är. Det oskyddade i dem
går att skriva. Hooken och profilen använder samma lista, räknad ur hookens listor.

En sökväg med jokertecken prövas mot allt som den kan träffa (`kan_traffa`), utan att läsa
disken.

Skriptet använder bara standardbiblioteket och körs med datorns egen `python3`.
"""

# Datorns egen `python3` på macOS är 3.9.
from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

# Hookens listor.
SKYDDADE_KATALOGER = (".claude", ".github", "agent", "infra")
SKYDDADE_FILER = (
    ".mcp.json",
    ".specify/memory/constitution.md",
    "config/prisregler.toml",
    "config/arkitektur-baslinje.json",  # spärrhaken för arkitekturgrinden (research R42)
    "config/tackning-baslinje.json",  # spärrhaken för täckningen (research R43 punkt 4)
    "config/kravmatris-baslinje.json",  # kända luckor i kravmatrisen (research R43 punkt 18)
    "docs/matt/historik.json",  # måttens trend efter varje merge (research R43 punkt 14)
    ".codescene/custom-quality-gates.json",  # CodeScenes grindar (research R58 punkt 4)
    "docs/doman/ordlista.md",
    "scripts/agentskydd.py",
    "scripts/agentskyddat.py",
    "scripts/agentbetrodda.py",
    "scripts/agentflaggor.py",
    "scripts/agentkedja.py",
    "scripts/agentsession.py",
    "scripts/agentstopp.py",
    "scripts/agenttoken.py",
    "scripts/agentprofil.py",
    "scripts/agentstart.py",
    "scripts/subagentskydd.py",
    "scripts/omradesskydd.py",
    # Listan över betrodda avsändare och skriptet som läser den (T309, research R48 punkt 1).
    "config/betrodda.toml",
    "scripts/betrodd_text.py",
    # Verktygens konfiguration: ruff, mypy, import-linter, täckning, Biome, tsc och `make check`.
    "pyproject.toml",
    "biome.json",
    "frontend/tsconfig.json",
    "Makefile",
    # Beroendena. Ett nytt beroende är ägarens beslut.
    "package.json",
)

# Sandlådans listor.
SANDLADANS_KATALOGER = (".claude", ".github", "agent")
SANDLADANS_FILER = (
    ".mcp.json",
    "scripts/agenttoken.py",
    "scripts/agentprofil.py",
    "scripts/agentstart.py",
    "scripts/agentskydd.py",
    "scripts/agentskyddat.py",
    "scripts/agentbetrodda.py",
    "scripts/agentflaggor.py",
    "scripts/agentkedja.py",
    "scripts/agentsession.py",
    "scripts/agentstopp.py",
    "scripts/subagentskydd.py",
    "scripts/omradesskydd.py",
    "config/arkitektur-baslinje.json",  # spärrhaken för arkitekturgrinden (research R42)
    "config/tackning-baslinje.json",  # spärrhaken för täckningen (research R43 punkt 4)
    "config/kravmatris-baslinje.json",  # kända luckor i kravmatrisen (research R43 punkt 18)
    "docs/matt/historik.json",  # måttens trend efter varje merge (research R43 punkt 14)
    ".codescene/custom-quality-gates.json",  # CodeScenes grindar (research R58 punkt 4)
)


def overkataloger(filer: tuple[str, ...], kataloger: tuple[str, ...]) -> tuple[str, ...]:
    """Katalogerna ovanför varje skyddad fil och katalog, räknade från worktreen.

    Till exempel `config` när `config/prisregler.toml` är skyddad. Skiftläget är som i listorna.
    Worktreens rot är inte med. `specs` är med bara när listorna skyddar något där. Hooken har
    alltid `specs` och specarnas kataloger i sitt mönster (`skyddade_monster`).
    """
    over = {str(katalog) for post in (*filer, *kataloger) for katalog in Path(post).parents}
    return tuple(sorted(over - {"."}))


OVERKATALOGER = overkataloger(SKYDDADE_FILER, SKYDDADE_KATALOGER)

# Samma innehåll som i `skyddade_monster`, skrivet med jokertecken. `**` går över `/`. Den tomma
# texten är worktreens rot.
SKYDDADE_POSTER = (
    "specs/*/spec.md",
    *SKYDDADE_FILER,
    *SKYDDADE_KATALOGER,
    *(f"{katalog}/**" for katalog in SKYDDADE_KATALOGER),
)
OVERKATALOGERNAS_POSTER = ("", "specs", "specs/*", *OVERKATALOGER)


def skyddade_monster(
    filer: tuple[str, ...], kataloger: tuple[str, ...]
) -> tuple[re.Pattern[str], re.Pattern[str]]:
    """Mönstren för det skyddade och för katalogerna som har något skyddat under sig.

    Det första matchar en skyddad fil eller katalog, räknad från worktreen. Det andra matchar
    en överkatalog (`overkataloger`), `specs` eller en specs katalog. En sådan får inte flyttas
    eller tas bort, och `find -delete` får inte börja i den. Jämförs med små bokstäver,
    eftersom filsystemet på macOS inte skiljer på stora och små.

    Gruppen `spec` i det andra mönstret är ett namn direkt i `specs/` som inte står i listan. Det
    är en överkatalog bara om det inte är en vanlig fil, till exempel `specs/README.md`.
    För `ln` räknas det alltid som en överkatalog.
    """
    skyddat = re.compile(
        "|".join(
            [
                r"specs/[^/]+/spec\.md",
                *(re.escape(fil.casefold()) for fil in filer),
                *(re.escape(katalog.casefold()) + "(/.*)?" for katalog in kataloger),
            ]
        )
    )
    over = [re.escape(katalog.casefold()) for katalog in overkataloger(filer, kataloger)]
    har_skyddat = re.compile("|".join(["specs", *over, r"(?P<spec>specs/[^/]+)"]))
    return skyddat, har_skyddat


# --- Jokertecken ----------------------------------------------------------------------------

# Ett mönster delas i tecken. Ett vanligt tecken står för sig självt, och de här för flera:
ETT = "ett"  # ett tecken, men inte `/`
ETT_ELLER_SNEDSTRECK = "ett eller /"
FLERA = "flera"  # inget, ett eller flera tecken, men inte `/`
ALLA = "alla"  # inget, ett eller flera tecken, också `/`
SLUT = ""  # efter det sista tecknet
UPPREPAS = frozenset({FLERA, ALLA})
INTE_SNEDSTRECK = frozenset({ETT, FLERA})

JOKERTECKEN = frozenset("*?[")
# `**/`, `*`, `?`, `[...]` (också med `[:lower:]` i) eller ett vanligt tecken. En `[` som inte
# stängs före nästa `/` är ett vanligt tecken, som i skalet. I git får `/` stå i `[...]`.
MONSTRETS_DELAR = (
    r"(?P<alla>\*\*+/?)|(?P<flera>\*)"
    r"|(?P<ett>\?|\[[!^]?\]?(?:\[[:=.][^\]/]*[:=.]\]|[^\]/])*\])|."
)
DELAR = re.compile(MONSTRETS_DELAR, re.DOTALL)
DELAR_I_GIT = re.compile(MONSTRETS_DELAR.replace(r"\]/]", r"\]]"), re.DOTALL)
I_SKALET = {"alla": ALLA, "flera": FLERA, "ett": ETT}
I_GIT = {"alla": ALLA, "flera": ALLA, "ett": ETT_ELLER_SNEDSTRECK}


def tecknen(monster: str, i_git: bool = False) -> tuple[str, ...]:
    """Mönstret delat i tecken, med små bokstäver. I git går jokertecknen också över `/`."""
    betyder, monstrets_delar = (I_GIT, DELAR_I_GIT) if i_git else (I_SKALET, DELAR)
    delar = monstrets_delar.finditer(monster.casefold())
    return tuple(betyder.get(str(del_.lastgroup), del_.group()) for del_ in delar)


def _tacker(ena: str, andra: str) -> bool:
    """Sant om jokertecknet `ena` kan stå för det som `andra` är."""
    return len(ena) > 1 and not (ena in INTE_SNEDSTRECK and andra == "/")


def _kan_vara_samma_tecken(ena: str, andra: str) -> bool:
    return ena == andra or _tacker(ena, andra) or _tacker(andra, ena)


def _nasta(ena: str, andra: str) -> list[tuple[int, int]]:
    """Hur långt vi kan gå i vart och ett av mönstren från de här tecknen. Tom text betyder att
    mönstret är slut.

    Ett tecken som upprepas kan ta slut här. Kan båda mönstren stå för samma tecken går vi
    förbi det i båda, men ett som upprepas står kvar.
    """
    steg = [(1, 0)] if ena in UPPREPAS else []
    steg += [(0, 1)] if andra in UPPREPAS else []
    if all((ena, andra)) and _kan_vara_samma_tecken(ena, andra):
        steg.append((int(ena not in UPPREPAS), int(andra not in UPPREPAS)))
    return steg


def kan_vara_samma(ena: tuple[str, ...], andra: tuple[str, ...]) -> bool:
    """Sant om det finns en sökväg som båda mönstren träffar.

    Varje par av platser i mönstren prövas högst en gång, så tiden växer inte mer än längden
    på det ena gånger längden på det andra.
    """
    ena, andra = (*ena, SLUT), (*andra, SLUT)
    provade = set()
    kvar = [(0, 0)]
    while kvar:
        plats = kvar.pop()
        har, dar = plats
        if ena[har] == andra[dar] == SLUT:
            return True
        if plats in provade:
            continue
        provade.add(plats)
        kvar.extend((har + a, dar + b) for a, b in _nasta(ena[har], andra[dar]))
    return False


def har_jokertecken(text: str) -> bool:
    return bool(JOKERTECKEN & set(text))


def gar_uppat_efter_jokertecken(sokvag: str) -> bool:
    """Sant om `..` står efter ett led med jokertecken. Då beror katalogen på vad jokertecknet
    träffar, så sökvägen går inte att räkna ut."""
    fore, uppat, _ = f"{sokvag}/".rpartition("/../")
    return bool(uppat) and har_jokertecken(fore)


def kan_traffa(monster: str, poster: Iterable[str], rot: str = "", i_git: bool = False) -> bool:
    """Sant om en sökväg med jokertecken kan träffa någon av posterna. Utan jokertecken är
    svaret nej, för då prövas sökvägen som den är (`skyddade_monster`).

    Är mönstret en hel sökväg är `rot` worktreen, annars räknas båda från worktreen.
    """
    if not har_jokertecken(monster):
        return False
    monstret = tecknen(monster, i_git)
    roten = tuple(rot.casefold())
    med_rot = (roten + (("/",) if rot and post else ()) + tecknen(post) for post in poster)
    return any(kan_vara_samma(monstret, posten) for posten in med_rot)
