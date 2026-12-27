"""Laddar upp testinnehållet i `tests/data/innehall` till testprojektets dataset i Sanity (T375).

Med testinnehållet i testprojektet kan hela sajten byggas med `INNEHALL=sanity` (T158):

    SANITY_PROJEKT_ID=... SANITY_TEST_TOKEN=... uv run python scripts/ladda_testinnehall.py

Dokumenten får Sanitys format enligt `contracts/innehallsmodell.md`, och id ur testdatan: det
fasta id:t där kontraktet anger ett (`sida`, `eventtyp`, `omrade`), typens namn för enskilda
dokument och annars `<typ>-<slug eller tillval_id>`, för `fraga` `fraga-<löpnummer>`. Skriptet
skriver med `createOrReplace`, så det går att köra flera gånger utan att skapa dubbletter, och
rör inte testdokumenten med prefixet `test-`. `_updatedAt` sätts av Sanity, så dokumenten har
inget datum. Bilderna laddas inte upp, eftersom bilderna från Sanity kommer med T111.

Rik text, som är HTML i ögonblicksbilden, blir block (Portable Text): ett block per stycke
och per punkt i en punktlista, med fetstil och länkar som markeringar. Sektionernas stycken
är också begränsad rik text, och blocken från alla stycken blir sektionens text. Bara
standardbiblioteket (research R17).
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

ROT = Path(__file__).resolve().parents[1]
TESTINNEHALLET = ROT / "tests" / "data" / "innehall"
API_VERSION = "v2025-02-19"
DATASET = "production"
TIDSGRANS_SEKUNDER = 60
MILJOVARIABLER = ("SANITY_PROJEKT_ID", "SANITY_TEST_TOKEN")

TYPER_MED_FAST_ID = ("sida", "eventtyp", "omrade")
ENSKILDA = ("installningar", "bokningsvillkor")
UTELAMNADE_FALT = frozenset({"id", "uppdaterad", "bild", "foto"})
"""Fälten som inte laddas upp: id:t står i `_id`, datumet sätter Sanity och bilderna hör till
T111."""
BLOCKTAGGAR = frozenset({"p", "li"})

Dokument = dict[str, Any]


class _Blocktolk(HTMLParser):
    """Gör om begränsad rik text som HTML till block. Text utanför `<p>` och `<li>` blir ett
    eget stycke, som när webbplatsen visar en text utan stycken."""

    def __init__(self, forsta_nyckel: int = 0) -> None:
        super().__init__(convert_charrefs=True)
        self.forsta_nyckel = forsta_nyckel
        self.block: list[Dokument] = []
        self._blocket: Dokument | None = None
        self._markeringar: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in BLOCKTAGGAR:
            self._borja_block(listpunkt=tag == "li")
        elif tag == "strong":
            self._markeringar.append("strong")
        elif tag == "a":
            self._markeringar.append(self._lank(dict(attrs).get("href") or ""))

    def handle_endtag(self, tag: str) -> None:
        if tag in BLOCKTAGGAR:
            self._blocket = None
        elif tag in ("strong", "a"):
            self._markeringar.pop()

    def handle_data(self, data: str) -> None:
        if self._blocket is None and not data.strip():
            return
        blocket = self._blocket or self._borja_block(listpunkt=False)
        spann = blocket["children"]
        nyckel = f"{blocket['_key']}s{len(spann)}"
        markeringar = list(self._markeringar)
        spann.append({"_type": "span", "_key": nyckel, "text": data, "marks": markeringar})

    def _borja_block(self, *, listpunkt: bool) -> Dokument:
        blocket = _block(f"b{self.forsta_nyckel + len(self.block)}")
        if listpunkt:
            blocket |= {"listItem": "bullet", "level": 1}
        self.block.append(blocket)
        self._blocket = blocket
        return blocket

    def _lank(self, href: str) -> str:
        """Lägger till länken i blockets `markDefs` och returnerar markeringen som pekar på den."""
        blocket = self._blocket or self._borja_block(listpunkt=False)
        nyckel = f"{blocket['_key']}l{len(blocket['markDefs'])}"
        blocket["markDefs"].append({"_type": "link", "_key": nyckel, "href": href})
        return nyckel


def _block(nyckel: str) -> Dokument:
    """Ett tomt stycke, som spannen läggs till i."""
    return {"_type": "block", "_key": nyckel, "style": "normal", "markDefs": [], "children": []}


def block_ur_html(html: str, forsta_nyckel: int = 0) -> list[Dokument]:
    """HTML:en som block, med nycklarna `b<forsta_nyckel>`, `b<forsta_nyckel + 1>` och så vidare."""
    tolk = _Blocktolk(forsta_nyckel)
    tolk.feed(html)
    tolk.close()
    return tolk.block


def _rik_text(varde: dict[str, str]) -> dict[str, list[Dokument]]:
    return {sprak: block_ur_html(html) for sprak, html in varde.items()}


def _sektioner(sektioner: list[Dokument]) -> list[Dokument]:
    return [
        {
            "_type": "sektion",
            "_key": f"s{index}",
            "rubrik": sektion["rubrik"],
            "text": {"sv": _sektionens_block(sektion["stycken"])},
        }
        for index, sektion in enumerate(sektioner)
    ]


def _sektionens_block(stycken: list[dict[str, str]]) -> list[Dokument]:
    """Blocken från alla stycken i följd. Varje stycke tolkas för sig, så att ett stycke med
    ren text blir ett eget block, och nycklarna fortsätter där förra stycket slutade."""
    block: list[Dokument] = []
    for stycke in stycken:
        block += block_ur_html(stycke["sv"], forsta_nyckel=len(block))
    return block


def _referenser(id_: list[str]) -> list[Dokument]:
    return [{"_type": "reference", "_key": f"r{i}", "_ref": ref} for i, ref in enumerate(id_)]


def _slug(slug: str) -> Dokument:
    return {"_type": "slug", "current": slug}


def _med_nycklar(poster: list[Dokument]) -> list[Dokument]:
    return [{"_key": f"k{i}", **post} for i, post in enumerate(poster)]


OMVANDLINGAR: Mapping[str, Callable[[Any], Any]] = {
    "sektioner": _sektioner,
    "lokalt": _rik_text,
    "svar": _rik_text,
    "presentation": _rik_text,
    "text": _rik_text,
    "slug": _slug,
    "eventtyper": _referenser,
    "omraden": _referenser,
    "sociala_lankar": _med_nycklar,
}
"""Fälten som har en annan form i Sanity än i ögonblicksbilden, och hur de görs om."""


def _i_sanitys_format(typ: str, id_: str, data: Dokument) -> Dokument:
    dokument: Dokument = {"_id": id_, "_type": typ}
    for falt, varde in data.items():
        if falt not in UTELAMNADE_FALT:
            dokument[falt] = OMVANDLINGAR.get(falt, _samma)(varde)
    return dokument


def _samma(varde: Any) -> Any:
    return varde


def _las(katalog: Path, typ: str) -> Any:
    return json.loads((katalog / f"{typ}.json").read_text(encoding="utf-8"))


def _med_fast_id(katalog: Path) -> list[Dokument]:
    return [
        _i_sanitys_format(typ, data["id"], data)
        for typ in TYPER_MED_FAST_ID
        for data in _las(katalog, typ)
    ]


def _ovriga(katalog: Path) -> list[Dokument]:
    djar = [_i_sanitys_format("dj", f"dj-{d['slug']}", d) for d in _las(katalog, "dj")]
    tillval = [
        _i_sanitys_format("tillval_text", f"tillval_text-{t['tillval_id']}", t)
        for t in _las(katalog, "tillval_text")
    ]
    fragor = [
        _i_sanitys_format("fraga", f"fraga-{lopnummer}", f)
        for lopnummer, f in enumerate(_las(katalog, "fraga"), start=1)
    ]
    return [*djar, *tillval, *fragor]


def sanity_dokument(katalog: Path) -> list[Dokument]:
    """Ögonblicksbilden i katalogen som dokument i Sanitys format."""
    enskilda = [_i_sanitys_format(typ, typ, _las(katalog, typ)) for typ in ENSKILDA]
    return [*_med_fast_id(katalog), *enskilda, *_ovriga(katalog)]


def _skriv(projekt_id: str, token: str, dokumenten: list[Dokument]) -> None:
    """Skriver dokumenten med `createOrReplace` i en enda transaktion, så att referenserna
    mellan dem finns när Sanity prövar dem."""
    kropp = {"mutations": [{"createOrReplace": dokument} for dokument in dokumenten]}
    forfragan = urllib.request.Request(
        f"https://{projekt_id}.api.sanity.io/{API_VERSION}/data/mutate/{DATASET}",
        data=json.dumps(kropp).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(forfragan, timeout=TIDSGRANS_SEKUNDER) as svar:
        svar.read()


def _saknade_variabler() -> list[str]:
    return [variabel for variabel in MILJOVARIABLER if not os.environ.get(variabel)]


def main(argv: list[str] | None = None) -> int:
    tolk = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    tolk.parse_args(argv)
    saknade = _saknade_variabler()
    if saknade:
        print(f"Miljövariabler saknas: {', '.join(saknade)}", file=sys.stderr)
        return 1
    dokumenten = sanity_dokument(TESTINNEHALLET)
    try:
        _skriv(os.environ["SANITY_PROJEKT_ID"], os.environ["SANITY_TEST_TOKEN"], dokumenten)
    except urllib.error.HTTPError as fel:
        print(f"Sanity svarade {fel.code}: {fel.read().decode(errors='replace')}", file=sys.stderr)
        return 1
    except urllib.error.URLError as fel:
        print(f"Sanity gick inte att nå: {fel.reason}", file=sys.stderr)
        return 1
    print(f"Laddade upp {len(dokumenten)} dokument till testprojektet.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
