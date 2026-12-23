"""`sitemap.xml` och `robots.txt` (contracts/sajt.md, FR-052, FR-053).

Sitemap listar varje publicerad sida med `<lastmod>`, samma datum som sidan visar. 404-sidan
och API:ts sidor finns inte med. `robots.txt` tillåter allt utom `/api/` och pekar på sitemap.
"""

from collections.abc import Sequence
from xml.sax.saxutils import escape

from djpiggvar.webbplats.tillampning.sidram import Sidram

NAMNRYMD = "http://www.sitemaps.org/schemas/sitemap/0.9"


def sitemap_xml(bas_url: str, sidor: Sequence[Sidram]) -> str:
    rader = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<urlset xmlns="{NAMNRYMD}">',
        *(_url(bas_url, sida) for sida in sidor),
        "</urlset>",
    ]
    return "\n".join(rader) + "\n"


def robots_txt(bas_url: str) -> str:
    return f"User-agent: *\nDisallow: /api/\n\nSitemap: {bas_url}/sitemap.xml\n"


def _url(bas_url: str, sida: Sidram) -> str:
    adress = escape(bas_url + sida.sokvag)
    return f"  <url><loc>{adress}</loc><lastmod>{sida.uppdaterad.isoformat()}</lastmod></url>"
