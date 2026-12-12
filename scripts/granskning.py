"""Sammanställer det visuella granskningsunderlaget för en PR (research R30).

Jämför skärmbilderna i `--fore` (main) och `--efter` (PR:en), kopierar ändrade bilder, bevis
och flöden till `--ut` och skriver PR-kommentaren `kommentar.md`. Bilderna länkas från
`--bas-url`, där arbetsflödet publicerar `--ut`.

    uv run python scripts/granskning.py --fore granskning/fore --efter granskning/efter \
        --ut publicera --bas-url https://raw.githubusercontent.com/... --kortsha abc1234
"""

import argparse
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops

MARKOR = "<!-- visuell-granskning -->"
TROSKEL_PIXEL = 24  # skillnad per färgkanal som räknas som ändrad
TROSKEL_ANDEL = 0.0005  # andel ändrade pixlar innan en sida räknas som ändrad


@dataclass(frozen=True)
class Jamforelse:
    namn: str
    status: str  # "ny", "borttagen", "ändrad" eller "oförändrad"
    andel: float = 0.0


def jamfor(fore: Path | None, efter: Path | None, namn: str) -> Jamforelse:
    if fore is None:
        return Jamforelse(namn, "ny")
    if efter is None:
        return Jamforelse(namn, "borttagen")
    with Image.open(fore) as a, Image.open(efter) as b:
        if a.size != b.size:
            return Jamforelse(namn, "ändrad", 1.0)
        skillnad = ImageChops.difference(a.convert("RGB"), b.convert("RGB")).convert("L")
        histogram = skillnad.histogram()
        andrade = sum(histogram[TROSKEL_PIXEL:])
        andel = andrade / (a.size[0] * a.size[1])
    return Jamforelse(namn, "ändrad" if andel > TROSKEL_ANDEL else "oförändrad", andel)


def _bild(url: str, alt: str, bredd: int = 420) -> str:
    return f'<img src="{url}" alt="{alt}" width="{bredd}">'


def _gif(video: Path, mal: Path) -> bool:
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        return False
    filter_ = "fps=10,scale=720:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse"
    resultat = subprocess.run(
        [ffmpeg, "-loglevel", "error", "-y", "-i", str(video), "-vf", filter_, str(mal)],
        check=False,
    )
    return resultat.returncode == 0


def _avsnitt_bevis(efter: Path, ut: Path, bas_url: str) -> list[str]:
    rader = ["### Bevis per acceptansscenario", ""]
    bevis = sorted((efter / "bevis").glob("*.png"))
    if not bevis:
        return [*rader, "Inga scenarier med bevis i den här PR:en.", ""]
    (ut / "bevis").mkdir(exist_ok=True)
    rader += ["| Scenario | Slutläge |", "|---|---|"]
    for fil in bevis:
        shutil.copy(fil, ut / "bevis" / fil.name)
        rader.append(f"| `{fil.stem}` | {_bild(f'{bas_url}/bevis/{fil.name}', fil.stem)} |")
    return [*rader, ""]


def _cell(bilder: dict[str, Path], namn: str, del_: str, ut: Path, bas_url: str) -> str:
    if namn not in bilder:
        return "–"
    shutil.copy(bilder[namn], ut / "sidor" / f"{del_}-{namn}")
    return _bild(f"{bas_url}/sidor/{del_}-{namn}", f"{del_} {namn}", 360)


def _avsnitt_sidor(fore: Path, efter: Path, ut: Path, bas_url: str) -> list[str]:
    fore_bilder = {f.name: f for f in (fore / "sidor").glob("*.png")}
    efter_bilder = {f.name: f for f in (efter / "sidor").glob("*.png")}
    resultat = [
        jamfor(fore_bilder.get(namn), efter_bilder.get(namn), namn)
        for namn in sorted(set(fore_bilder) | set(efter_bilder))
    ]
    andrade = [r for r in resultat if r.status != "oförändrad"]
    rader = ["### Sidor som skiljer sig från main", ""]
    if andrade:
        (ut / "sidor").mkdir(exist_ok=True)
        rader += ["| Sida | Före (main) | Efter (PR) |", "|---|---|---|"]
        for r in andrade:
            fore_cell = _cell(fore_bilder, r.namn, "fore", ut, bas_url)
            efter_cell = _cell(efter_bilder, r.namn, "efter", ut, bas_url)
            etikett = f"`{r.namn.removesuffix('.png')}` ({r.status}, {r.andel:.1%})"
            rader.append(f"| {etikett} | {fore_cell} | {efter_cell} |")
    else:
        rader.append("Inga sidor ser annorlunda ut än i main.")
    oforandrade = [r.namn.removesuffix(".png") for r in resultat if r.status == "oförändrad"]
    if oforandrade:
        rader += ["", "Oförändrade: " + ", ".join(f"`{n}`" for n in oforandrade)]
    return [*rader, ""]


def _avsnitt_floden(efter: Path, ut: Path, bas_url: str) -> list[str]:
    videor = sorted((efter / "video").glob("*.webm"))
    if not videor:
        return []
    (ut / "floden").mkdir(exist_ok=True)
    rader = ["### Flöden", ""]
    for video in videor:
        gif = ut / "floden" / f"{video.stem}.gif"
        if _gif(video, gif):
            url = f"{bas_url}/floden/{gif.name}"
            rader += [f"**{video.stem}**", "", _bild(url, video.stem, 720), ""]
    return [*rader, "Originalvideorna finns under *Artifacts* i körningen."]


def sammanstall(fore: Path, efter: Path, ut: Path, bas_url: str, kortsha: str) -> str:
    ut.mkdir(parents=True, exist_ok=True)
    rader = [MARKOR, "## Visuellt granskningsunderlag", "", f"Commit `{kortsha}`.", ""]
    rader += _avsnitt_bevis(efter, ut, bas_url)
    rader += _avsnitt_sidor(fore, efter, ut, bas_url)
    rader += _avsnitt_floden(efter, ut, bas_url)
    return "\n".join(rader) + "\n"


def main() -> None:
    tolk = argparse.ArgumentParser(description=__doc__)
    tolk.add_argument("--fore", type=Path, required=True)
    tolk.add_argument("--efter", type=Path, required=True)
    tolk.add_argument("--ut", type=Path, required=True)
    tolk.add_argument("--bas-url", required=True)
    tolk.add_argument("--kortsha", required=True)
    argument = tolk.parse_args()
    text = sammanstall(
        argument.fore, argument.efter, argument.ut, argument.bas_url, argument.kortsha
    )
    (argument.ut / "kommentar.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
