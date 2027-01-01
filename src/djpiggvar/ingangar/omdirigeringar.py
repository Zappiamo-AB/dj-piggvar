"""Kommandot som räknar ut sajtens omdirigeringar (US4-7, research R21 och R63).

    python -m djpiggvar.ingangar.omdirigeringar foregaende.xml ny.xml befintliga.json ny-lista.json

Actionen `driftsatt-sajt` kör det före synken. Argumenten är den föregående sitemapen (som
`scripts/indexnow.py hamta` har sparat), den nya sitemapen i `dist/`, den befintliga listan ur
sajtens bucket och filen som kommandot skriver: den nya listan över alla omdirigeringar. Båda
listorna är JSON-objekt från sökväg till mål, som `{"/dj/stig/": "/om-oss/"}`. Logiken finns i
`djpiggvar.webbplats.tillampning.omdirigeringar`.

Saknas den föregående sitemapen, eller går den inte att tolka, läggs ingen omdirigering till,
som i `scripts/indexnow.py`. En ny sitemap eller en befintlig lista som inte går att läsa ger
kod 1, ett besked som nämner filen och ingen utdatafil, så att driftsättningen avbryts.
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
        befintliga = _las_listan(tolkat.befintliga)
        andring = omdirigeringar(
            befintliga=frozenset(befintliga),
            foregaende=_las_foregaende(tolkat.foregaende),
            ny=_las_sitemap(tolkat.ny),
        )
    except FelIIndata as fel:
        print(f"Omdirigeringarna uppdateras inte: {fel}", file=sys.stderr)
        return 1
    _skriv(tolkat.ut, _ny_lista(befintliga, andring))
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


def _las_listan(fil: Path) -> dict[str, str]:
    """Omdirigeringarna i listan: den försvunna sidans sökväg och målet."""
    try:
        listan = json.loads(_las_text(fil))
    except json.JSONDecodeError as fel:
        raise FelIIndata(f"{fil} är inte JSON ({fel}).") from fel
    if not isinstance(listan, dict):
        raise FelIIndata(f"{fil} är inte ett JSON-objekt från sökväg till mål.")
    return listan


def _ny_lista(befintliga: dict[str, str], andring: Andring) -> dict[str, str]:
    kvar = {sokvag: mal for sokvag, mal in befintliga.items() if sokvag not in andring.ta_bort}
    return kvar | dict.fromkeys(andring.lagg_till, OM_OSS)


def _skriv(fil: Path, listan: dict[str, str]) -> None:
    """Listan, sorterad så att samma omdirigeringar alltid ger samma fil."""
    text = json.dumps(listan, ensure_ascii=False, indent=2, sort_keys=True)
    fil.parent.mkdir(parents=True, exist_ok=True)
    fil.write_text(text + "\n", encoding="utf-8")


def _tolk() -> argparse.ArgumentParser:
    tolk = argparse.ArgumentParser(description="Räkna ut sajtens omdirigeringar.")
    tolk.add_argument("foregaende", type=Path, help="den föregående sitemapen")
    tolk.add_argument("ny", type=Path, help="den nya sitemapen")
    tolk.add_argument("befintliga", type=Path, help="listan ur sajtens bucket")
    tolk.add_argument("ut", type=Path, help="filen med den nya listan")
    return tolk


if __name__ == "__main__":
    raise SystemExit(main())
