"""Begränsad rik text från Sanity (Portable Text) som HTML (contracts/innehallsmodell.md).

Sanity sparar rik text som en lista av block. Ett block är ett stycke eller en punkt i en
punktlista, och har spann med text och markeringar: fetstil (`strong`) och länkar, som pekar
på en länk i blockets `markDefs`. Bygget vill ha texten som HTML med `<p>`, `<strong>`,
`<a href>`, `<ul>` och `<li>`, samma form som i ögonblicksbilden. Webbplatsen kontrollerar
HTML:en igen innan sidan byggs, så andra markeringar skrivs bara som text här.
"""

from html import escape
from itertools import groupby
from typing import Any

Block = dict[str, Any]


def som_html(block: list[Block]) -> str:
    """Blocken som HTML: stycken som `<p>` och punkter i följd som en `<ul>`."""
    delar: list[str] = []
    for ar_lista, foljd in groupby(block, key=_ar_listpunkt):
        if ar_lista:
            punkter = "".join(f"<li>{_innehall(blocket)}</li>" for blocket in foljd)
            delar.append(f"<ul>{punkter}</ul>")
        else:
            delar.extend(f"<p>{_innehall(blocket)}</p>" for blocket in foljd)
    return "".join(delar)


def som_text(blocket: Block) -> str:
    """Blockets text utan markeringar."""
    return "".join(spannet.get("text", "") for spannet in blocket.get("children", []))


def _ar_listpunkt(blocket: Block) -> bool:
    return bool(blocket.get("listItem"))


def _innehall(blocket: Block) -> str:
    """Blockets spann som HTML. Länkarna slås upp bland blockets `markDefs`."""
    lankar = {
        definition["_key"]: definition.get("href", "")
        for definition in blocket.get("markDefs", [])
        if definition.get("_type") == "link"
    }
    return "".join(_spannet(spannet, lankar) for spannet in blocket.get("children", []))


def _spannet(spannet: Block, lankar: dict[str, str]) -> str:
    """Spannets text, i `<strong>` om det är fetstil och i `<a>` om det är en länk."""
    html = escape(spannet.get("text", ""), quote=False)
    markeringar = spannet.get("marks", [])
    if "strong" in markeringar:
        html = f"<strong>{html}</strong>"
    for markering in markeringar:
        if markering in lankar:
            html = f'<a href="{escape(lankar[markering])}">{html}</a>'
    return html
