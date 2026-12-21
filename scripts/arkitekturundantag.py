"""Undantag i historikmåttet medan en user story utvecklas (T327, research R42 punkt 16).

Baslinjen kan ha listan `historik.undantag`. Varje undantag har kontextparet, specen och user
storyn, en motivering och ägarens beslut:

    {
      "kontexter": ["innehall", "webbplats"],
      "spec": "001",
      "user_story": "US3",
      "motivering": "...",
      "beslut": "Ägarens beslut 2026-12-21, issue #18"
    }

Undantaget gäller så länge user storyns fas i `specs/<spec>-*/tasks.md` har uppgifter som inte
är avbockade (`- [ ]`). Fasen är raderna mellan rubriken `## Phase N: User Story 3 - …` och
nästa rubrik `## `. Ett undantag som gäller hoppar bara över nya filpar i kontextparet i
historiken. Strukturen och dubbletterna prövas som förut.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import takewhile
from pathlib import Path
from typing import Any

from arkitekturhistorik import kontexten_for_filen

FALTEN = ("kontexter", "spec", "user_story", "motivering", "beslut")
UPPGIFT_KVAR = "- [ ]"


@dataclass(frozen=True)
class Undantaget:
    """Ett undantag ur baslinjen och antalet uppgifter som återstår i user storyns fas."""

    kontexter: frozenset[str]
    spec: str
    user_story: str
    uppgifter_kvar: int

    @property
    def namnen(self) -> str:
        return " och ".join(sorted(self.kontexter))

    @property
    def galler(self) -> bool:
        return self.uppgifter_kvar > 0

    def galler_text(self) -> str:
        uppgifter = "uppgift" if self.uppgifter_kvar == 1 else "uppgifter"
        return (
            f"Undantaget för {self.namnen} gäller medan {self.user_story} i spec {self.spec} "
            f"utvecklas: {self.uppgifter_kvar} {uppgifter} kvar. Nya filpar mellan kontexterna "
            "prövas inte i historiken."
        )

    def gatt_ut_text(self) -> str:
        return (
            f"Försämring: undantaget för {self.namnen} har gått ut, eftersom {self.user_story} "
            f"i spec {self.spec} inte har några uppgifter kvar. Gör så här, i den här ordningen: "
            "ta bort undantaget ur baslinjen, kör sedan `make arkitekturbaslinje` och "
            "motivera ändringen i PR:en."
        )


@dataclass(frozen=True)
class Undantagen:
    """Kontextparen med ett undantag som gäller, och paketet som filerna ligger i."""

    kontextpar: frozenset[frozenset[str]]
    paket: str

    @classmethod
    def som_galler(cls, undantagen: list[Undantaget], paket: str) -> Undantagen:
        kontextpar = frozenset(rad.kontexter for rad in undantagen if rad.galler)
        return cls(kontextpar, paket)

    def galler_for(self, filerna: tuple[str, ...]) -> bool:
        """Om filparet ligger i ett kontextpar med ett undantag som gäller."""
        kontexterna = [kontexten_for_filen(fil, self.paket) for fil in filerna]
        return frozenset(kontext for kontext in kontexterna if kontext) in self.kontextpar


def _kontrollera_falten(rad: dict[str, Any]) -> None:
    saknas = [faltet for faltet in FALTEN if not rad.get(faltet)]
    if saknas:
        raise SystemExit(
            f"Undantaget {rad.get('kontexter')} i baslinjen saknar fältet {', '.join(saknas)} "
            "(research R42 punkt 16)."
        )


def _specens_tasks(rot: Path, spec: str) -> Path:
    filerna = sorted((rot / "specs").glob(f"{spec}-*/tasks.md"))
    if not filerna:
        raise SystemExit(
            f"Ett undantag i baslinjen gäller spec {spec}, men specs/{spec}-*/tasks.md finns inte."
        )
    return filerna[0]


def _fasens_rader(text: str, user_story: str) -> list[str] | None:
    """Raderna i user storyns fas, eller None när fasen saknas."""
    nummer = re.escape(user_story.removeprefix("US"))
    rubriken = re.compile(rf"## Phase \d+: User Story {nummer} - ")
    rader = text.splitlines()
    for index, rad in enumerate(rader):
        if rubriken.match(rad):
            return list(takewhile(lambda nasta: not nasta.startswith("## "), rader[index + 1 :]))
    return None


def _uppgifter_kvar(rot: Path, spec: str, user_story: str) -> int:
    fil = _specens_tasks(rot, spec)
    fasen = _fasens_rader(fil.read_text(encoding="utf-8"), user_story)
    if fasen is None:
        raise SystemExit(
            f"Ett undantag i baslinjen gäller {user_story}, men {fil.relative_to(rot)} har "
            f"ingen fas för {user_story}."
        )
    return sum(1 for rad in fasen if rad.startswith(UPPGIFT_KVAR))


def _undantaget(rot: Path, rad: dict[str, Any]) -> Undantaget:
    _kontrollera_falten(rad)
    spec, user_story = str(rad["spec"]), str(rad["user_story"])
    return Undantaget(
        kontexter=frozenset(rad["kontexter"]),
        spec=spec,
        user_story=user_story,
        uppgifter_kvar=_uppgifter_kvar(rot, spec, user_story),
    )


def las_undantagen(rot: Path, historik: dict[str, Any]) -> list[Undantaget]:
    """Undantagen i baslinjens del `historik`. Ett ofullständigt undantag stoppar grinden."""
    return [_undantaget(rot, rad) for rad in historik.get("undantag", [])]
