"""Kommandot som bygger sajten: python -m djpiggvar.ingangar.bygg --innehall ogonblicksbild.

Kompositionsrot: väljer innehållskälla (ögonblicksbilden, eller Sanity-projektet i miljövariabeln
SANITY_PROJEKT_ID med `--innehall sanity`) och företagsuppgifter, läser prisreglernas datum ur
gitloggen och IndexNow-nyckeln ur config/indexnow.toml, och kompilerar TypeScript.
Företagsuppgifterna kan pekas om med miljövariabeln DJPIGGVAR_FORETAG (används av CI med
testdata tills config/foretag.toml är ifylld).

Med `--innehall sanity` sparas innehållet som bygget hämtade i ögonblicksbildens format i
build/innehall/, och sajten byggs från det, så att sajttesterna i publicera.yml och deploy.yml
jämför med samma innehåll (T383 (a)). Bilderna hämtas från Sanitys bild-API till
dist/bilder/, med bildcachen build/bildcachen/ som actions/cache sparar mellan körningarna (T111,
research R20).

Svaren från Sanity sparas som de kom i build/sanity-svaret.json. Driftsättningen lägger filen i
innehållsreserven när sajten är synkad, och `--innehall reserv --reserv <fil>` bygger från en
sådan fil utan att fråga Sanity om dokumenten (T409, research R61 punkt 4).

Vid ett fel i innehållet skrivs meddelandet, med dokumentets namn och fältets etikett, till
build/innehallsfel.txt i arbetskatalogen, och kommandot avslutas med felkod. Publiceringen och
driftsättningen skickar meddelandet i felmejlet med scripts/publiceringsfel.py (T115, T409, US4-5,
FR-029).

När bygget har lyckats säger kommandot vilken innehållskälla det använde, och skriver källan till
build/innehallskalla.txt, som den lokala servern läser när den startar (T380).
"""

import argparse
import os
import re
import shutil
import subprocess
import tomllib
from collections.abc import Callable, Mapping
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
    Svaren,
    hamta_bilder,
    las_ogonblicksbild,
    las_svaren,
    spara_ogonblicksbild,
    spara_svaren,
    tolka_svaren,
)
from djpiggvar.prissattning import las_prisregler
from djpiggvar.webbplats.tillampning.bygg import Kallor, bygg_sajt

PRISREGLERNA = Path("config") / "prisregler.toml"
INDEXNOW = Path("config") / "indexnow.toml"
INNEHALLSFELET = Path("build") / "innehallsfel.txt"
"""Relativt arbetskatalogen, som i publicera.yml och deploy.yml är repots rot."""
BYGGETS_INNEHALL = Path("build") / "innehall"
"""Innehållet som bygget från Sanity hämtade, i ögonblicksbildens format (T383 (a))."""
SANITYS_SVAR = Path("build") / "sanity-svaret.json"
"""Svaren från Sanity som de kom, som blir innehållsreserven (T409)."""
BILDCACHEN = Path("build") / "bildcachen"
"""Bilderna från Sanity, relativt arbetskatalogen. actions/cache i publicera.yml och
deploy.yml sparar katalogen mellan körningarna (research R20 *Ändring 2026-12-28*)."""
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
    """Bygger sajten från Sanity-projektet och sparar svaren i build/sanity-svaret.json."""
    svaren = SanityKalla(projekt_id=projekt_id).hamta_svaren()
    spara_svaren(SANITYS_SVAR, svaren)
    return bygg_fran_svaren(
        utkatalog=utkatalog, svaren=svaren, projekt_id=projekt_id, foretag_fil=foretag_fil
    )


def bygg_fran_svaren(
    *, utkatalog: Path, svaren: Svaren, projekt_id: str, foretag_fil: Path
) -> list[Path]:
    """Bygger sajten från svaren från Sanity, nya eller sparade: sparar innehållet i
    build/innehall/, hämtar bilderna till utkatalogens bilder/ och bygger sajten från det
    sparade innehållet."""
    hamtat = tolka_svaren(svaren)
    spara_ogonblicksbild(BYGGETS_INNEHALL, hamtat.dokument)
    innehall = las_ogonblicksbild(BYGGETS_INNEHALL)
    _prova_innehallet(innehall)
    _tom_utkatalog(utkatalog)
    bilder = utkatalog / "bilder"
    hamta_bilder(hamtat.bilder, projekt_id=projekt_id, katalog=bilder, cache=BILDCACHEN)
    return _bygg_sajten(utkatalog, innehall, foretag_fil, Skripten())


def _prova_innehallet(innehall: InnehallsKalla) -> None:
    """Läser det innehåll som sajten byggs från, så att ett innehållsfel når felmejlet också när
    en bild inte går att hämta. Sajten byggs först när bilderna finns (T409)."""
    innehall.bokningsvillkor()
    innehall.eventtyper()
    innehall.omraden()
    innehall.tillvalstexter()
    innehall.sidor()
    innehall.fragor()
    innehall.fakta()
    innehall.djar()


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


@dataclass(frozen=True)
class Bestallning:
    """Det som kommandoraden och miljön säger om bygget. `reserven` är filen med sparade svar
    från Sanity, som bara används med `--innehall reserv`."""

    utkatalog: Path
    foretag_fil: Path
    reserven: Path | None = None


def _bygg_ogonblicksbilden(bestallning: Bestallning) -> Byggd:
    """Bygger från ögonblicksbilden i tests/data/innehall."""
    sidor = kor_bygget(
        utkatalog=bestallning.utkatalog,
        innehall_katalog=projektrot() / "tests" / "data" / "innehall",
        foretag_fil=bestallning.foretag_fil,
    )
    return Byggd(sidor, "ögonblicksbilden")


def _bygg_sanity(bestallning: Bestallning) -> Byggd:
    """Bygger från Sanity-projektet i SANITY_PROJEKT_ID."""
    projekt_id = _projekt_id("sanity")
    sidor = bygg_fran_sanity(
        utkatalog=bestallning.utkatalog,
        projekt_id=projekt_id,
        foretag_fil=bestallning.foretag_fil,
    )
    return Byggd(sidor, f"Sanity-projektet {projekt_id}")


def _bygg_reserven(bestallning: Bestallning) -> Byggd:
    """Bygger från sparade svar. Bilder som saknas i bildcachen hämtas från Sanity-projektet i
    SANITY_PROJEKT_ID."""
    if bestallning.reserven is None:
        raise SystemExit("--innehall reserv kräver filen med svaren från Sanity i --reserv.")
    projekt_id = _projekt_id("reserv")
    sidor = bygg_fran_svaren(
        utkatalog=bestallning.utkatalog,
        svaren=las_svaren(bestallning.reserven),
        projekt_id=projekt_id,
        foretag_fil=bestallning.foretag_fil,
    )
    return Byggd(sidor, f"innehållsreserven för Sanity-projektet {projekt_id}")


def _projekt_id(val: str) -> str:
    projekt_id = os.environ.get("SANITY_PROJEKT_ID")
    if not projekt_id:
        raise SystemExit(f"--innehall {val} kräver miljövariabeln SANITY_PROJEKT_ID.")
    return projekt_id


KALLORNA: Mapping[str, Callable[[Bestallning], Byggd]] = {
    "ogonblicksbild": _bygg_ogonblicksbilden,
    "sanity": _bygg_sanity,
    "reserv": _bygg_reserven,
}
"""Valen för `--innehall` och funktionen som bygger från källan."""


def main() -> None:
    rot = projektrot()
    tolk = argparse.ArgumentParser(description="Bygg DJ Piggvars statiska sajt till dist/.")
    tolk.add_argument("--innehall", choices=list(KALLORNA), default="ogonblicksbild")
    tolk.add_argument("--reserv", type=Path, help="Filen med sparade svar från Sanity")
    tolk.add_argument("--ut", type=Path, default=rot / "dist")
    argument = tolk.parse_args()
    foretag = Path(os.environ.get("DJPIGGVAR_FORETAG", rot / "config" / "foretag.toml"))
    bestallning = Bestallning(argument.ut, foretag, argument.reserv)
    try:
        byggd = KALLORNA[argument.innehall](bestallning)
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
