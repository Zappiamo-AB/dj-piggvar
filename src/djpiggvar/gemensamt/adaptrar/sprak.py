"""Språkfiler med systemtexter: gränssnitt, felmeddelanden, prisrader och mejl (FR-024)."""

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class OkantTextId(KeyError):
    """Ett text-id som inte finns i språkfilen."""


@dataclass(frozen=True)
class Sprakfil:
    """Alla texter för ett språk, hämtade med punktnotation: `sprak.text("fel.allmant")`."""

    texter: dict[str, Any]

    @classmethod
    def las(cls, fil: Path) -> "Sprakfil":
        return cls(tomllib.loads(fil.read_text(encoding="utf-8")))

    def har(self, text_id: str) -> bool:
        try:
            self._sla_upp(text_id)
        except OkantTextId:
            return False
        return True

    def text(self, text_id: str, **varden: object) -> str:
        """Texten för `text_id`, med `{namn}` ersatta av `varden`."""
        mall = self._sla_upp(text_id)
        return mall.format(**varden) if varden else mall

    def _sla_upp(self, text_id: str) -> str:
        nod: Any = self.texter
        for del_ in text_id.split("."):
            if not isinstance(nod, dict) or del_ not in nod:
                raise OkantTextId(f"Okänt text-id: {text_id}")
            nod = nod[del_]
        if not isinstance(nod, str):
            raise OkantTextId(f"Text-id pekar inte på en text: {text_id}")
        return nod
