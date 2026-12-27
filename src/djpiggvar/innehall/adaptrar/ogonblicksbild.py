"""Innehållskälla från JSON-filer i en katalog (tests/data/innehall/), research R15.

Varje dokumenttyp har en fil, `<typ>.json`. Filerna har redan den form som `Dokumentkalla`
gör om till värdeobjekt, så källan behöver bara läsa dem.
"""

import json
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
