"""Kommandot som bygger sajten: python -m djpiggvar.ingangar.bygg --innehall ogonblicksbild.

Kompositionsrot: väljer innehållskälla och företagsuppgifter och kompilerar TypeScript.
Företagsuppgifterna kan pekas om med miljövariabeln DJPIGGVAR_FORETAG (används av CI med
testdata tills config/foretag.toml är ifylld).
"""

import argparse
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from djpiggvar.foretaget import las_foretagsuppgifter
from djpiggvar.forfragningar import FALTREGLER
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.ingangar.sokvagar import BAS_URL, projektrot
from djpiggvar.innehall import las_ogonblicksbild
from djpiggvar.prissattning import las_prisregler
from djpiggvar.webbplats.tillampning.bygg import Kallor, bygg_sajt


@dataclass(frozen=True)
class Skripten:
    """Valen för skripten: `kompilera_js` kompilerar TypeScript, och `source_maps` skriver
    source maps bredvid skripten. Source maps behövs bara när testerna räknar om
    TypeScript-täckningen till `frontend/src/` (research R43 punkt 3), så den driftsatta
    sajten byggs utan."""

    kompilera_js: bool = True
    source_maps: bool = False


def kor_bygget(
    *, utkatalog: Path, innehall_katalog: Path, foretag_fil: Path, **skripten: bool
) -> list[Path]:
    """Bygger sajten till utkatalogen. Nyckelorden för skripten är fälten i `Skripten`. Ett
    okänt nyckelord, till exempel ett stavfel, ger TypeError innan bygget läser något."""
    valen = Skripten(**skripten)
    rot = projektrot()
    if utkatalog.exists():
        shutil.rmtree(utkatalog)
    kallor = Kallor(
        innehall=las_ogonblicksbild(innehall_katalog),
        foretag=las_foretagsuppgifter(foretag_fil),
        prisregler=las_prisregler(rot / "config" / "prisregler.toml"),
        sprak=Sprakfil.las(rot / "content" / "sv" / "ui.toml"),
        mallar=rot / "templates",
        designsystem=rot / "design-system",
        statiskt=rot / "static",
        bas_url=BAS_URL,
        faltregler=FALTREGLER,
    )
    sidor = bygg_sajt(kallor, utkatalog)
    if valen.kompilera_js:
        _kompilera_typescript(rot, utkatalog, source_maps=valen.source_maps)
    return sidor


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
