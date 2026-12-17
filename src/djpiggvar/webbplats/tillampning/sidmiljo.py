"""Mallmiljön för sajtens sidor, med det som varje sida använder (sidhuvud och sidfot).

Används av bygget och av API:ts HTML-svar, så att båda renderar sidorna likadant.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from jinja2 import Environment

from djpiggvar.foretaget import Foretagsuppgifter
from djpiggvar.gemensamt.adaptrar.mallar import skapa_miljo
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil


@dataclass(frozen=True)
class Sidunderlag:
    """Det som mallmiljön behöver. `faltregler` är förfrågans regler per fält, och mallen
    skriver ut dem som HTML-attribut."""

    mallar: Path
    sprak: Sprakfil
    foretag: Foretagsuppgifter
    bas_url: str
    faltregler: Mapping[str, Mapping[str, str | int]]


def skapa_sidmiljo(underlag: Sidunderlag) -> Environment:
    miljo = skapa_miljo(underlag.mallar)
    miljo.globals.update(
        t=underlag.sprak.text,
        bas_url=underlag.bas_url,
        foretag=underlag.foretag,
        faltregler=underlag.faltregler,
    )
    return miljo
