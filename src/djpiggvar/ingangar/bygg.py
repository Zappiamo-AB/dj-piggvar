"""Kommandot som bygger sajten: python -m djpiggvar.ingangar.bygg --innehall ogonblicksbild.

Kompositionsrot: väljer innehållskälla och företagsuppgifter och kompilerar TypeScript.
Företagsuppgifterna kan pekas om med miljövariabeln DJPIGGVAR_FORETAG (används av CI med
testdata tills config/foretag.toml är ifylld).
"""

import argparse
import os
import shutil
import subprocess
from pathlib import Path

from djpiggvar.foretaget import las_foretagsuppgifter
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.ingangar.sokvagar import projektrot
from djpiggvar.innehall import las_ogonblicksbild
from djpiggvar.webbplats.tillampning.bygg import Kallor, bygg_sajt

BAS_URL = "https://djpiggvar.zappiamo.se"


def kor_bygget(
    *, utkatalog: Path, innehall_katalog: Path, foretag_fil: Path, kompilera_js: bool = True
) -> list[Path]:
    rot = projektrot()
    if utkatalog.exists():
        shutil.rmtree(utkatalog)
    kallor = Kallor(
        innehall=las_ogonblicksbild(innehall_katalog),
        foretag=las_foretagsuppgifter(foretag_fil),
        sprak=Sprakfil.las(rot / "content" / "sv" / "ui.toml"),
        mallar=rot / "templates",
        designsystem=rot / "design-system",
        statiskt=rot / "static",
        bas_url=BAS_URL,
    )
    sidor = bygg_sajt(kallor, utkatalog)
    if kompilera_js:
        _kompilera_typescript(rot, utkatalog)
    return sidor


def _kompilera_typescript(rot: Path, utkatalog: Path) -> None:
    npx = shutil.which("npx")
    if npx is None:
        raise RuntimeError("npx saknas: installera Node.js 22 för att bygga skripten.")
    subprocess.run(
        [npx, "tsc", "-p", "frontend/tsconfig.json", "--outDir", str(utkatalog / "js")],
        cwd=rot,
        check=True,
    )


def main() -> None:
    rot = projektrot()
    tolk = argparse.ArgumentParser(description="Bygg DJ Piggvars statiska sajt till dist/.")
    tolk.add_argument("--innehall", choices=["ogonblicksbild", "sanity"], default="ogonblicksbild")
    tolk.add_argument("--ut", type=Path, default=rot / "dist")
    argument = tolk.parse_args()
    if argument.innehall == "sanity":
        raise SystemExit("Sanity som innehållskälla kommer i US4 (T110).")
    foretag = Path(os.environ.get("DJPIGGVAR_FORETAG", rot / "config" / "foretag.toml"))
    saknas = las_foretagsuppgifter(foretag).saknas_infor_lansering()
    if saknas:
        print(f"VARNING: {foretag} saknar {', '.join(saknas)}. Krävs före lansering (T098).")
    sidor = kor_bygget(
        utkatalog=argument.ut,
        innehall_katalog=rot / "tests" / "data" / "innehall",
        foretag_fil=foretag,
    )
    print(f"Byggde {len(sidor)} sidor till {argument.ut}")


if __name__ == "__main__":
    main()
