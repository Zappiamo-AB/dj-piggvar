"""Laddar upp testinnehållet i `tests/data/innehall` till testprojektets dataset i Sanity (T375).

Med testinnehållet i testprojektet kan hela sajten byggas med `INNEHALL=sanity` (T158):

    SANITY_PROJEKT_ID=... SANITY_TEST_TOKEN=... uv run python scripts/ladda_testinnehall.py

Dokumenten får Sanitys format enligt `contracts/innehallsmodell.md`, och id ur testdatan: det
fasta id:t där kontraktet anger ett (`sida`, `eventtyp`, `omrade`), typens namn för enskilda
dokument och annars `<typ>-<slug eller tillval_id>`, för `fraga` `fraga-<löpnummer>`.
`_updatedAt` sätts av Sanity, så dokumenten har inget datum.

Skriptet läser först dokumenten som finns i testprojektet och skriver bara dem som saknas eller
skiljer sig från testinnehållet, med `createOrReplace`. Varje skrivet dokument startar en
körning av `publicera.yml`, så en uppladdning utan ändringar startar ingen (T403, research R19).
Skriptet rör inte testdokumenten med prefixet `test-`.

Bilderna (`bild` och `foto`) laddas upp med Sanitys assets-API, och dokumenten pekar på
tillgången som svaret ger (T383 (b)). Uppladdningen tar den bredaste JPEG-varianten av bilden
som finns i `static/bilder`, till exempel `start-hero-2400.jpg`. Sanity känner igen en bild som
redan finns, så en ny körning skapar ingen ny tillgång.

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
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

ROT = Path(__file__).resolve().parents[1]
TESTINNEHALLET = ROT / "tests" / "data" / "innehall"
BILDERNA = ROT / "static" / "bilder"
API_VERSION = "v2025-02-19"
DATASET = "production"
TIDSGRANS_SEKUNDER = 60
MILJOVARIABLER = ("SANITY_PROJEKT_ID", "SANITY_TEST_TOKEN")

TYPER_MED_FAST_ID = ("sida", "eventtyp", "omrade")
ENSKILDA = ("installningar", "bokningsvillkor")
BILDFALT = ("bild", "foto")
UTELAMNADE_FALT = frozenset({"id", "uppdaterad", *BILDFALT})
"""Fälten som inte skrivs som de är: id:t står i `_id`, datumet sätter Sanity och bilderna
pekar på tillgångar som laddas upp för sig."""
BLOCKTAGGAR = frozenset({"p", "li"})

Dokument = dict[str, Any]
Bildfalt = Callable[[Dokument], Dokument | None]
"""Gör om en bild i ögonblicksbildens form, `{fil, alt}`, till ett bildfält i Sanity."""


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


def _i_sanitys_format(typ: str, id_: str, data: Dokument, bildfalt: Bildfalt) -> Dokument:
    dokument: Dokument = {"_id": id_, "_type": typ}
    for falt, varde in data.items():
        if falt not in UTELAMNADE_FALT:
            dokument[falt] = OMVANDLINGAR.get(falt, _samma)(varde)
    return dokument | _bilderna(data, bildfalt)


def _bilderna(data: Dokument, bildfalt: Bildfalt) -> Dokument:
    """Dokumentets bilder som bildfält i Sanity. En bild som inte blir något fält utelämnas."""
    bilder = {falt: bildfalt(data[falt]) for falt in BILDFALT if falt in data}
    return {falt: bild for falt, bild in bilder.items() if bild is not None}


def _samma(varde: Any) -> Any:
    return varde


def _utan_bilder(_bild: Dokument) -> None:
    """Utelämnar bilderna, när dokumenten görs om utan att något laddas upp."""
    return None


def _las(katalog: Path, typ: str) -> Any:
    return json.loads((katalog / f"{typ}.json").read_text(encoding="utf-8"))


def _med_fast_id(katalog: Path, bildfalt: Bildfalt) -> list[Dokument]:
    return [
        _i_sanitys_format(typ, data["id"], data, bildfalt)
        for typ in TYPER_MED_FAST_ID
        for data in _las(katalog, typ)
    ]


def _ovriga(katalog: Path, bildfalt: Bildfalt) -> list[Dokument]:
    djar = [_i_sanitys_format("dj", f"dj-{d['slug']}", d, bildfalt) for d in _las(katalog, "dj")]
    tillval = [
        _i_sanitys_format("tillval_text", f"tillval_text-{t['tillval_id']}", t, bildfalt)
        for t in _las(katalog, "tillval_text")
    ]
    fragor = [
        _i_sanitys_format("fraga", f"fraga-{lopnummer}", f, bildfalt)
        for lopnummer, f in enumerate(_las(katalog, "fraga"), start=1)
    ]
    return [*djar, *tillval, *fragor]


def sanity_dokument(katalog: Path, bildfalt: Bildfalt = _utan_bilder) -> list[Dokument]:
    """Ögonblicksbilden i katalogen som dokument i Sanitys format. Bilderna görs om med
    `bildfalt`, och utelämnas utan."""
    enskilda = [_i_sanitys_format(typ, typ, _las(katalog, typ), bildfalt) for typ in ENSKILDA]
    return [*_med_fast_id(katalog, bildfalt), *enskilda, *_ovriga(katalog, bildfalt)]


def _bredden(variant: Path) -> int:
    """Bredden i variantens namn, `<fil>-<bredd>.jpg`."""
    return int(variant.stem.rsplit("-", 1)[1])


def _storsta_varianten(bildkatalog: Path, fil: str) -> Path:
    """Den bredaste JPEG-varianten av bilden i katalogen."""
    return max(bildkatalog.glob(f"{fil}-*.jpg"), key=_bredden)


@dataclass(frozen=True)
class Bilduppladdning:
    """Laddar upp bilderna till testprojektet med Sanitys assets-API."""

    projekt_id: str
    token: str
    bildkatalog: Path

    def bildfalt(self, bild: Dokument) -> Dokument:
        """Laddar upp bilden och ger bildfältet som pekar på tillgången."""
        tillgang = self._ladda_upp(_storsta_varianten(self.bildkatalog, bild["fil"]))
        referens = {"_type": "reference", "_ref": tillgang}
        return {"_type": "image", "asset": referens, "alt": bild["alt"]}

    def _ladda_upp(self, fil: Path) -> str:
        """Tillgångens id i Sanity."""
        forfragan = urllib.request.Request(
            f"https://{self.projekt_id}.api.sanity.io/{API_VERSION}/assets/images/{DATASET}"
            f"?{urllib.parse.urlencode({'filename': fil.name})}",
            data=fil.read_bytes(),
            headers={"Authorization": f"Bearer {self.token}", "Content-Type": "image/jpeg"},
            method="POST",
        )
        with urllib.request.urlopen(forfragan, timeout=TIDSGRANS_SEKUNDER) as svar:
            return str(json.loads(svar.read())["document"]["_id"])


def _las_befintliga(projekt_id: str, token: str, id_: list[str]) -> list[Dokument]:
    """De publicerade dokumenten i testprojektet som har något av id:na."""
    parametrar = urllib.parse.urlencode(
        {"query": "*[_id in $id]", "$id": json.dumps(id_), "perspective": "published"}
    )
    forfragan = urllib.request.Request(
        f"https://{projekt_id}.api.sanity.io/{API_VERSION}/data/query/{DATASET}?{parametrar}",
        headers={"Authorization": f"Bearer {token}"},
    )
    with urllib.request.urlopen(forfragan, timeout=TIDSGRANS_SEKUNDER) as svar:
        befintliga: list[Dokument] = json.loads(svar.read())["result"]
    return befintliga


def _utan_sanitys_falt(dokument: Dokument) -> Dokument:
    """Dokumentet utan fälten som Sanity sätter själv, till exempel `_rev` och `_updatedAt`.
    De börjar med understreck, som bara `_id` och `_type` gör av fälten som skriptet skriver."""
    return {
        falt: varde
        for falt, varde in dokument.items()
        if falt in ("_id", "_type") or not falt.startswith("_")
    }


def _andrade(dokumenten: list[Dokument], befintliga: list[Dokument]) -> list[Dokument]:
    """Dokumenten som saknas i testprojektet eller skiljer sig från det som finns där."""
    i_projektet = {dokument["_id"]: _utan_sanitys_falt(dokument) for dokument in befintliga}
    return [dokument for dokument in dokumenten if i_projektet.get(dokument["_id"]) != dokument]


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


@dataclass(frozen=True)
class Resultat:
    """Hur många dokument uppladdningen skrev och hur många som redan var likadana."""

    skrivna: int
    oforandrade: int


def _ladda_upp(projekt_id: str, token: str) -> Resultat:
    """Laddar upp bilderna och de dokument som har ändrats. Testprojektet läses först, så att
    inget laddas upp om läsningen misslyckas."""
    alla_id = [dokument["_id"] for dokument in sanity_dokument(TESTINNEHALLET)]
    befintliga = _las_befintliga(projekt_id, token, alla_id)
    uppladdning = Bilduppladdning(projekt_id, token, BILDERNA)
    dokumenten = sanity_dokument(TESTINNEHALLET, uppladdning.bildfalt)
    andrade = _andrade(dokumenten, befintliga)
    if andrade:
        _skriv(projekt_id, token, andrade)
    return Resultat(skrivna=len(andrade), oforandrade=len(dokumenten) - len(andrade))


def _saknade_variabler() -> list[str]:
    return [variabel for variabel in MILJOVARIABLER if not os.environ.get(variabel)]


def main(argv: list[str] | None = None) -> int:
    tolk = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    tolk.parse_args(argv)
    saknade = _saknade_variabler()
    if saknade:
        print(f"Miljövariabler saknas: {', '.join(saknade)}", file=sys.stderr)
        return 1
    try:
        resultat = _ladda_upp(os.environ["SANITY_PROJEKT_ID"], os.environ["SANITY_TEST_TOKEN"])
    except urllib.error.HTTPError as fel:
        print(f"Sanity svarade {fel.code}: {fel.read().decode(errors='replace')}", file=sys.stderr)
        return 1
    except urllib.error.URLError as fel:
        print(f"Sanity gick inte att nå: {fel.reason}", file=sys.stderr)
        return 1
    print(
        f"Skrev {resultat.skrivna} dokument till testprojektet. "
        f"{resultat.oforandrade} var oförändrade."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
