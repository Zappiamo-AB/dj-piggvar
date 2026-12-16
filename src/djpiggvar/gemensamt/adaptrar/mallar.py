"""Den delade Jinja2-miljön för sidor, HTML-svar från API:t och mejl (research R2, DRY).

Jinja2 importeras först när miljön skapas, inte när modulen importeras. API-Lambdan använder
filtren även för JSON-svaren, och Jinja2 tar cirka 45 ms att importera vid kall start
(T186, research R1).
"""

import importlib
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import TYPE_CHECKING

from djpiggvar.gemensamt.adaptrar.klocka import STOCKHOLM

if TYPE_CHECKING:
    from jinja2 import Environment

VECKODAGAR = ("mån", "tis", "ons", "tor", "fre", "lör", "sön")
MANADER = ("jan", "feb", "mar", "apr", "maj", "jun", "jul", "aug", "sep", "okt", "nov", "dec")


def kronor(belopp: int) -> str:
    """Hela kronor med mellanslag som tusentalsavgränsare: 9375 → "9 375 kr"."""
    return f"{belopp:,}".replace(",", " ") + " kr"


def datum(dag: date) -> str:
    """Datum med veckodag och kort månad: "mån 14 jun 2027"."""
    return f"{VECKODAGAR[dag.weekday()]} {dag.day} {MANADER[dag.month - 1]} {dag.year}"


def tidsintervall(start: time, timmar: int) -> str:
    """Start- och sluttid, även över midnatt: (20:00, 5) → "20:00–01:00"."""
    slut = (datetime.combine(date.min, start) + timedelta(hours=timmar)).time()
    return f"{start:%H:%M}–{slut:%H:%M}"


def klockslag(tid: datetime) -> str:
    """Klockslaget i svensk tid, med punkt som i kontraktets exempel: "14.03"."""
    return tid.astimezone(STOCKHOLM).strftime("%H.%M")


def skapa_miljo(mallkatalog: Path) -> "Environment":
    """Jinja2-miljö med autoescape, strikta variabler och projektets filter."""
    jinja2 = importlib.import_module("jinja2")
    miljo: Environment = jinja2.Environment(
        loader=jinja2.FileSystemLoader(mallkatalog),
        autoescape=jinja2.select_autoescape(["html", "j2"]),
        undefined=jinja2.StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )
    miljo.filters["kronor"] = kronor
    miljo.filters["datum"] = datum
    return miljo
