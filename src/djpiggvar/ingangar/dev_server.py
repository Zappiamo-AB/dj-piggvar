"""Lokal server: serverar dist/ som CloudFront och skickar /api/* till Lambda-hanteraren.

python -m djpiggvar.ingangar.dev_server [--port 8000] [--dist dist]
POST /api/prisforslag fungerar med JSON och formulär. Begränsningen av anrop räknas i minnet,
eftersom DJPIGGVAR_TABELL inte är satt lokalt. Utkorgen för mejl kopplas in i US2.
"""

import argparse
import mimetypes
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from djpiggvar.ingangar import lambda_api
from djpiggvar.ingangar.sokvagar import projektrot

Hanterare = Callable[[dict[str, Any], object], dict[str, Any]]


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


def skapa_server(dist: Path, port: int, api: Hanterare = lambda_api.hantera) -> ThreadingHTTPServer:
    class Forfragan(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            del format, args  # tyst i tester

        def do_GET(self) -> None:
            if self.path.startswith("/api/"):
                self._api("GET")
                return
            fil = _fil_for(dist, self.path)
            status = 200
            if fil is None:
                fil, status = dist / "404.html", 404
            innehall = fil.read_bytes()
            self.send_response(status)
            self.send_header("content-type", mimetypes.guess_type(fil.name)[0] or "text/html")
            self.send_header("content-length", str(len(innehall)))
            self.end_headers()
            self.wfile.write(innehall)

        def do_POST(self) -> None:
            self._api("POST")

        def _api(self, metod: str) -> None:
            langd = int(self.headers.get("content-length") or 0)
            kropp = self.rfile.read(langd).decode("utf-8") if langd else None
            handelse = {
                "version": "2.0",
                "rawPath": self.path.split("?", 1)[0],
                "headers": {k.lower(): v for k, v in self.headers.items()},
                "requestContext": {
                    "http": {"method": metod, "path": self.path, "sourceIp": self.client_address[0]}
                },
                "body": kropp,
                "isBase64Encoded": False,
            }
            svar = api(handelse, None)
            data = str(svar.get("body", "")).encode("utf-8")
            self.send_response(int(svar["statusCode"]))
            for namn, varde in svar.get("headers", {}).items():
                self.send_header(namn, varde)
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return ThreadingHTTPServer(("127.0.0.1", port), Forfragan)


def starta_i_bakgrunden(dist: Path, port: int = 0) -> ThreadingHTTPServer:
    """Startar servern i en egen tråd (för e2e-tester). Port 0 = valfri ledig port."""
    server = skapa_server(dist, port)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def main() -> None:
    tolk = argparse.ArgumentParser(description="Lokal server för DJ Piggvar.")
    tolk.add_argument("--port", type=int, default=8000)
    tolk.add_argument("--dist", type=Path, default=projektrot() / "dist")
    argument = tolk.parse_args()
    server = skapa_server(argument.dist, argument.port)
    print(f"DJ Piggvar körs på http://localhost:{argument.port} (Ctrl+C avslutar)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
