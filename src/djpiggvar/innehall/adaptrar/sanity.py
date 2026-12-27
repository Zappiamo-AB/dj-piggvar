"""Innehållskälla från Sanity: skyddslagret mot CMS:et (T110, research R17 och R18,
contracts/innehallsmodell.md, *Vad bygget hämtar*).

Källan hämtar med en GROQ-fråga per dokumenttyp från Sanitys CDN, bara publicerade dokument.
Ett dokument vars id börjar med `drafts.` är ett utkast och tas bort, också om svaret skulle
innehålla det. Dokumenten görs om till ögonblicksbildens form, och `Dokumentkalla` gör resten,
så att båda källorna har samma felregler. Bara `urllib` i standardbiblioteket (research R17).

Det som skiljer Sanitys form från ögonblicksbildens:

- `_id` är sidans id, och `_updatedAt` blir `uppdaterad`, datumet i Sverige.
- Rik text är block (Portable Text), som blir HTML. Sektionernas text blir ett stycke med hela
  textens HTML, som de andra rika texterna.
- En slug är `{current}`, en referens `{_ref}` och en bild `{asset: {_ref}, alt}`. Bildens
  `fil` är tills vidare tillgångens id, eftersom bilderna från Sanity kommer med T111.
- Poster i listor har `_key`, som inte hör till innehållet.
"""

import json
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from djpiggvar.innehall.adaptrar.dokumentkalla import Dokument, Dokumentkalla
from djpiggvar.innehall.adaptrar.portabel_text import som_html

API_VERSION = "v2025-02-19"
DATASET = "production"
UTKAST = "drafts."
TIDSGRANS_SEKUNDER = 30
SVERIGE = ZoneInfo("Europe/Stockholm")

Omvandling = Callable[[Any], Any]


def _datum_i_sverige(tidpunkt: str) -> str:
    """`_updatedAt`, som är en tidpunkt i UTC, som datum i Sverige."""
    return datetime.fromisoformat(tidpunkt).astimezone(SVERIGE).date().isoformat()


def _rik_text(varde: dict[str, Any]) -> dict[str, str]:
    """Ett språkfält med rik text, där varje språk är en lista av block, som HTML."""
    return {sprak: som_html(block) for sprak, block in varde.items() if isinstance(block, list)}


def _sektioner(sektioner: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Sektionerna med den svenska texten som HTML i ett stycke. Engelska visas inte än
    (FR-024), och stycket har ingen engelsk text."""
    return [
        {"rubrik": sektion.get("rubrik"), "stycken": _sektionens_stycken(sektion)}
        for sektion in sektioner
    ]


def _sektionens_stycken(sektion: dict[str, Any]) -> list[dict[str, str]]:
    """Ett stycke med textens HTML, eller inga stycken när texten saknas."""
    block = sektion.get("text", {}).get("sv", [])
    return [{"sv": som_html(block)}] if block else []


def _bild(bild: dict[str, Any]) -> dict[str, Any] | None:
    """Bilden med tillgångens id som `fil`. En bild utan tillgång är ingen bild."""
    if "asset" not in bild:
        return None
    return {"fil": bild["asset"]["_ref"], "alt": bild.get("alt")}


def _referenser(referenser: list[dict[str, str]]) -> list[str]:
    return [referens["_ref"] for referens in referenser]


def _slug(slug: dict[str, str]) -> str | None:
    return slug.get("current")


def _utan_nycklar(poster: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Posterna utan Sanitys fält, som `_key`."""
    return [_utan_systemfalt(post) for post in poster]


def _kunder(kunder: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{**kund, "logotyp": _bild(kund.get("logotyp", {}))} for kund in kunder]


def _utan_systemfalt(dokument: dict[str, Any]) -> dict[str, Any]:
    return {falt: varde for falt, varde in dokument.items() if not falt.startswith("_")}


SIDANS_FALT: Mapping[str, Omvandling] = {"bild": _bild, "sektioner": _sektioner}

OMVANDLINGAR: Mapping[str, Mapping[str, Omvandling]] = {
    "sida": SIDANS_FALT,
    "eventtyp": SIDANS_FALT,
    "omrade": {**SIDANS_FALT, "lokalt": _rik_text},
    "fraga": {"svar": _rik_text, "omraden": _referenser},
    "dj": {
        "slug": _slug,
        "foto": _bild,
        "presentation": _rik_text,
        "eventtyper": _referenser,
        "sociala_lankar": _utan_nycklar,
    },
    "tillval_text": {"foto": _bild},
    "installningar": {"sociala_lankar": _utan_nycklar},
    "bokningsvillkor": {"text": _rik_text},
    "fakta": {"kunder": _kunder},
}
"""Fälten som har en annan form i Sanity, per dokumenttyp, och hur de görs om."""


def som_ogonblicksbild(typ: str, dokument: dict[str, Any]) -> Dokument:
    """Sanity-dokumentet i ögonblicksbildens form."""
    data = _utan_systemfalt(dokument)
    for falt, omvandling in OMVANDLINGAR[typ].items():
        if falt in data:
            data[falt] = omvandling(data[falt])
    return {**data, "id": dokument["_id"], "uppdaterad": _datum_i_sverige(dokument["_updatedAt"])}


def _ar_publicerat(dokument: dict[str, Any]) -> bool:
    return not str(dokument["_id"]).startswith(UTKAST)


@dataclass(frozen=True)
class SanityKalla(Dokumentkalla):
    """Innehållet i Sanity-projektet `projekt_id`, datasetet `production`."""

    projekt_id: str

    def _fraga(self, groq: str) -> Any:
        parametrar = urllib.parse.urlencode({"query": groq, "perspective": "published"})
        adress = (
            f"https://{self.projekt_id}.apicdn.sanity.io/{API_VERSION}/data/query/{DATASET}"
            f"?{parametrar}"
        )
        with urllib.request.urlopen(adress, timeout=TIDSGRANS_SEKUNDER) as svar:
            return json.loads(svar.read())["result"]

    def _hamta(self, typ: str, villkor: str = "") -> list[Dokument]:
        """De publicerade dokumenten av typen i ögonblicksbildens form."""
        resultat = self._fraga(f'*[_type == "{typ}"{villkor}]')
        return [som_ogonblicksbild(typ, d) for d in resultat if _ar_publicerat(d)]

    def _dokumenten(self, typ: str) -> list[Dokument]:
        return self._hamta(typ)

    def _enskilt(self, typ: str) -> Dokument | None:
        """Det enskilda dokumentet har typens namn som id (contracts/innehallsmodell.md)."""
        dokumenten = self._hamta(typ, f' && _id == "{typ}"')
        return next((d for d in dokumenten if d["id"] == typ), None)
