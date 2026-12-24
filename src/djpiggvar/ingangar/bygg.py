"""Kommandot som bygger sajten: python -m djpiggvar.ingangar.bygg --innehall ogonblicksbild.

Kompositionsrot: väljer innehållskälla och företagsuppgifter, läser prisreglernas datum ur
gitloggen och IndexNow-nyckeln ur config/indexnow.toml, och kompilerar TypeScript.
Företagsuppgifterna kan pekas om med miljövariabeln DJPIGGVAR_FORETAG (används av CI med
testdata tills config/foretag.toml är ifylld).
"""

import argparse
import os
import re
import shutil
import subprocess
import tomllib
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from djpiggvar.foretaget import las_foretagsuppgifter
from djpiggvar.forfragningar import FALTREGLER
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.ingangar.sokvagar import BAS_URL, projektrot
from djpiggvar.innehall import las_ogonblicksbild
from djpiggvar.prissattning import las_prisregler
from djpiggvar.webbplats.tillampning.bygg import Kallor, bygg_sajt

PRISREGLERNA = Path("config") / "prisregler.toml"
INDEXNOW = Path("config") / "indexnow.toml"
GILTIG_INDEXNOW_NYCKEL = re.compile(r"[A-Za-z0-9-]{8,128}")
"""Nyckelns form enligt IndexNow. Nyckeln blir också ett filnamn i dist/."""


@dataclass(frozen=True)
class Skripten:
    """Valen för skripten: `kompilera_js` kompilerar TypeScript, och `source_maps` skriver
    source maps bredvid skripten. Source maps behövs bara när testerna räknar om
    TypeScript-täckningen till `frontend/src/` (research R43 punkt 3), så den driftsatta
    sajten byggs utan."""

    kompilera_js: bool = True
    source_maps: bool = False


def kor_bygget(
    *,
    utkatalog: Path,
    innehall_katalog: Path,
    foretag_fil: Path,
    skripten: Skripten = Skripten(),
) -> list[Path]:
    """Bygger sajten till utkatalogen. Förvalet för skripten kompilerar TypeScript utan
    source maps, som den driftsatta sajten byggs."""
    rot = projektrot()
    if utkatalog.exists():
        shutil.rmtree(utkatalog)
    kallor = Kallor(
        innehall=las_ogonblicksbild(innehall_katalog),
        foretag=las_foretagsuppgifter(foretag_fil),
        prisregler=las_prisregler(rot / PRISREGLERNA),
        prisreglernas_datum=prisreglernas_datum(rot),
        sprak=Sprakfil.las(rot / "content" / "sv" / "ui.toml"),
        mallar=rot / "templates",
        designsystem=rot / "design-system",
        statiskt=rot / "static",
        bas_url=BAS_URL,
        faltregler=FALTREGLER,
        indexnow_nyckel=las_indexnow_nyckel(rot),
    )
    sidor = bygg_sajt(kallor, utkatalog)
    if skripten.kompilera_js:
        _kompilera_typescript(rot, utkatalog, source_maps=skripten.source_maps)
    return sidor


def prisreglernas_datum(rot: Path) -> date:
    """Datumet för den senaste commiten som ändrade prisreglerna (research R54 punkt 5). Bygget
    läser det ur gitloggen, så att det inte går att glömma att uppdatera det."""
    git = shutil.which("git")
    if git is None:
        raise RuntimeError("git saknas: prisreglernas datum läses ur gitloggen.")
    kommando = [git, "log", "-1", "--format=%cs", "--", str(PRISREGLERNA)]
    utdata = subprocess.run(kommando, cwd=rot, capture_output=True, text=True, check=True)
    if not utdata.stdout.strip():
        raise RuntimeError(f"Gitloggen har ingen commit som ändrade {PRISREGLERNA}.")
    return date.fromisoformat(utdata.stdout.strip())


def las_indexnow_nyckel(rot: Path) -> str:
    """Den offentliga IndexNow-nyckeln (research R57 punkt 2), som bygget lägger i dist/."""
    with (rot / INDEXNOW).open("rb") as fil:
        nyckel = str(tomllib.load(fil)["nyckel"])
    if not GILTIG_INDEXNOW_NYCKEL.fullmatch(nyckel):
        raise RuntimeError(f"{INDEXNOW}: nyckeln ska vara 8–128 tecken a–z, A–Z, 0–9 och -.")
    return nyckel


def _kompilera_typescript(rot: Path, utkatalog: Path, *, source_maps: bool) -> None:
    npx = shutil.which("npx")
    if npx is None:
        raise RuntimeError("npx saknas: installera Node.js 22 för att bygga skripten.")
    kommando = [npx, "tsc", "-p", "frontend/tsconfig.json", "--outDir", str(utkatalog / "js")]
    if source_maps:
        kommando.append("--sourceMap")
    subprocess.run(kommando, cwd=rot, check=True)


def main() -> None:
    rot = projektrot()
    tolk = argparse.ArgumentParser(description="Bygg DJ Piggvars statiska sajt till dist/.")
    tolk.add_argument("--innehall", choices=["ogonblicksbild", "sanity"], default="ogonblicksbild")
    tolk.add_argument("--ut", type=Path, default=rot / "dist")
    argument = tolk.parse_args()
    if argument.innehall == "sanity":
        raise SystemExit("Sanity som innehållskälla kommer i US4 (T110).")
    foretag = Path(os.environ.get("DJPIGGVAR_FORETAG", rot / "config" / "foretag.toml"))
    sidor = kor_bygget(
        utkatalog=argument.ut,
        innehall_katalog=rot / "tests" / "data" / "innehall",
        foretag_fil=foretag,
    )
    print(f"Byggde {len(sidor)} sidor till {argument.ut}")


if __name__ == "__main__":
    main()
