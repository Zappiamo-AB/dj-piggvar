"""Gör om GeoNames postnummer för Sverige till data/postnummer.json (research R8).

Kommunkoden för varje postnummer bestäms i den här ordningen:

1. Ett manuellt tillägg i config/postnummer_tillagg.toml.
2. Kommunkoden i GeoNames, när den finns.
3. Ortnamnet: om alla postnummer med samma ort i samma län pekar på samma kommun.
4. Annars `okänd`. Postnumret är giltigt och hamnar i zonen Övriga Sverige.

Kommunernas namn (kolumn 6 i GeoNames) skrivs i `kommuner`, kommunkod → namn. Visas i mejlen.

Skriptet skriver ut en rapport över postnummer i Östergötlands och Västra Götalands län som
fortfarande saknar kommun, så att de kan läggas till i tilläggsfilen.

    curl -sSfLO https://download.geonames.org/export/zip/SE.zip
    uv run python scripts/bygg_postnummer.py SE.zip

Datan är licensierad under CC BY 4.0 (GeoNames), vilket anges i sidfoten.
"""

import argparse
import json
import re
import tomllib
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROT = Path(__file__).resolve().parents[1]
OKAND = "okänd"
KALLA = "GeoNames (CC BY 4.0), https://download.geonames.org/export/zip/SE.zip"
RAPPORTLAN = ("Östergötland", "Västra Götaland")
KOMMUNKOD = re.compile(r"[0-9]{4}")


@dataclass(frozen=True)
class Post:
    """En rad i GeoNames. Länet anges med namn, eftersom koderna i filen inte är enhetliga."""

    postnummer: str
    ort: str
    lan: str
    kommunkod: str | None
    kommun: str | None = None


def las_geonames(text: str) -> list[Post]:
    poster = []
    for rad in text.splitlines():
        falt = rad.split("\t")
        if len(falt) < 7:
            continue
        poster.append(
            Post(
                postnummer=falt[1].replace(" ", ""),
                ort=falt[2],
                lan=falt[3],
                kommunkod=falt[6] or None,
                kommun=falt[5] or None,
            )
        )
    return poster


def las_tillagg(fil: Path) -> dict[str, str]:
    """De manuella kopplingarna: `[postnummer]` med `"590 10" = "0560"`."""
    data = tomllib.loads(fil.read_text(encoding="utf-8"))
    tillagg = {}
    for postnummer, kommunkod in data.get("postnummer", {}).items():
        nyckel = postnummer.replace(" ", "")
        if not KOMMUNKOD.fullmatch(str(kommunkod)):
            raise ValueError(f"Tillägget för {nyckel} har en felaktig kommunkod: {kommunkod!r}")
        tillagg[nyckel] = kommunkod
    return tillagg


def kommuner_per_ort(poster: list[Post]) -> dict[tuple[str, str], str]:
    """Ort och län som bara har en känd kommun."""
    kommuner: dict[tuple[str, str], set[str]] = defaultdict(set)
    for post in poster:
        if post.kommunkod:
            kommuner[(post.ort, post.lan)].add(post.kommunkod)
    return {nyckel: koder.pop() for nyckel, koder in kommuner.items() if len(koder) == 1}


def koppla(poster: list[Post], tillagg: dict[str, str]) -> dict[str, str]:
    """Postnummer → kommunkod eller `okänd`, sorterat på postnummer."""
    per_ort = kommuner_per_ort(poster)
    koppling = {}
    for post in poster:
        koppling[post.postnummer] = (
            tillagg.get(post.postnummer)
            or post.kommunkod
            or per_ort.get((post.ort, post.lan))
            or OKAND
        )
    return dict(sorted(koppling.items()))


def kommunnamn(poster: list[Post]) -> dict[str, str]:
    """Kommunkod → namn, för de koder som GeoNames anger tillsammans med ett namn."""
    namn = {p.kommunkod: p.kommun for p in poster if p.kommunkod and p.kommun}
    return dict(sorted(namn.items()))


def kommunkoder_utan_namn(koppling: dict[str, str], namn: dict[str, str]) -> list[str]:
    """Kommunkoderna i kopplingen som saknar namn, så att de kan läggas till för hand."""
    return sorted({kod for kod in koppling.values() if kod != OKAND and kod not in namn})


def rapport(poster: list[Post], koppling: dict[str, str]) -> list[str]:
    """En rad per olöst postnummer i rapportlänen, sorterat på län, ort och postnummer."""
    olosta = [p for p in poster if p.lan in RAPPORTLAN and koppling[p.postnummer] == OKAND]
    olosta.sort(key=lambda p: (p.lan, p.ort, p.postnummer))
    return [f"{p.lan}\t{p.ort}\t{p.postnummer[:3]} {p.postnummer[3:]}" for p in olosta]


def _las_kalla(fil: Path) -> str:
    if fil.suffix == ".zip":
        with zipfile.ZipFile(fil) as arkiv:
            return arkiv.read("SE.txt").decode("utf-8")
    return fil.read_text(encoding="utf-8")


def _argument(argv: list[str] | None) -> argparse.Namespace:
    tolk = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    tolk.add_argument("kalla", type=Path, help="SE.zip eller SE.txt från GeoNames")
    tolk.add_argument("--tillagg", type=Path, default=ROT / "config" / "postnummer_tillagg.toml")
    tolk.add_argument("--ut", type=Path, default=ROT / "data" / "postnummer.json")
    tolk.add_argument("--hamtad", default=date.today().isoformat(), help="ÅÅÅÅ-MM-DD")
    return tolk.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    argument = _argument(argv)
    poster = las_geonames(_las_kalla(argument.kalla))
    koppling = koppla(poster, las_tillagg(argument.tillagg))
    namn = kommunnamn(poster)
    data = {
        "kalla": KALLA,
        "hamtad": argument.hamtad,
        "antal": len(koppling),
        "postnummer": koppling,
        "kommuner": namn,
    }
    argument.ut.write_text(json.dumps(data, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    olosta = rapport(poster, koppling)
    okanda = sum(1 for kod in koppling.values() if kod == OKAND)
    print(f"Skrev {argument.ut} med {len(koppling)} postnummer, varav {okanda} med okänd kommun.")
    print(f"Olösta i {' och '.join(RAPPORTLAN)}: {len(olosta)}")
    print("\n".join(olosta))
    print(f"Kommunkoder utan namn: {', '.join(kommunkoder_utan_namn(koppling, namn)) or 'inga'}")


if __name__ == "__main__":
    main()
