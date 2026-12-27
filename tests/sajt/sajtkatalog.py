"""Katalogen som sajttesterna prövar (FR-029, T114).

Utan miljövariabeln `SAJT_DIST` bygger `conftest.py` en egen katalog från ögonblicksbilden,
som i `make check`. I `publicera.yml` sätts `SAJT_DIST` till katalogen som bygget har gjort
från Sanity (till exempel `SAJT_DIST=dist`), så att det publicerade innehållet klarar samma
kontroller som en kodändring innan det når sajten. En relativ sökväg räknas från
arbetskatalogen.

Företagsuppgifterna som testerna väntar sig läses ur samma fil som bygget använde (ägarens
beslut 2026-12-27, T114): filen i `DJPIGGVAR_FORETAG` när den är satt, annars
`config/foretag.toml` för en katalog i `SAJT_DIST`, som `python -m djpiggvar.ingangar.bygg`,
och `tests/data/foretag.toml` när `conftest.py` bygger från ögonblicksbilden.
"""

import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

MILJOVARIABEL = "SAJT_DIST"
FORETAG_VARIABEL = "DJPIGGVAR_FORETAG"
ROT = Path(__file__).resolve().parents[2]
BYGGETS_FORETAG = ROT / "config" / "foretag.toml"
TESTDATANS_FORETAG = ROT / "tests" / "data" / "foretag.toml"


def byggd_katalog(miljo: Mapping[str, str]) -> Path | None:
    """Den redan byggda katalogen i `SAJT_DIST`, eller `None` när variabeln saknas eller är
    tom. En katalog som inte finns ger fel, så att testerna inte prövar fel sajt."""
    varde = miljo.get(MILJOVARIABEL)
    if not varde:
        return None
    katalog = Path(varde).resolve()
    if not katalog.is_dir():
        raise FileNotFoundError(f"{MILJOVARIABEL}={varde}: katalogen finns inte.")
    return katalog


def foretagets_fil(miljo: Mapping[str, str]) -> Path:
    """Filen med företagsuppgifterna som sajten byggdes med."""
    vald = miljo.get(FORETAG_VARIABEL)
    if vald:
        return Path(vald).resolve()
    if miljo.get(MILJOVARIABEL):
        return BYGGETS_FORETAG
    return TESTDATANS_FORETAG


def las_foretaget(miljo: Mapping[str, str]) -> dict[str, Any]:
    """Företagsuppgifterna i filen som sajten byggdes med."""
    with foretagets_fil(miljo).open("rb") as fil:
        return tomllib.load(fil)
