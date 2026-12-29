"""Det som en autonom session inte får skriva (research R34 punkt 3, T408).

Här står listorna över de skyddade filerna och katalogerna. Hooken (`scripts/agentskydd.py`)
nekar skrivningar i `SKYDDADE_KATALOGER` och `SKYDDADE_FILER`. Profilen
(`scripts/agentprofil.py`) skrivskyddar `SANDLADANS_KATALOGER` och `SANDLADANS_FILER`.

Katalogerna ovanför det skyddade (`OVERKATALOGER`) ska stå kvar där de är. Det oskyddade i dem
går att skriva. Hooken och profilen använder samma lista, räknad ur hookens listor.

Skriptet använder bara standardbiblioteket och körs med datorns egen `python3`.
"""

# Datorns egen `python3` på macOS är 3.9.
from __future__ import annotations

import re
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
