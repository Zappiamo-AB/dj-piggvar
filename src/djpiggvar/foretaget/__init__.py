"""Företaget: Zappiamo AB:s uppgifter (kontextkartan). Publicerat språk för andra kontexter."""

from djpiggvar.foretaget.adaptrar.toml_foretag import las_foretagsuppgifter
from djpiggvar.foretaget.doman.foretagsuppgifter import (
    Adress,
    FelIForetagsuppgifter,
    Foretagsuppgifter,
    Personuppgiftsbitrade,
)

__all__ = [
    "Adress",
    "FelIForetagsuppgifter",
    "Foretagsuppgifter",
    "Personuppgiftsbitrade",
    "las_foretagsuppgifter",
]
