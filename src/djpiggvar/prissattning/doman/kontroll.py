"""Kontrollen av en prisförfrågan mot prisreglerna och kommunkopplingen (data-model §3).

Alla fel samlas, så att besökaren ser varje fält som behöver rättas på en gång.
Kontrollen tar dagens datum som argument, så att den förblir en ren funktion.
"""

from datetime import date

from djpiggvar.prissattning.doman.kommuner import (
    Kommunkoppling,
    OgiltigtPostnummer,
    normalisera_postnummer,
)
from djpiggvar.prissattning.doman.modeller import Faltfel, Prisforfragan
from djpiggvar.prissattning.doman.regler import Prisregler

EVENTTYP_OKAND = "fel.eventtyp_okand"
DATUM_PASSERAT = "fel.datum_passerat"
DATUM_FOR_LANGT_FRAM = "fel.datum_for_langt_fram"
TIMMAR_UTANFOR = "fel.timmar_utanfor"
POSTNUMMER_OGILTIGT = "fel.postnummer_ogiltigt"
POSTNUMMER_FINNS_INTE = "fel.postnummer_finns_inte"
TILLVAL_OKANT = "fel.tillval_okant"

FELTEXTER = frozenset(
    {
        EVENTTYP_OKAND,
        DATUM_PASSERAT,
        DATUM_FOR_LANGT_FRAM,
        TIMMAR_UTANFOR,
        POSTNUMMER_OGILTIGT,
        POSTNUMMER_FINNS_INTE,
        TILLVAL_OKANT,
    }
)
"""Text-id för felen här. Felen för tillval som kräver andra kommer från prisreglerna."""


def senaste_datum(idag: date) -> date:
    """Samma dag 24 månader senare. Den 29 februari blir den 28 februari."""
    if idag.month == 2 and idag.day == 29:
        return date(idag.year + 2, 2, 28)
    return idag.replace(year=idag.year + 2)


def kontrollera_forfragan(
    regler: Prisregler, kommuner: Kommunkoppling, forfragan: Prisforfragan, idag: date
) -> tuple[Faltfel, ...]:
    """Alla fel i prisförfrågan, i fältens ordning. Tom om förfrågan är giltig."""
    return (
        *_eventtyp(regler, forfragan),
        *_datum(forfragan, idag),
        *_timmar(regler, forfragan),
        *_postnummer(kommuner, forfragan),
        *_tillval(regler, forfragan),
    )


def _eventtyp(regler: Prisregler, forfragan: Prisforfragan) -> list[Faltfel]:
    if forfragan.eventtyp in regler.eventtyper:
        return []
    return [Faltfel("eventtyp", EVENTTYP_OKAND)]


def _datum(forfragan: Prisforfragan, idag: date) -> list[Faltfel]:
    if forfragan.datum < idag:
        return [Faltfel("datum", DATUM_PASSERAT)]
    if forfragan.datum > senaste_datum(idag):
        return [Faltfel("datum", DATUM_FOR_LANGT_FRAM)]
    return []


def _timmar(regler: Prisregler, forfragan: Prisforfragan) -> list[Faltfel]:
    if regler.timmar.min <= forfragan.timmar <= regler.timmar.max:
        return []
    return [Faltfel("timmar", TIMMAR_UTANFOR)]


def _postnummer(kommuner: Kommunkoppling, forfragan: Prisforfragan) -> list[Faltfel]:
    try:
        normalisera_postnummer(forfragan.postnummer)
    except OgiltigtPostnummer:
        return [Faltfel("postnummer", POSTNUMMER_OGILTIGT)]
    if not kommuner.har(forfragan.postnummer):
        return [Faltfel("postnummer", POSTNUMMER_FINNS_INTE)]
    return []


def _tillval(regler: Prisregler, forfragan: Prisforfragan) -> list[Faltfel]:
    """Okända tillval och tillval som saknar det de kräver (US1-8).

    Ett tillval som finns men inte för eventtypen ger inget fel. Beräkningen tar bort det
    (FR-060, US1-15).
    """
    fel = [
        Faltfel("tillval", TILLVAL_OKANT)
        for tillvals_id in sorted(forfragan.tillval)
        if regler.tillval_med_id(tillvals_id) is None
    ]
    for tillval in regler.tillval_for(forfragan.eventtyp):
        if tillval.id in forfragan.tillval and not set(tillval.kraver) <= forfragan.tillval:
            fel.append(Faltfel("tillval", tillval.kraver_text_id))
    return fel
