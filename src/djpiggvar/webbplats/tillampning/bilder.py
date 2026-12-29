"""Bildkällor för `<picture>`: AVIF och WebP, och JPEG eller PNG som reserv, i de bredder som
finns (research R20)."""

import re
from dataclasses import dataclass
from pathlib import Path

FORMAT = ("avif", "webp", "jpg", "png")
RESERVFORMAT = ("jpg", "png")
"""Formaten som alla webbläsare visar. Kundernas logotyper har PNG, som kan vara genomskinlig."""
FALLBACK_BREDD = 1600


@dataclass(frozen=True)
class Bildkallor:
    """Allt mallen behöver för en responsiv bild."""

    srcset: dict[str, str]  # format → "url 640w, url 1024w, …"
    src: str
    bredd: int
    hojd: int


def _bredder_per_format(bildkatalog: Path, fil: str) -> dict[str, list[int]]:
    """Bredderna som finns av varianterna `<fil>-<bredd>.<format>`, per format."""
    monster = re.compile(rf"^{re.escape(fil)}-(\d+)\.({'|'.join(FORMAT)})$")
    bredder: dict[str, list[int]] = {typ: [] for typ in FORMAT}
    for varian in bildkatalog.glob(f"{fil}-*"):
        traff = monster.match(varian.name)
        if traff:
            bredder[traff.group(2)].append(int(traff.group(1)))
    return bredder


def bildkallor(bildkatalog: Path, fil: str, bildformat: tuple[int, int] = (16, 9)) -> Bildkallor:
    """Letar upp varianterna i bildkatalogen: de statiska, som scripts/bildvarianter.py skapar,
    och bilderna från CMS:et (T111). Reserven är JPEG, eller PNG när JPEG saknas (T388)."""
    bredder = _bredder_per_format(bildkatalog, fil)
    reservformat = next((typ for typ in RESERVFORMAT if bredder[typ]), None)
    if reservformat is None:
        raise FileNotFoundError(f"Bilden '{fil}' saknas i {bildkatalog}.")
    srcset = {
        typ: ", ".join(f"/bilder/{fil}-{b}.{typ} {b}w" for b in sorted(lista))
        for typ, lista in bredder.items()
        if lista
    }
    reserv = min(bredder[reservformat], key=lambda b: abs(b - FALLBACK_BREDD))
    return Bildkallor(
        srcset=srcset,
        src=f"/bilder/{fil}-{reserv}.{reservformat}",
        bredd=reserv,
        hojd=round(reserv * bildformat[1] / bildformat[0]),
    )
