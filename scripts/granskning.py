"""Sammanställer det visuella granskningsunderlaget för en PR (research R30).

Jämför skärmbilderna i `--fore` (main) och `--efter` (PR:en), kopierar ändrade bilder, bevis
och flöden till `--ut` och skriver PR-kommentaren `kommentar.md`. Bilderna länkas från
`--bas-url`, där arbetsflödet publicerar `--ut`.

Bilderna och videorna kommer från jobbet som kör PR:ens kod, och kommentaren börjar med en
känd markör, så den räknas som betrodd text. Därför godtas bara filnamn i känt format, och ett
annat namn ger ett fel innan något kopieras eller skrivs (T316, spec 002 US6 scenario 9,
research R48 punkt 4).

    uv run python scripts/granskning.py --fore granskning/fore --efter granskning/efter \
        --ut publicera --bas-url https://raw.githubusercontent.com/... --kortsha abc1234
"""

import argparse
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops

MARKOR = "<!-- visuell-granskning -->"
TROSKEL_PIXEL = 24  # skillnad i gråskala som räknar en pixel som ändrad (R49)
TROSKEL_ANTAL = 50  # fler ändrade pixlar än så räknar sidan som ändrad (R56)
# Ett scenario-id, sidnamn eller videonamn: små bokstäver och siffror, med - eller _ emellan.
NAMNET = re.compile(r"[a-z0-9]+(?:[_-][a-z0-9]+)*")
# Katalogerna från PR:ens jobb, och filändelsen som filerna där ska ha.
KATALOGERNA = (("sidor", ".png"), ("bevis", ".png"), ("video", ".webm"))


@dataclass(frozen=True)
class Jamforelse:
    namn: str
    status: str  # "ny", "borttagen", "ändrad" eller "oförändrad"
    andrade_pixlar: int | None = None  # None när det inte finns två bilder av samma storlek


def jamfor(fore: Path | None, efter: Path | None, namn: str) -> Jamforelse:
    """Sidan är ändrad när bildernas storlek skiljer sig eller fler än 50 pixlar har ändrats.

    Antalet beror inte på sidans längd (research R56), och kommentaren visar det (punkt 5).
    """
    if fore is None:
        return Jamforelse(namn, "ny")
    if efter is None:
        return Jamforelse(namn, "borttagen")
    with Image.open(fore) as a, Image.open(efter) as b:
        if a.size != b.size:
            return Jamforelse(namn, "ändrad")
        skillnad = ImageChops.difference(a.convert("RGB"), b.convert("RGB")).convert("L")
        histogram = skillnad.histogram()
        andrade = sum(histogram[TROSKEL_PIXEL:])
    return Jamforelse(namn, "ändrad" if andrade > TROSKEL_ANTAL else "oförändrad", andrade)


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


@dataclass(frozen=True)
class Publicering:
    """Katalogen som publiceras och adressen där den syns."""

    ut: Path
    bas_url: str


def _cell(bilder: dict[str, Path], namn: str, del_: str, publicering: Publicering) -> str:
    if namn not in bilder:
        return "–"
    shutil.copy(bilder[namn], publicering.ut / "sidor" / f"{del_}-{namn}")
    return _bild(f"{publicering.bas_url}/sidor/{del_}-{namn}", f"{del_} {namn}", 360)


def _sidorna(katalog: Path) -> dict[str, Path]:
    return {fil.name: fil for fil in (katalog / "sidor").glob("*.png")}


def _etiketten(r: Jamforelse) -> str:
    """Statusen, och för en ändrad sida antalet ändrade pixlar eller "ny storlek" (R56 punkt 5)."""
    namnet = f"`{r.namn.removesuffix('.png')}`"
    if r.status != "ändrad":
        return f"{namnet} ({r.status})"
    if r.andrade_pixlar is None:
        return f"{namnet} (ändrad, ny storlek)"
    return f"{namnet} (ändrad, {r.andrade_pixlar} pixlar)"


def _tabellen_med_andrade(
    andrade: list[Jamforelse], fore: Path, efter: Path, publicering: Publicering
) -> list[str]:
    (publicering.ut / "sidor").mkdir(exist_ok=True)
    fore_bilder, efter_bilder = _sidorna(fore), _sidorna(efter)
    rader = ["| Sida | Före (main) | Efter (PR) |", "|---|---|---|"]
    for r in andrade:
        fore_cell = _cell(fore_bilder, r.namn, "fore", publicering)
        efter_cell = _cell(efter_bilder, r.namn, "efter", publicering)
        rader.append(f"| {_etiketten(r)} | {fore_cell} | {efter_cell} |")
    return rader


def _raden_med_oforandrade(resultat: list[Jamforelse]) -> list[str]:
    oforandrade = [r.namn.removesuffix(".png") for r in resultat if r.status == "oförändrad"]
    if not oforandrade:
        return []
    return ["", "Oförändrade: " + ", ".join(f"`{n}`" for n in oforandrade)]


def _jamfor_sidorna(fore: Path, efter: Path) -> list[Jamforelse]:
    fore_bilder, efter_bilder = _sidorna(fore), _sidorna(efter)
    return [
        jamfor(fore_bilder.get(namn), efter_bilder.get(namn), namn)
        for namn in sorted(set(fore_bilder) | set(efter_bilder))
    ]


def _avsnitt_sidor(fore: Path, efter: Path, publicering: Publicering) -> list[str]:
    resultat = _jamfor_sidorna(fore, efter)
    andrade = [r for r in resultat if r.status != "oförändrad"]
    rader = ["### Sidor som skiljer sig från main", ""]
    if andrade:
        rader += _tabellen_med_andrade(andrade, fore, efter, publicering)
    else:
        rader.append("Inga sidor ser annorlunda ut än i main.")
    return [*rader, *_raden_med_oforandrade(resultat), ""]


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
    platsen = "artefakten `granskning-efter` i CI-körningen av samma commit"
    return [*rader, f"Originalvideorna finns i {platsen}."]


def _ar_kant_namn(namnet: str, filandelse: str) -> bool:
    utan_andelse = namnet.removesuffix(filandelse)
    return namnet.endswith(filandelse) and NAMNET.fullmatch(utan_andelse) is not None


def _filerna(katalog: Path) -> list[Path]:
    """Alla filer i katalogen, också i underkataloger, så att ett namn med `/` syns."""
    return sorted(fil for fil in katalog.rglob("*") if fil.is_file())


def _kontrollera_katalogen(katalog: Path, filandelse: str) -> None:
    for fil in _filerna(katalog):
        namnet = fil.relative_to(katalog).as_posix()
        if not _ar_kant_namn(namnet, filandelse):
            raise ValueError(f"namn i fel format i {katalog}: {namnet}")


def kontrollera_namnen(fore: Path, efter: Path) -> None:
    """Ett `ValueError` som namnger den första filen vars namn inte har känt format."""
    for bas in (fore, efter):
        for del_, filandelse in KATALOGERNA:
            _kontrollera_katalogen(bas / del_, filandelse)


def sammanstall(fore: Path, efter: Path, ut: Path, bas_url: str, kortsha: str) -> str:
    kontrollera_namnen(fore, efter)
    ut.mkdir(parents=True, exist_ok=True)
    rader = [MARKOR, "## Visuellt granskningsunderlag", "", f"Commit `{kortsha}`.", ""]
    rader += _avsnitt_bevis(efter, ut, bas_url)
    rader += _avsnitt_sidor(fore, efter, Publicering(ut, bas_url))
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
    try:
        text = sammanstall(
            argument.fore, argument.efter, argument.ut, argument.bas_url, argument.kortsha
        )
    except ValueError as fel:
        sys.exit(f"granskning.py: {fel}")
    (argument.ut / "kommentar.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
