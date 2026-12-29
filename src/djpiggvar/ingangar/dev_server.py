"""Lokal server: serverar dist/ som CloudFront och skickar /api/* till Lambda-hanteraren.

python -m djpiggvar.ingangar.dev_server [--port 8000] [--dist dist] [--utkorg dist-dev/utkorg]
POST /api/prisforslag och POST /api/forfragan fungerar med JSON och formulär. Begränsningen av
anrop och förfrågningarna ligger i minnet, eftersom DJPIGGVAR_TABELL inte är satt lokalt.

Direkt efter att en förfrågan har sparats skickas bekräftelserna med `skicka_bekraftelser`, som
Lambdan gör via DynamoDB Streams i drift. Mejlen hamnar som `.eml`-filer i utkorgen
(`dist-dev/utkorg/`). Datumet bokningsvillkoren gäller från läses ur `bokningsvillkor.json` i
den byggda katalogen, så servern behöver inget nätverk (T078, T244).

När servern startar skriver den ut vilken innehållskälla sajten byggdes från. Bygget lämnar
uppgiften i build/innehallskalla.txt i arbetskatalogen (T380).
"""

import argparse
import mimetypes
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from djpiggvar.forfragningar import ForfraganMottagen
from djpiggvar.gemensamt.adaptrar.loggning import logga
from djpiggvar.ingangar import lambda_api, lambda_utskick
from djpiggvar.ingangar.sokvagar import BAS_URL, INNEHALLSKALLAN, projektrot
from djpiggvar.utskick.adaptrar.filutkorg import FilUtkorg
from djpiggvar.utskick.adaptrar.webbplats_villkor import SOKVAG, WebbplatsVillkor
from djpiggvar.utskick.tillampning.portar import VillkorEjLasbart
from djpiggvar.utskick.tillampning.skicka_bekraftelser import (
    Utskicksberoenden,
    skicka_bekraftelser,
)

Hanterare = Callable[[dict[str, Any], object], dict[str, Any]]
STANDARD_UTKORG = projektrot() / "dist-dev" / "utkorg"


def _fil_for(dist: Path, sokvag: str) -> Path | None:
    """Samma omskrivning som CloudFront Function: /sida/ och /sida → /sida/index.html."""
    ren = sokvag.split("?", 1)[0].lstrip("/")
    kandidat = dist / ren
    if sokvag.endswith("/") or not Path(ren).suffix:
        kandidat = kandidat / "index.html"
    try:
        kandidat.resolve().relative_to(dist.resolve())
    except ValueError:
        return None
    return kandidat if kandidat.is_file() else None


def skapa_api(dist: Path, utkorg: Path) -> Hanterare:
    """API-hanteraren som skickar bekräftelserna till utkorgen direkt efter skrivningen."""
    beroenden = Utskicksberoenden(
        arkiv=lambda_api.forfragningsarkiv(),
        byggare=lambda_utskick.skapa_byggare(
            WebbplatsVillkor(BAS_URL, hamta=lambda _: (dist / SOKVAG.lstrip("/")).read_bytes())
        ),
        sandare=FilUtkorg(utkorg),
    )

    def vid_mottagen(handelse: ForfraganMottagen) -> None:
        """Skickar bekräftelserna till utkorgen och loggar två kända fel i stället för att kasta.

        En saknad text eller ett saknat värde (`LookupError`) och bokningsvillkor som inte
        går att läsa (`VillkorEjLasbart`) loggas, så att besökaren ändå får sitt svar.
        Andra fel, till exempel ett mallfel, fångas inte utan går vidare.
        """
        try:
            resultat = skicka_bekraftelser(handelse, beroenden)
            lambda_utskick.logga_resultat(handelse.referens, resultat)
        except (LookupError, VillkorEjLasbart) as fel:
            logga("mejl_utkorg_misslyckades", referens=handelse.referens.varde, fel=str(fel))

    return lambda handelse, kontext: lambda_api.hantera(handelse, kontext, vid_mottagen)


def _skicka_fil(forfragan: BaseHTTPRequestHandler, dist: Path) -> None:
    """Svarar på en GET med filen i dist/, eller med 404-sidan."""
    fil = _fil_for(dist, forfragan.path)
    status = 200
    if fil is None:
        fil, status = dist / "404.html", 404
    innehall = fil.read_bytes()
    forfragan.send_response(status)
    forfragan.send_header("content-type", mimetypes.guess_type(fil.name)[0] or "text/html")
    forfragan.send_header("content-length", str(len(innehall)))
    forfragan.end_headers()
    forfragan.wfile.write(innehall)


def _api_handelse(forfragan: BaseHTTPRequestHandler, metod: str) -> dict[str, Any]:
    """Gör om en HTTP-förfrågan till samma händelse som Lambdans funktions-URL ger."""
    langd = int(forfragan.headers.get("content-length") or 0)
    kropp = forfragan.rfile.read(langd).decode("utf-8") if langd else None
    return {
        "version": "2.0",
        "rawPath": forfragan.path.split("?", 1)[0],
        "headers": {k.lower(): v for k, v in forfragan.headers.items()},
        "requestContext": {
            "http": {
                "method": metod,
                "path": forfragan.path,
                "sourceIp": forfragan.client_address[0],
            }
        },
        "body": kropp,
        "isBase64Encoded": False,
    }


def _skicka_svar(forfragan: BaseHTTPRequestHandler, svar: dict[str, Any]) -> None:
    data = str(svar.get("body", "")).encode("utf-8")
    forfragan.send_response(int(svar["statusCode"]))
    for namn, varde in svar.get("headers", {}).items():
        forfragan.send_header(namn, varde)
    forfragan.send_header("content-length", str(len(data)))
    forfragan.end_headers()
    forfragan.wfile.write(data)


def skapa_server(
    dist: Path, port: int, utkorg: Path | None = None, api: Hanterare | None = None
) -> ThreadingHTTPServer:
    hanterare = api or skapa_api(dist, utkorg or STANDARD_UTKORG)

    class Forfragan(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            del format, args  # tyst i tester

        def do_GET(self) -> None:
            if self.path.startswith("/api/"):
                self._api("GET")
            else:
                _skicka_fil(self, dist)

        def do_POST(self) -> None:
            self._api("POST")

        def _api(self, metod: str) -> None:
            _skicka_svar(self, hanterare(_api_handelse(self, metod), None))

    return ThreadingHTTPServer(("127.0.0.1", port), Forfragan)


def starta_i_bakgrunden(
    dist: Path, port: int = 0, utkorg: Path | None = None
) -> ThreadingHTTPServer:
    """Startar servern i en egen tråd (för e2e-tester). Port 0 = valfri ledig port."""
    server = skapa_server(dist, port, utkorg)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def _raden_om_innehallskallan() -> str:
    """Raden om källan som sajten byggdes från. Servern startar också utan uppgiften."""
    if not INNEHALLSKALLAN.is_file():
        return f"Innehållskällan är okänd: {INNEHALLSKALLAN} saknas"
    return f"Innehållet kommer från {INNEHALLSKALLAN.read_text(encoding='utf-8').strip()}"


def main() -> None:
    tolk = argparse.ArgumentParser(description="Lokal server för DJ Piggvar.")
    tolk.add_argument("--port", type=int, default=8000)
    tolk.add_argument("--dist", type=Path, default=projektrot() / "dist")
    tolk.add_argument("--utkorg", type=Path, default=STANDARD_UTKORG)
    argument = tolk.parse_args()
    server = skapa_server(argument.dist, argument.port, argument.utkorg)
    print(f"DJ Piggvar körs på http://localhost:{argument.port} (Ctrl+C avslutar)")
    print(_raden_om_innehallskallan())
    print(f"Mejlen sparas som .eml-filer i {argument.utkorg}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
