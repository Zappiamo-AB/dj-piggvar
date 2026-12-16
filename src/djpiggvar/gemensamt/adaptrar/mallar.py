"""Den delade Jinja2-miljön för sidor, HTML-svar från API:t och mejl (research R2, DRY)."""

from datetime import date, datetime, time, timedelta
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from djpiggvar.gemensamt.adaptrar.klocka import STOCKHOLM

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


def skapa_miljo(mallkatalog: Path) -> Environment:
    """Jinja2-miljö med autoescape, strikta variabler och projektets filter."""
    miljo = Environment(
        loader=FileSystemLoader(mallkatalog),
        autoescape=select_autoescape(["html", "j2"]),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )
    miljo.filters["kronor"] = kronor
    miljo.filters["datum"] = datum
    return miljo
