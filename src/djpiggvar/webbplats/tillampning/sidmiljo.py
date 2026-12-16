"""Mallmiljön för sajtens sidor, med det som varje sida använder (sidhuvud och sidfot).

Används av bygget och av API:ts HTML-svar, så att båda renderar sidorna likadant.
"""

from pathlib import Path
from typing import TYPE_CHECKING

from djpiggvar.foretaget import Foretagsuppgifter
from djpiggvar.gemensamt.adaptrar.mallar import skapa_miljo
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil

if TYPE_CHECKING:
    # Bara typen. Jinja2 importeras först när miljön skapas (T186, research R1).
    from jinja2 import Environment


def skapa_sidmiljo(
    mallar: Path, sprak: Sprakfil, foretag: Foretagsuppgifter, bas_url: str
) -> "Environment":
    miljo = skapa_miljo(mallar)
    miljo.globals.update(t=sprak.text, bas_url=bas_url, foretag=foretag)
    return miljo
