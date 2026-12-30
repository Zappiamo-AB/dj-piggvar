"""Ger sökmotorerna besked om ändrade sidor med IndexNow (US3-8, FR-053, research R26 och R57).

Körs av `.github/workflows/deploy.yml` i två steg:

    uv run python scripts/indexnow.py hamta build/driftsatt-sitemap.xml   # före synken
    uv run python scripts/indexnow.py skicka dist/sitemap.xml build/driftsatt-sitemap.xml

`hamta` sparar den driftsatta `/sitemap.xml`. Finns den inte skrivs ingen fil. Med `--bas`
hämtas sitemapen från en annan adress, som teststeget använder för testmiljön (research R21,
ändringen 2026-12-26 punkt 1). `skicka`
jämför den nya sitemapen med den driftsatta och skickar adresserna som är nya eller har ett
annat `<lastmod>` (research R57 punkt 1). Saknas den driftsatta filen räknas alla adresser som
nya. Nyckeln står i `config/indexnow.toml` (research R57 punkt 2).
Skriptet kontrollerar inte nyckeln, eftersom bygget, som körs före skriptet i `deploy.yml`,
redan har kontrollerat den (`las_indexnow_nyckel` i `src/djpiggvar/ingangar/bygg.py`).

Ett fel från IndexNow eller sajten, eller en sitemap som inte går att tolka, skrivs som en
varning i loggen (`::warning::`) men stoppar inte driftsättningen: skriptet avslutar alltid
med 0. En driftsatt sitemap som inte går att tolka räknas som saknad. Sajtens adress är
`BAS_URL` i `src/djpiggvar/ingangar/sokvagar.py`. I övrigt använder skriptet bara
standardbiblioteket.
"""

import argparse
import http.client
import json
import tomllib
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit

from djpiggvar.ingangar.sokvagar import BAS_URL

ROT = Path(__file__).resolve().parents[1]
NYCKELFILEN = ROT / "config" / "indexnow.toml"
INDEXNOW = "https://api.indexnow.org/indexnow"
SITEMAP_NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
TIDSGRANS_SEKUNDER = 30
NATFEL = (OSError, http.client.HTTPException)
"""Fel i anslutningen: `OSError` (bland annat `URLError`) och fel från `http.client` som
`BadStatusLine` och `IncompleteRead`, som inte är `OSError`."""


def las_nyckel() -> str:
    with NYCKELFILEN.open("rb") as fil:
        return str(tomllib.load(fil)["nyckel"])


def _sidor(sitemap: str) -> dict[str, str]:
    """Varje adress i sitemapen med sitt `<lastmod>`."""
    urlset = ET.fromstring(sitemap)
    return {
        url.findtext("s:loc", "", SITEMAP_NS): url.findtext("s:lastmod", "", SITEMAP_NS)
        for url in urlset.findall("s:url", SITEMAP_NS)
    }


def andrade_adresser(ny: str, driftsatt: str | None) -> list[str]:
    """Adresserna i den nya sitemapen som är nya eller har ett annat `<lastmod>` än i den
    driftsatta. Utan driftsatt sitemap räknas alla adresser."""
    gamla = _sidor(driftsatt) if driftsatt is not None else {}
    return [adress for adress, datum in _sidor(ny).items() if gamla.get(adress) != datum]


def anmalan(adresser: list[str], nyckel: str) -> urllib.request.Request:
    """Anropet till IndexNow med adresserna, nyckeln och nyckelfilens adress."""
    kropp = {
        "host": urlsplit(BAS_URL).netloc,
        "key": nyckel,
        "keyLocation": f"{BAS_URL}/{nyckel}.txt",
        "urlList": adresser,
    }
    return urllib.request.Request(
        INDEXNOW,
        data=json.dumps(kropp).encode(),
        method="POST",
        headers={"Content-Type": "application/json; charset=utf-8"},
    )


def _varna(text: str) -> None:
    """En varning som GitHub Actions visar i körningens sammanfattning."""
    print(f"::warning::{text}")


def hamta(fil: Path, bas: str = BAS_URL) -> None:
    """Sparar den driftsatta sitemapen på `bas` i filen, eller ingenting om den inte går att
    hämta."""
    try:
        with urllib.request.urlopen(f"{bas}/sitemap.xml", timeout=TIDSGRANS_SEKUNDER) as svar:
            innehall = svar.read()
    except urllib.error.HTTPError as fel:
        _rapportera_http_fel_vid_hamtning(fel)
        return
    except NATFEL as fel:
        _varna(f"Den driftsatta sitemapen gick inte att hämta ({fel!r}): alla adresser skickas.")
        return
    fil.parent.mkdir(parents=True, exist_ok=True)
    fil.write_bytes(innehall)


def _rapportera_http_fel_vid_hamtning(fel: urllib.error.HTTPError) -> None:
    """404 betyder att sitemapen saknas, som vid den första driftsättningen. Andra koder är fel."""
    if fel.code == 404:
        print("Ingen driftsatt sitemap (HTTP 404): alla adresser räknas som nya.")
        return
    _varna(f"Den driftsatta sitemapen gav HTTP {fel.code}: alla adresser skickas.")


def _las_om_den_finns(fil: Path) -> str | None:
    return fil.read_text(encoding="utf-8") if fil.is_file() else None


def _gar_att_tolka(sitemap: str) -> bool:
    try:
        ET.fromstring(sitemap)
    except ET.ParseError:
        return False
    return True


def _las_driftsatt(fil: Path) -> str | None:
    """Den driftsatta sitemapen. Går den inte att tolka räknas den som saknad, med en varning."""
    innehall = _las_om_den_finns(fil)
    if innehall is None or _gar_att_tolka(innehall):
        return innehall
    _varna("Den driftsatta sitemapen gick inte att tolka: alla adresser skickas.")
    return None


def skicka(ny: Path, driftsatt: Path) -> None:
    """Skickar de ändrade adresserna till IndexNow och skriver svaret i loggen."""
    try:
        adresser = andrade_adresser(ny.read_text(encoding="utf-8"), _las_driftsatt(driftsatt))
    except ET.ParseError as fel:
        _varna(f"Den nya sitemapen gick inte att tolka ({fel}): IndexNow får inget anrop.")
        return
    if not adresser:
        print("Inga ändrade adresser: IndexNow får inget anrop.")
        return
    _anmal(adresser)


def _anmal(adresser: list[str]) -> None:
    """Anropar IndexNow och skriver svaret, eller felet som en varning, i loggen."""
    try:
        with urllib.request.urlopen(
            anmalan(adresser, las_nyckel()), timeout=TIDSGRANS_SEKUNDER
        ) as svar:
            print(f"IndexNow svarade {svar.getcode()} för {len(adresser)} adresser:")
    except urllib.error.HTTPError as fel:
        _varna(f"IndexNow svarade HTTP {fel.code} för {len(adresser)} adresser.")
        return
    except NATFEL as fel:
        _varna(f"IndexNow gick inte att nå ({fel!r}).")
        return
    for adress in adresser:
        print(f"  {adress}")


def _tolk() -> argparse.ArgumentParser:
    tolk = argparse.ArgumentParser(description="Ge IndexNow besked om ändrade sidor.")
    steg = tolk.add_subparsers(dest="steg", required=True)
    hamta_steget = steg.add_parser("hamta", help="spara den driftsatta sitemapen")
    hamta_steget.add_argument("fil", type=Path)
    hamta_steget.add_argument("--bas", default=BAS_URL, help="sajtens adress, utan / sist")
    skicka_steget = steg.add_parser("skicka", help="skicka de ändrade adresserna")
    skicka_steget.add_argument("ny", type=Path)
    skicka_steget.add_argument("driftsatt", type=Path)
    return tolk


def main(argument: list[str] | None = None) -> int:
    tolkat = _tolk().parse_args(argument)
    if tolkat.steg == "hamta":
        hamta(tolkat.fil, tolkat.bas)
    else:
        skicka(tolkat.ny, tolkat.driftsatt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
