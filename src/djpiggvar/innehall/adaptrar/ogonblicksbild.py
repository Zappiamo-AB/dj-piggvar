"""Innehållskälla från JSON-filer i en katalog (tests/data/innehall/), research R15.

Varje dokumenttyp har en fil, `<typ>.json`. Filerna har redan den form som `Dokumentkalla`
gör om till värdeobjekt, så källan behöver bara läsa dem.

`spara_ogonblicksbild` skriver dokument i samma form till en katalog. Bygget från Sanity sparar
så det innehåll det hämtade i `build/innehall/` (T383 (a)).
"""

import json
import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from djpiggvar.innehall.adaptrar.dokumentkalla import Dokument, Dokumentkalla


@dataclass(frozen=True)
class Ogonblicksbild(Dokumentkalla):
    katalog: Path

    def _las(self, typ: str) -> Any:
        return json.loads((self.katalog / f"{typ}.json").read_text(encoding="utf-8"))

    def _dokumenten(self, typ: str) -> list[Dokument]:
        return list(self._las(typ))

    def _enskilt(self, typ: str) -> Dokument | None:
        """Dokumentet, eller `None` när katalogen saknar filen (fakta, research R55)."""
        if not (self.katalog / f"{typ}.json").exists():
            return None
        return dict(self._las(typ))


def las_ogonblicksbild(katalog: Path) -> Ogonblicksbild:
    return Ogonblicksbild(katalog)


def spara_ogonblicksbild(katalog: Path, dokument: Mapping[str, Any]) -> None:
    """Skriver dokumenten, `<typ>.json` per typ, till katalogen. Det som fanns i katalogen tas
    bort först, så att ingen typ från ett tidigare bygge blir kvar."""
    if katalog.exists():
        shutil.rmtree(katalog)
    katalog.mkdir(parents=True)
    for typ, innehall in dokument.items():
        text = json.dumps(innehall, ensure_ascii=False, indent=2)
        (katalog / f"{typ}.json").write_text(text + "\n", encoding="utf-8")
