"""Kommandot som räknar ut ändringen av omdirigeringarna i KeyValueStore (US4-7, research R21).

    python -m djpiggvar.ingangar.omdirigeringar foregaende.xml ny.xml nycklar.json andring.json

`deploy.yml` kör det efter synken. Argumenten är den föregående sitemapen (som
`scripts/indexnow.py hamta` har sparat), den nya sitemapen i `dist/`, de befintliga nycklarna
som utdata från `aws cloudfront-keyvaluestore list-keys` och filen som kommandot skriver:
JSON för `aws cloudfront-keyvaluestore update-keys` med `Puts` och `Deletes`. Logiken finns i
`djpiggvar.webbplats.tillampning.omdirigeringar`.

Saknas den föregående sitemapen, eller går den inte att tolka, läggs ingen omdirigering till,
som i `scripts/indexnow.py`. En ny sitemap eller nycklar som inte går att läsa ger kod 1, ett
besked som nämner filen och ingen utdatafil, så att ingenting skrivs i KeyValueStore.
"""

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from djpiggvar.webbplats.tillampning.omdirigeringar import Andring, omdirigeringar

OM_OSS = "/om-oss/"
"""Adressen som en försvunnen DJ-sida leds till med 301 (contracts/sajt.md)."""


class FelIIndata(Exception):
    """En indatafil går inte att läsa eller tolka. Meddelandet nämner filen."""


def main(argument: list[str] | None = None) -> int:
    tolkat = _tolk().parse_args(argument)
    try:
        andring = omdirigeringar(
            befintliga=_las_nycklar(tolkat.befintliga),
            foregaende=_las_foregaende(tolkat.foregaende),
            ny=_las_sitemap(tolkat.ny),
        )
    except FelIIndata as fel:
        print(f"Omdirigeringarna uppdateras inte: {fel}", file=sys.stderr)
        return 1
    _skriv(tolkat.ut, andring)
    print(f"Omdirigeringar: {len(andring.lagg_till)} nya, {len(andring.ta_bort)} tas bort.")
    return 0


def _las_text(fil: Path) -> str:
    try:
        return fil.read_text(encoding="utf-8")
    except OSError as fel:
        raise FelIIndata(f"{fil} går inte att läsa ({fel.strerror}).") from fel


def _gar_att_tolka(sitemap: str) -> bool:
    try:
        ET.fromstring(sitemap)
    except ET.ParseError:
        return False
    return True


def _las_sitemap(fil: Path) -> str:
    sitemap = _las_text(fil)
    if not _gar_att_tolka(sitemap):
        raise FelIIndata(f"{fil} är ingen sitemap som går att tolka.")
    return sitemap


def _las_foregaende(fil: Path) -> str | None:
    """Den föregående sitemapen, eller `None` när den saknas eller inte går att tolka."""
    if not fil.is_file():
        print(f"::warning::{fil} saknas: ingen omdirigering läggs till.")
        return None
    sitemap = _las_text(fil)
    if _gar_att_tolka(sitemap):
        return sitemap
    print(f"::warning::{fil} gick inte att tolka och räknas som saknad.")
    return None


def _las_nycklar(fil: Path) -> frozenset[str]:
    """Nycklarna i utdata från `list-keys`: `{"Items": [{"Key": …, "Value": …}]}`."""
    try:
        poster = json.loads(_las_text(fil))["Items"]
        return frozenset(post["Key"] for post in poster)
    except (json.JSONDecodeError, KeyError, TypeError) as fel:
        raise FelIIndata(
            f"{fil} är inte utdata från list-keys med Items och Key ({fel!r})."
        ) from fel


def _skriv(fil: Path, andring: Andring) -> None:
    """Indata till `update-keys`, sorterad så att samma ändring alltid ger samma fil."""
    innehall = {
        "Puts": [{"Key": nyckel, "Value": OM_OSS} for nyckel in sorted(andring.lagg_till)],
        "Deletes": [{"Key": nyckel} for nyckel in sorted(andring.ta_bort)],
    }
    fil.parent.mkdir(parents=True, exist_ok=True)
    fil.write_text(json.dumps(innehall, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _tolk() -> argparse.ArgumentParser:
    tolk = argparse.ArgumentParser(description="Räkna ut ändringen av omdirigeringarna.")
    tolk.add_argument("foregaende", type=Path, help="den föregående sitemapen")
    tolk.add_argument("ny", type=Path, help="den nya sitemapen")
    tolk.add_argument("befintliga", type=Path, help="nycklarna från list-keys")
    tolk.add_argument("ut", type=Path, help="filen med indata till update-keys")
    return tolk


if __name__ == "__main__":
    raise SystemExit(main())
