"""Gör webbversioner av ett foto: AVIF, WebP och JPEG i flera bredder, utan metadata.

Används för bilder i ögonblicksbilden tills de laddas upp i CMS:et (US4, research R20).
All metadata, även GPS-position och kameramodell, tas bort.

Användning (Pillow behövs bara här, inte i projektet):
    sips -s format png IMG.HEIC --out /tmp/img.png   # HEIC från iPhone
    uv run --with "pillow>=11.3" python scripts/bildvarianter.py /tmp/img.png static/bilder/namn \
        --format 16:9 --fokus 0.5,0.6 --sudda 0.33,0.36,0.47,0.50

`--sudda` suddar ut ett område (till exempel gäster som inte ska kunna kännas igen), i andelar
av originalbildens bredd och höjd: vänster,topp,höger,botten. Flaggan kan upprepas.
"""

import argparse
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

BREDDER = (640, 1024, 1600, 2400)
KVALITET = {"avif": 55, "webp": 78, "jpg": 80}


def _sudda(bild: Image.Image, omraden: list[tuple[float, ...]], styrka: float) -> Image.Image:
    """Suddar ut områden med mjuka kanter, så att ingen skarp ruta syns."""
    if not omraden:
        return bild
    bredd, hojd = bild.size
    radie = styrka * bredd / 1000
    suddig = bild.filter(ImageFilter.GaussianBlur(radie))
    mask = Image.new("L", bild.size, 0)
    rita = ImageDraw.Draw(mask)
    for v, t, h, b in omraden:
        rita.rounded_rectangle(
            (v * bredd, t * hojd, h * bredd, b * hojd), radius=radie * 2, fill=255
        )
    mask = mask.filter(ImageFilter.GaussianBlur(radie * 1.5))
    return Image.composite(suddig, bild, mask)


def _beskar(bild: Image.Image, format_: str, fokus: tuple[float, float]) -> Image.Image:
    bredd_del, hojd_del = (int(x) for x in format_.split(":"))
    mal = bredd_del / hojd_del
    bredd, hojd = bild.size
    if bredd / hojd > mal:
        ny_bredd = round(hojd * mal)
        vanster = round((bredd - ny_bredd) * fokus[0])
        return bild.crop((vanster, 0, vanster + ny_bredd, hojd))
    ny_hojd = round(bredd / mal)
    topp = round((hojd - ny_hojd) * fokus[1])
    return bild.crop((0, topp, bredd, topp + ny_hojd))


@dataclass(frozen=True)
class Bearbetning:
    format_: str
    fokus: tuple[float, float]
    sudda: list[tuple[float, ...]]
    styrka: float


def gor_varianter(kalla: Path, mal: Path, bearbetning: Bearbetning) -> None:
    with Image.open(kalla) as original:
        hel = ImageOps.exif_transpose(original).convert("RGB")
        hel = _sudda(hel, bearbetning.sudda, bearbetning.styrka)
        bild = _beskar(hel, bearbetning.format_, bearbetning.fokus)
    mal.parent.mkdir(parents=True, exist_ok=True)
    for bredd in BREDDER:
        if bredd > bild.width:
            continue
        hojd = round(bild.height * bredd / bild.width)
        storlek = bild.resize((bredd, hojd), Image.Resampling.LANCZOS)
        for typ, kvalitet in KVALITET.items():
            fil = mal.parent / f"{mal.name}-{bredd}.{typ}"
            # Ingen exif eller annan metadata skickas med till save(): GPS och kamera försvinner.
            storlek.save(fil, quality=kvalitet, optimize=True) if typ == "jpg" else storlek.save(
                fil, quality=kvalitet
            )
            print(f"{fil}  {bredd}x{hojd}  {fil.stat().st_size // 1024} kB")


def main() -> None:
    tolk = argparse.ArgumentParser(description=__doc__)
    tolk.add_argument("kalla", type=Path)
    tolk.add_argument("mal", type=Path, help="Sökväg och namn utan ändelse")
    tolk.add_argument(
        "--format", default="16:9", help="Bildformat efter beskärning, till exempel 16:9"
    )
    tolk.add_argument(
        "--fokus", default="0.5,0.5", help="Var beskärningen ska ligga, 0–1 i x och y"
    )
    tolk.add_argument("--sudda", action="append", default=[], help="Område att sudda: v,t,h,b")
    tolk.add_argument(
        "--styrka", type=float, default=6.0, help="Suddets radie i promille av bredden"
    )
    argument = tolk.parse_args()
    fx, fy = (float(v) for v in argument.fokus.split(","))
    omraden = [tuple(float(v) for v in o.split(",")) for o in argument.sudda]
    bearbetning = Bearbetning(argument.format, (fx, fy), omraden, argument.styrka)
    gor_varianter(argument.kalla, argument.mal, bearbetning)


if __name__ == "__main__":
    main()
