"""Bildkällor för `<picture>`: AVIF, WebP och JPEG i de bredder som finns (research R20)."""

import re
from dataclasses import dataclass
from pathlib import Path

FORMAT = ("avif", "webp", "jpg")
FALLBACK_BREDD = 1600


@dataclass(frozen=True)
class Bildkallor:
    """Allt mallen behöver för en responsiv bild."""

    srcset: dict[str, str]  # format → "url 640w, url 1024w, …"
    src: str
    bredd: int
    hojd: int


def bildkallor(bildkatalog: Path, fil: str, bildformat: tuple[int, int] = (16, 9)) -> Bildkallor:
    """Letar upp varianterna `<fil>-<bredd>.<format>` i bildkatalogen: de statiska, som
    scripts/bildvarianter.py skapar, och bilderna från CMS:et (T111)."""
    monster = re.compile(rf"^{re.escape(fil)}-(\d+)\.(avif|webp|jpg)$")
    bredder: dict[str, list[int]] = {typ: [] for typ in FORMAT}
    for varian in bildkatalog.glob(f"{fil}-*"):
        traff = monster.match(varian.name)
        if traff:
            bredder[traff.group(2)].append(int(traff.group(1)))
    if not bredder["jpg"]:
        raise FileNotFoundError(f"Bilden '{fil}' saknas i {bildkatalog}.")
    srcset = {
        typ: ", ".join(f"/bilder/{fil}-{b}.{typ} {b}w" for b in sorted(lista))
        for typ, lista in bredder.items()
        if lista
    }
    reserv = min(bredder["jpg"], key=lambda b: abs(b - FALLBACK_BREDD))
    return Bildkallor(
        srcset=srcset,
        src=f"/bilder/{fil}-{reserv}.jpg",
        bredd=reserv,
        hojd=round(reserv * bildformat[1] / bildformat[0]),
    )
