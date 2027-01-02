"""Avgör om en PR kan ändra det som syns på sajten (research R30, T191).

Listan över filer som säkert inte påverkar sajten står på ett ställe: `paths-ignore` i
`.github/workflows/granskning.yml`. CI-jobbet för bygge, sajttester och end-to-end läser samma
lista, så att de två arbetsflödena aldrig gör olika bedömningar. Hoppar CI över testerna finns
inget granskningsunderlag att publicera (`.github/workflows/underlag.yml`). Körs av
`.github/workflows/ci.yml` med de ändrade filerna på standard in:

    git diff --name-only --no-renames HEAD^1 HEAD | python3 scripts/sajtandring.py

Skriver `sajt=true` om någon fil kan påverka sajten, annars `sajt=false`. Skriptet använder bara
standardbiblioteket, så att arbetsflödet kan köra det före `uv sync`.
"""

import re
import sys
from pathlib import Path

ARBETSFLODE = Path(__file__).resolve().parents[1] / ".github/workflows/granskning.yml"
LISTRAD = re.compile(r'^\s+- "(?P<monster>[^"]+)"\s*$')
# Ändringar i CI-jobbet eller i skriptet prövas av jobbet, fast granskningen hoppar över dem.
KOR_ALLTID = frozenset({".github/workflows/ci.yml", "scripts/sajtandring.py"})


def las_undantag(yaml_text: str) -> list[str]:
    """Mönstren under `paths-ignore:`, ett per rad som `- "docs/**"`."""
    monster: list[str] = []
    i_listan = False
    for rad in yaml_text.splitlines():
        if rad.strip() == "paths-ignore:":
            i_listan = True
            continue
        if not i_listan or rad.strip().startswith("#"):
            continue
        traff = LISTRAD.match(rad)
        if traff is None:
            break
        monster.append(traff["monster"])
    return monster


def som_regex(monster: str) -> re.Pattern[str]:
    """Översätter GitHubs mönster: `**` matchar allt, `*` allt utom `/`, `**/` även ingenting."""
    delar = re.split(r"(\*\*/|\*\*|\*)", monster)
    ersattning = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*"}
    regex = "".join(ersattning.get(del_, re.escape(del_)) for del_ in delar)
    return re.compile(regex)


def paverkar_sajten(filer: list[str], undantag: list[str]) -> bool:
    """Sant om någon fil inte matchar något undantag. Inga filer räknas som en ändring."""
    if not filer or KOR_ALLTID.intersection(filer):
        return True
    monster = [som_regex(m) for m in undantag]
    return any(not any(m.fullmatch(fil) for m in monster) for fil in filer)


def main() -> None:
    filer = [rad.strip() for rad in sys.stdin if rad.strip()]
    undantag = las_undantag(ARBETSFLODE.read_text(encoding="utf-8"))
    svar = "true" if paverkar_sajten(filer, undantag) else "false"
    print(f"sajt={svar}")


if __name__ == "__main__":
    main()
