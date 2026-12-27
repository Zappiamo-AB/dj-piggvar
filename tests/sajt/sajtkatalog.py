"""Katalogen som sajttesterna prövar (FR-029, T114).

Utan miljövariabeln `SAJT_DIST` bygger `conftest.py` en egen katalog från ögonblicksbilden,
som i `make check`. I `publicera.yml` sätts `SAJT_DIST` till katalogen som bygget har gjort
från Sanity (till exempel `SAJT_DIST=dist`), så att det publicerade innehållet klarar samma
kontroller som en kodändring innan det når sajten. En relativ sökväg räknas från
arbetskatalogen.
"""

from collections.abc import Mapping
from pathlib import Path

MILJOVARIABEL = "SAJT_DIST"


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
