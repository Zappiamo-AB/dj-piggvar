"""Validerar konfigurationen: python -m djpiggvar.ingangar.validera (T047, `make validera`).

Kontrollerar prisreglerna (data-model §1), företagsuppgifterna (data-model §8) och att varje
text-id som koden och prisreglerna använder finns i `content/sv/ui.toml`. Avslutar med kod 1
och en lista över felen om något är fel. Företagsuppgifterna kan pekas om med miljövariabeln
DJPIGGVAR_FORETAG, som i bygget.
"""

import os
import sys
from pathlib import Path

from djpiggvar.foretaget import FelIForetagsuppgifter, las_foretagsuppgifter
from djpiggvar.forfragningar import FORFRAGAN_FELTEXTER
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.ingangar.sokvagar import projektrot
from djpiggvar.prissattning import (
    FELTEXTER,
    INDATA_FELTEXTER,
    FelIPrisreglerna,
    Prisregler,
    las_prisregler,
)
from djpiggvar.webbplats.tillampning.pris_och_boka import text_id_for_sidan

API_TEXTER = frozenset(
    {
        "fel.allmant",
        "fel.for_manga",
        "fel.for_manga_forfragningar",
        "fel.pris_andrat",
        "mojlig_dubblett.fraga",
    }
)


def validera(rot: Path, foretag_fil: Path) -> list[str]:
    """Alla fel i konfigurationen. Tom lista om allt är giltigt."""
    fel = _foretaget(foretag_fil)
    try:
        regler = las_prisregler(rot / "config" / "prisregler.toml")
    except FelIPrisreglerna as ogiltiga:
        return [f"Prisreglerna: {ogiltiga}", *fel]
    sprak = Sprakfil.las(rot / "content" / "sv" / "ui.toml")
    return fel + [f"Texten saknas i ui.toml: {text_id}" for text_id in _saknade(regler, sprak)]


def _foretaget(fil: Path) -> list[str]:
    try:
        las_foretagsuppgifter(fil)
    except (FelIForetagsuppgifter, FileNotFoundError) as ogiltiga:
        return [f"Företagsuppgifterna: {ogiltiga}"]
    return []


def _saknade(regler: Prisregler, sprak: Sprakfil) -> list[str]:
    kod = FELTEXTER | INDATA_FELTEXTER | FORFRAGAN_FELTEXTER | API_TEXTER
    behovs = regler.text_id() | kod | text_id_for_sidan(regler)
    return sorted(text_id for text_id in behovs if not sprak.har(text_id))


def main() -> None:
    rot = projektrot()
    foretag = Path(os.environ.get("DJPIGGVAR_FORETAG", rot / "config" / "foretag.toml"))
    fel = validera(rot, foretag)
    for rad in fel:
        print(rad, file=sys.stderr)
    if fel:
        raise SystemExit(1)
    print("Konfigurationen är giltig.")


if __name__ == "__main__":
    main()
