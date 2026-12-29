"""Kommandot som bygger sajten: python -m djpiggvar.ingangar.bygg --innehall ogonblicksbild.

Kompositionsrot: väljer innehållskälla (ögonblicksbilden, eller Sanity-projektet i miljövariabeln
SANITY_PROJEKT_ID med `--innehall sanity`) och företagsuppgifter, läser prisreglernas datum ur
gitloggen och IndexNow-nyckeln ur config/indexnow.toml, och kompilerar TypeScript.
Företagsuppgifterna kan pekas om med miljövariabeln DJPIGGVAR_FORETAG (används av CI med
testdata tills config/foretag.toml är ifylld).

Med `--innehall sanity` sparas innehållet som bygget hämtade i ögonblicksbildens format i
build/innehall/, och sajten byggs från det, så att sajttesterna i publicera.yml jämför med samma
innehåll (T383 (a)). Bilderna hämtas från Sanitys bild-API till dist/bilder/, med bildcachen
build/bildcachen/ som actions/cache sparar mellan körningarna (T111, research R20).

Vid ett fel i innehållet skrivs meddelandet, med dokumentets namn och fältets etikett, till
build/innehallsfel.txt i arbetskatalogen, och kommandot avslutas med felkod. Publiceringen
skickar meddelandet i felmejlet med scripts/publiceringsfel.py (T115, US4-5, FR-029).

När bygget har lyckats säger kommandot vilken innehållskälla det använde, och skriver källan till
build/innehallskalla.txt, som den lokala servern läser när den startar (T380).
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
from djpiggvar.ingangar.sokvagar import BAS_URL, INNEHALLSKALLAN, projektrot
from djpiggvar.innehall import (
    FelIInnehall,
    InnehallsKalla,
    SanityKalla,
    hamta_bilder,
    las_ogonblicksbild,
    spara_ogonblicksbild,
)
from djpiggvar.prissattning import las_prisregler
from djpiggvar.webbplats.tillampning.bygg import Kallor, bygg_sajt

PRISREGLERNA = Path("config") / "prisregler.toml"
INDEXNOW = Path("config") / "indexnow.toml"
INNEHALLSFELET = Path("build") / "innehallsfel.txt"
"""Relativt arbetskatalogen, som i publicera.yml är repots rot."""
BYGGETS_INNEHALL = Path("build") / "innehall"
"""Innehållet som bygget från Sanity hämtade, i ögonblicksbildens format (T383 (a))."""
BILDCACHEN = Path("build") / "bildcachen"
"""Bilderna från Sanity, relativt arbetskatalogen. actions/cache i publicera.yml sparar
katalogen mellan körningarna (research R20 *Ändring 2026-12-28*)."""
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
    """Bygger sajten från ögonblicksbilden i `innehall_katalog` till utkatalogen. Förvalet för
    skripten kompilerar TypeScript utan source maps, som den driftsatta sajten byggs."""
    return bygg_fran_kallan(
        utkatalog=utkatalog,
        innehall=las_ogonblicksbild(innehall_katalog),
        foretag_fil=foretag_fil,
        skripten=skripten,
    )


def bygg_fran_kallan(
    *,
    utkatalog: Path,
    innehall: InnehallsKalla,
    foretag_fil: Path,
    skripten: Skripten = Skripten(),
) -> list[Path]:
    """Bygger sajten från innehållskällan till utkatalogen."""
    _tom_utkatalog(utkatalog)
    return _bygg_sajten(utkatalog, innehall, foretag_fil, skripten)


def bygg_fran_sanity(*, utkatalog: Path, projekt_id: str, foretag_fil: Path) -> list[Path]:
    """Bygger sajten från Sanity-projektet: sparar innehållet i build/innehall/, hämtar
    bilderna till utkatalogens bilder/ och bygger sajten från det sparade innehållet."""
    hamtat = SanityKalla(projekt_id=projekt_id).hamta_innehallet()
    spara_ogonblicksbild(BYGGETS_INNEHALL, hamtat.dokument)
    _tom_utkatalog(utkatalog)
    bilder = utkatalog / "bilder"
    hamta_bilder(hamtat.bilder, projekt_id=projekt_id, katalog=bilder, cache=BILDCACHEN)
    return _bygg_sajten(utkatalog, las_ogonblicksbild(BYGGETS_INNEHALL), foretag_fil, Skripten())


def _tom_utkatalog(utkatalog: Path) -> None:
    if utkatalog.exists():
        shutil.rmtree(utkatalog)


def _bygg_sajten(
    utkatalog: Path, innehall: InnehallsKalla, foretag_fil: Path, skripten: Skripten
) -> list[Path]:
    rot = projektrot()
    kallor = Kallor(
        innehall=innehall,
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
    # Med --no-install hämtas tsc aldrig från registret om node_modules saknas (T377).
    tsc = [npx, "--no-install", "tsc"]
    kommando = [*tsc, "-p", "frontend/tsconfig.json", "--outDir", str(utkatalog / "js")]
    if source_maps:
        kommando.append("--sourceMap")
    subprocess.run(kommando, cwd=rot, check=True)


@dataclass(frozen=True)
class Byggd:
    """Sidorna som bygget skrev, och innehållskällan med namnet som visas för den som bygger."""

    sidor: list[Path]
    kallan: str


def _bygg(val: str, utkatalog: Path, foretag_fil: Path, rot: Path) -> Byggd:
    """Bygger från ögonblicksbilden i tests/data/innehall, eller från Sanity-projektet i
    SANITY_PROJEKT_ID."""
    if val != "sanity":
        ogonblicksbilden = las_ogonblicksbild(rot / "tests" / "data" / "innehall")
        sidor = bygg_fran_kallan(
            utkatalog=utkatalog, innehall=ogonblicksbilden, foretag_fil=foretag_fil
        )
        return Byggd(sidor, "ögonblicksbilden")
    projekt_id = os.environ.get("SANITY_PROJEKT_ID")
    if not projekt_id:
        raise SystemExit("--innehall sanity kräver miljövariabeln SANITY_PROJEKT_ID.")
    sidor = bygg_fran_sanity(utkatalog=utkatalog, projekt_id=projekt_id, foretag_fil=foretag_fil)
    return Byggd(sidor, f"Sanity-projektet {projekt_id}")


def main() -> None:
    rot = projektrot()
    tolk = argparse.ArgumentParser(description="Bygg DJ Piggvars statiska sajt till dist/.")
    tolk.add_argument("--innehall", choices=["ogonblicksbild", "sanity"], default="ogonblicksbild")
    tolk.add_argument("--ut", type=Path, default=rot / "dist")
    argument = tolk.parse_args()
    foretag = Path(os.environ.get("DJPIGGVAR_FORETAG", rot / "config" / "foretag.toml"))
    try:
        byggd = _bygg(argument.innehall, argument.ut, foretag, rot)
    except FelIInnehall as fel:
        _spara_innehallsfelet(fel)
        raise SystemExit(f"Fel i innehållet: {fel}") from fel
    _spara_kallan(byggd.kallan)
    print(f"Byggde {len(byggd.sidor)} sidor till {argument.ut} från {byggd.kallan}")


def _spara_kallan(kallan: str) -> None:
    """Uppgiften till den lokala servern, som är en egen process (T380)."""
    INNEHALLSKALLAN.parent.mkdir(parents=True, exist_ok=True)
    INNEHALLSKALLAN.write_text(f"{kallan}\n", encoding="utf-8")


def _spara_innehallsfelet(fel: FelIInnehall) -> None:
    """Meddelandet till felmejlet i publiceringen (T115)."""
    INNEHALLSFELET.parent.mkdir(parents=True, exist_ok=True)
    INNEHALLSFELET.write_text(f"{fel}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
