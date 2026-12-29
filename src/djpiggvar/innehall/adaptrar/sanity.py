"""Innehållskälla från Sanity: skyddslagret mot CMS:et (T110, research R17 och R18,
contracts/innehallsmodell.md, *Vad bygget hämtar*).

Källan hämtar med en GROQ-fråga per dokumenttyp från Sanitys API (`api.sanity.io`, inte CDN:et
`apicdn.sanity.io`, så att bygget som en publicering startar ser ändringen direkt, research R19
*Ändring 2026-12-28*), utan token och med perspektivet `published`, bara publicerade dokument.
Ett dokument vars id börjar med `drafts.` är ett utkast och tas bort, också om svaret skulle
innehålla det. Dokumenten görs om till ögonblicksbildens form, och `Dokumentkalla` gör resten,
så att båda källorna har samma felregler. Bara `urllib` i standardbiblioteket (research R17).

Det som skiljer Sanitys form från ögonblicksbildens:

- `_id` är sidans id, och `_updatedAt` blir `uppdaterad`, datumet i Sverige.
- Rik text är block (Portable Text), som blir HTML. Sektionernas text blir ett stycke med hela
  textens HTML, som de andra rika texterna.
- En slug är `{current}`, en referens `{_ref}` och en bild `{asset: {_ref}, crop, hotspot, alt}`.
  Bildens `fil` är bildens namn i `dist/bilder/`, tillgångens id och formatet som sidan visar
  bilden i, till exempel `<id>-16x9` (T111, `bilder.py`). Bildens filformat syns bara i
  Sanitys form, så källan stoppar själv SVG i alla bildfält och en logotyp som inte är PNG eller
  WebP, med samma början på felet som `Dokumentkalla` (T388).
- Poster i listor har `_key`, som inte hör till innehållet.

`hamta_innehallet` hämtar allt publicerat innehåll på en gång, i ögonblicksbildens form, och
bilderna i det. Bygget sparar innehållet i `build/innehall/` och bygger sajten från det, så att
sajttesterna jämför med samma innehåll som bygget använde (T383 (a)).

Hämtningen är delad i två, så att bygget kan spara svaren från Sanity och senare bygga från dem
utan att fråga Sanity (innehållsreserven, T409, research R61 punkt 4): `hamta_svaren` hämtar dem
och `tolka_svaren` gör om dem, med samma felregler för nya och sparade svar.
"""

import json
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from djpiggvar.innehall.adaptrar.bilder import Bildformat, Sanitybild, sanitybild
from djpiggvar.innehall.adaptrar.dokumentkalla import (
    Dokument,
    Dokumentkalla,
    djens_namn,
    kundens_namn,
    sidans_namn,
    tillvalstextens_namn,
)
from djpiggvar.innehall.adaptrar.portabel_text import som_html
from djpiggvar.innehall.doman.modeller import FelIInnehall

API_VERSION = "v2025-02-19"
DATASET = "production"
UTKAST = "drafts."
TIDSGRANS_SEKUNDER = 30
SVERIGE = ZoneInfo("Europe/Stockholm")
SEXTON_NIO: Bildformat = (16, 9)
FYRA_TRE: Bildformat = (4, 3)
SVG = "svg"
LOGOTYPENS_ANDELSER = ("png", "webp")
"""Filformaten för en logotyp, de som kan ha genomskinlig bakgrund (research R20)."""
LISTOR = ("sida", "eventtyp", "omrade", "fraga", "dj", "tillval_text")
"""Dokumenttyperna med flera dokument, en lista per typ i ögonblicksbilden."""
ENSKILDA = ("installningar", "bokningsvillkor", "fakta")
"""Dokumenttyperna med ett dokument, som har typens namn som id."""

Omvandling = Callable[[Any], Any]

Svaren = Mapping[str, list[dict[str, Any]]]
"""De publicerade dokumenten per typ i `LISTOR` och `ENSKILDA`, i Sanitys form."""


def _datum_i_sverige(tidpunkt: str) -> str:
    """`_updatedAt`, som är en tidpunkt i UTC, som datum i Sverige."""
    return datetime.fromisoformat(tidpunkt).astimezone(SVERIGE).date().isoformat()


def _rik_text(varde: dict[str, Any]) -> dict[str, str]:
    """Ett språkfält med rik text, där varje språk är en lista av block, som HTML."""
    return {sprak: som_html(block) for sprak, block in varde.items() if isinstance(block, list)}


def _sektioner(sektioner: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Sektionerna med den svenska texten som HTML i ett stycke och bilden i 16:9 (T384).
    Engelska visas inte än (FR-024), och stycket har ingen engelsk text."""
    return [
        {
            "rubrik": sektion.get("rubrik"),
            "stycken": _sektionens_stycken(sektion),
            "bild": _bild(sektion.get("bild", {}), SEXTON_NIO),
        }
        for sektion in sektioner
    ]


def _sektionens_stycken(sektion: dict[str, Any]) -> list[dict[str, str]]:
    """Ett stycke med textens HTML, eller inga stycken när texten saknas."""
    block = sektion.get("text", {}).get("sv", [])
    return [{"sv": som_html(block)}] if block else []


def _bild(bild: dict[str, Any], bildformat: Bildformat) -> dict[str, Any] | None:
    """Bilden med bildens namn i formatet som `fil`. En bild utan tillgång är ingen bild."""
    if "asset" not in bild:
        return None
    return {"fil": sanitybild(bild, bildformat).namn, "alt": bild.get("alt")}


def _referenser(referenser: list[dict[str, str]]) -> list[str]:
    return [referens["_ref"] for referens in referenser]


def _slug(slug: dict[str, str]) -> str | None:
    return slug.get("current")


def _utan_nycklar(poster: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Posterna utan Sanitys fält, som `_key`."""
    return [_utan_systemfalt(post) for post in poster]


def _logotyp(bild: dict[str, Any]) -> dict[str, Any] | None:
    """Logotypen, som visas hel: bildens namn är tillgångens id, och tillgångens bredd och höjd
    följer med, så att sidan kan visa logotypen i dess egna proportioner."""
    if "asset" not in bild:
        return None
    tillgang = sanitybild(bild, None).tillgang
    return {
        "fil": tillgang.id,
        "alt": bild.get("alt"),
        "bredd": tillgang.bredd,
        "hojd": tillgang.hojd,
    }


def _kunder(kunder: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{**kund, "logotyp": _logotyp(kund.get("logotyp", {}))} for kund in kunder]


def _utan_systemfalt(dokument: dict[str, Any]) -> dict[str, Any]:
    return {falt: varde for falt, varde in dokument.items() if not falt.startswith("_")}


BILDFALTEN: Mapping[str, Mapping[str, Bildformat]] = {
    "sida": {"bild": SEXTON_NIO},
    "eventtyp": {"bild": SEXTON_NIO},
    "omrade": {"bild": SEXTON_NIO},
    "dj": {"foto": FYRA_TRE},
    "tillval_text": {"foto": SEXTON_NIO},
}
"""Bildfälten per dokumenttyp och formatet som sidan visar bilden i: bakgrundsbilden
(`templates/delar/hero.html.j2`) och utrustningens foton (`utrustning.html.j2`) i 16:9, och
DJ:ns foto (`dj_foto.html.j2`) i 4:3. Bilderna i listor står inte här: sektionernas bilder visas i
16:9 (`_sektioner`, `sektioner.html.j2`), och kundernas logotyper i fakta beskärs inte, utan visas
hela med sina egna proportioner (`_logotyp`, `fakta.html.j2`)."""

SIDANS_FALT: Mapping[str, Omvandling] = {"sektioner": _sektioner}

OMVANDLINGAR: Mapping[str, Mapping[str, Omvandling]] = {
    "sida": SIDANS_FALT,
    "eventtyp": SIDANS_FALT,
    "omrade": {**SIDANS_FALT, "lokalt": _rik_text},
    "fraga": {"svar": _rik_text, "omraden": _referenser},
    "dj": {
        "slug": _slug,
        "presentation": _rik_text,
        "eventtyper": _referenser,
        "sociala_lankar": _utan_nycklar,
    },
    "tillval_text": {},
    "installningar": {"sociala_lankar": _utan_nycklar},
    "bokningsvillkor": {"text": _rik_text},
    "fakta": {"kunder": _kunder},
}
"""Fälten utom bilderna som har en annan form i Sanity, per dokumenttyp, och hur de görs om."""


def _bilderna_som_filer(typ: str, data: dict[str, Any]) -> dict[str, Any]:
    """Bildfälten i dokumentet med bildens namn i sidans format som `fil`."""
    falten = BILDFALTEN.get(typ, {})
    return {
        falt: _bild(data[falt], bildformat) for falt, bildformat in falten.items() if falt in data
    }


def _andelsen(bild: dict[str, Any]) -> str | None:
    """Bildfilens ändelse i Sanity, eller `None` för en bild utan tillgång."""
    return sanitybild(bild, None).tillgang.andelse if "asset" in bild else None


def _bilder_med_etikett(typ: str, dokument: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Dokumentets bilder utom logotyperna, med fältets etikett i felen."""
    falten = [(falt.capitalize(), dokument.get(falt, {})) for falt in BILDFALTEN.get(typ, {})]
    sektionernas = [
        ("Sektionens bild", sektion.get("bild", {})) for sektion in dokument.get("sektioner", [])
    ]
    return falten + sektionernas


def _namnet_i_felen(typ: str, dokument: dict[str, Any]) -> str:
    """Namnet i felen för ett Sanity-dokument av en typ med bildfält (`BILDFALTEN`)."""
    if typ == "dj":
        return djens_namn(dokument.get("namn"), _slug(dokument.get("slug", {})))
    if typ == "tillval_text":
        return tillvalstextens_namn(dokument.get("tillval_id"), dokument.get("beskrivning"))
    return sidans_namn(typ, dokument["_id"])


def _stoppa_svg(typ: str, dokument: dict[str, Any]) -> None:
    """SVG går inte att använda i något bildfält (ägarens beslut 2026-12-29, research R20)."""
    for etikett, bild in _bilder_med_etikett(typ, dokument):
        if _andelsen(bild) == SVG:
            namnet = _namnet_i_felen(typ, dokument)
            raise FelIInnehall(
                f"{namnet}: {etikett} får inte vara SVG. Använd JPEG, PNG eller WebP."
            )


def _prova_logotyperna(dokument: dict[str, Any]) -> None:
    """En logotyp är PNG eller WebP, så att genomskinligheten finns kvar (T388). En logotyp utan
    bild stoppas av `Dokumentkalla`."""
    for nummer, kund in enumerate(dokument.get("kunder", []), start=1):
        andelse = _andelsen(kund.get("logotyp", {}))
        if andelse not in (None, *LOGOTYPENS_ANDELSER):
            raise FelIInnehall(
                f"{kundens_namn(kund, nummer)}: Logotyp ska vara PNG eller WebP, "
                f"är {andelse.upper()}."
            )


def som_ogonblicksbild(typ: str, dokument: dict[str, Any]) -> Dokument:
    """Sanity-dokumentet i ögonblicksbildens form. En bild i ett filformat som inte går att
    använda ger fel med dokumentets namn."""
    _stoppa_svg(typ, dokument)
    _prova_logotyperna(dokument)
    data = _utan_systemfalt(dokument)
    for falt, omvandling in OMVANDLINGAR[typ].items():
        if falt in data:
            data[falt] = omvandling(data[falt])
    datum = _datum_i_sverige(dokument["_updatedAt"])
    return {**data, **_bilderna_som_filer(typ, data), "id": dokument["_id"], "uppdaterad": datum}


def sanitybilder(typ: str, dokument: dict[str, Any]) -> list[Sanitybild]:
    """Bilderna i Sanity-dokumentet, i formatet som sidan visar dem i. En bild utan tillgång
    är ingen bild."""
    bildfalten = BILDFALTEN.get(typ, {})
    falten: list[tuple[dict[str, Any], Bildformat | None]] = [
        (dokument.get(falt, {}), format_) for falt, format_ in bildfalten.items()
    ]
    sektionernas = [(s.get("bild", {}), SEXTON_NIO) for s in dokument.get("sektioner", [])]
    logotyper = [(kund.get("logotyp", {}), None) for kund in dokument.get("kunder", [])]
    alla = [*falten, *sektionernas, *logotyper]
    return [sanitybild(bild, format_) for bild, format_ in alla if "asset" in bild]


def _ar_publicerat(dokument: dict[str, Any]) -> bool:
    return not str(dokument["_id"]).startswith(UTKAST)


@dataclass(frozen=True)
class HamtatInnehall:
    """Innehållet som bygget hämtade: dokumenten i ögonblicksbildens form, en lista per typ i
    `LISTOR` och ett dokument per typ i `ENSKILDA` som finns, och bilderna i dem."""

    dokument: Mapping[str, list[Dokument] | Dokument]
    bilder: tuple[Sanitybild, ...]


def tolka_svaren(svaren: Svaren) -> HamtatInnehall:
    """Svaren från Sanity som hämtat innehåll. En enskild typ utan dokument utelämnas, som i
    ögonblicksbilden."""
    som_listor = {
        typ: [som_ogonblicksbild(typ, d) for d in dokumenten] for typ, dokumenten in svaren.items()
    }
    dokument: dict[str, list[Dokument] | Dokument] = {typ: som_listor[typ] for typ in LISTOR}
    dokument |= {typ: som_listor[typ][0] for typ in ENSKILDA if som_listor[typ]}
    bilder = (bild for typ, lista in svaren.items() for d in lista for bild in sanitybilder(typ, d))
    return HamtatInnehall(dokument=dokument, bilder=tuple(bilder))


def spara_svaren(fil: Path, svaren: Svaren) -> None:
    """Sparar svaren som de kom från Sanity (T409)."""
    fil.parent.mkdir(parents=True, exist_ok=True)
    fil.write_text(json.dumps(svaren, ensure_ascii=False), encoding="utf-8")


def las_svaren(fil: Path) -> Svaren:
    """Svaren som `spara_svaren` sparade. Filen kan vara skriven av en äldre version av koden, så
    en dokumenttyp som inte fanns då har inga dokument, och en borttagen typ utelämnas."""
    sparade = json.loads(fil.read_text(encoding="utf-8"))
    return {typ: sparade.get(typ, []) for typ in (*LISTOR, *ENSKILDA)}


@dataclass(frozen=True)
class SanityKalla(Dokumentkalla):
    """Innehållet i Sanity-projektet `projekt_id`, datasetet `production`."""

    projekt_id: str

    def _fraga(self, groq: str) -> Any:
        parametrar = urllib.parse.urlencode({"query": groq, "perspective": "published"})
        adress = (
            f"https://{self.projekt_id}.api.sanity.io/{API_VERSION}/data/query/{DATASET}"
            f"?{parametrar}"
        )
        with urllib.request.urlopen(adress, timeout=TIDSGRANS_SEKUNDER) as svar:
            return json.loads(svar.read())["result"]

    def _publicerade(self, typ: str, villkor: str = "") -> list[dict[str, Any]]:
        """De publicerade dokumenten av typen i Sanitys form."""
        resultat = self._fraga(f'*[_type == "{typ}"{villkor}]')
        return [d for d in resultat if _ar_publicerat(d)]

    def _publicerat_enskilt(self, typ: str) -> list[dict[str, Any]]:
        """Det enskilda dokumentet, som har typens namn som id, i en lista som är tom när det
        saknas (contracts/innehallsmodell.md)."""
        dokumenten = self._publicerade(typ, f' && _id == "{typ}"')
        return [d for d in dokumenten if d["_id"] == typ][:1]

    def hamta_svaren(self) -> Svaren:
        """Allt publicerat innehåll som Sanity svarade, utan utkast (T409)."""
        svaren = {typ: self._publicerade(typ) for typ in LISTOR}
        return svaren | {typ: self._publicerat_enskilt(typ) for typ in ENSKILDA}

    def hamta_innehallet(self) -> HamtatInnehall:
        """Allt publicerat innehåll i ögonblicksbildens form och bilderna i det (T111, T383)."""
        return tolka_svaren(self.hamta_svaren())

    def _dokumenten(self, typ: str) -> list[Dokument]:
        """De publicerade dokumenten av typen i ögonblicksbildens form."""
        return [som_ogonblicksbild(typ, d) for d in self._publicerade(typ)]

    def _enskilt(self, typ: str) -> Dokument | None:
        """Det enskilda dokumentet har typens namn som id (contracts/innehallsmodell.md)."""
        dokumenten = self._publicerat_enskilt(typ)
        return som_ogonblicksbild(typ, dokumenten[0]) if dokumenten else None
