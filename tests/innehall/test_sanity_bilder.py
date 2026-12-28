"""Bilderna i Sanity-dokumenten och innehållet som bygget hämtar (T111, T383 (a), US4-3,
research R20 *Ändring 2026-12-28*).

`sanitybilder(typ, dokument)` i `djpiggvar.innehall.adaptrar.sanity` ger bilderna i ett
Sanity-dokument, och `SanityKalla.hamta_innehallet()` allt publicerat innehåll i
ögonblicksbildens form med bilderna i det.

Kundernas logotyper i fakta (`templates/delar/fakta.html.j2`) visas hela, inte beskurna till
16:9 (huvudagentens beslut inom T111 och R20). Gränssnittet som testerna bestämmer:

- Logotypens bild har tillgångens id som namn, utan format (`<bild-id>`), eftersom den inte
  beskärs till något format.
- Logotypen i ögonblicksbildens form har tillgångens bredd och höjd i pixlar (`bredd`, `hojd`),
  så att mallen kan ge `<img>` logotypens proportioner.

Källan anropar `urllib.request.urlopen`, som testerna byter mot ett låtsat query-API, så inget
når Sanity.
"""

import importlib
import json
import re
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.innehall import SanityKalla

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "scripts"))

import ladda_testinnehall  # noqa: E402

DATA = ROT / "tests" / "data" / "innehall"
PROJEKT = "abc123xy"
UPPDATERAD = "2026-12-20T11:00:00Z"
LOGO_ID = "9f8e7d6c5b4a39281706f5e4d3c2b1a098765432"
LOGOTYP = f"image-{LOGO_ID}-2000x500-png"
LOGOTYPENS_ALT = {"sv": "Linköpings bryggeris logotyp"}
TYP_I_FRAGAN = re.compile(r"""_type\s*==\s*["'](\w+)["']""")
MODULEN = "djpiggvar.innehall.adaptrar.sanity"


def _sanity() -> Any:
    """Modulen läses in i testet, så att kravmatrisen kan samla testerna ändå."""
    return importlib.import_module(MODULEN)


def _kund(namn: str, logotyp: dict[str, Any]) -> dict[str, Any]:
    return {"_key": namn, "namn": namn, "logotyp": logotyp, "tillstand": True}


def _logotyp() -> dict[str, Any]:
    return {
        "_type": "image",
        "asset": {"_type": "reference", "_ref": LOGOTYP},
        "alt": LOGOTYPENS_ALT,
    }


def _fakta() -> dict[str, Any]:
    """Fakta med en kund med logotyp och en kund vars logotyp saknar tillgång."""
    utan_tillgang = {"_type": "image", "alt": LOGOTYPENS_ALT}
    kunder = [_kund("Linköpings bryggeri", _logotyp()), _kund("Utan bild", utan_tillgang)]
    return {"_id": "fakta", "_type": "fakta", "_updatedAt": UPPDATERAD, "kunder": kunder}


# --- Kundernas logotyper -------------------------------------------------------------------------


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_kundernas_logotyper_ar_bilder_som_visas_hela() -> None:
    """En logotyp utan tillgång är ingen bild."""
    bilderna = _sanity().sanitybilder("fakta", _fakta())

    assert [bild.namn for bild in bilderna] == [LOGO_ID]


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_logotypen_i_ogonblicksbildens_form_har_tillgangens_storlek() -> None:
    fakta = _sanity().som_ogonblicksbild("fakta", _fakta())

    assert fakta["kunder"][0]["logotyp"] == {
        "fil": LOGO_ID,
        "alt": LOGOTYPENS_ALT,
        "bredd": 2000,
        "hojd": 500,
    }


# --- Innehållet som bygget hämtar ----------------------------------------------------------------


@dataclass
class Svar:
    innehall: bytes

    def read(self) -> bytes:
        return self.innehall

    def __enter__(self) -> "Svar":
        return self

    def __exit__(self, *_: object) -> None:
        return None


@dataclass
class LatsadSanity:
    """Byter ut `urllib.request.urlopen` och svarar med dokumenten av typen i frågan."""

    dokument: list[dict[str, Any]]

    def __call__(self, forfragan: str | urllib.request.Request, **_: Any) -> Svar:
        adress = forfragan if isinstance(forfragan, str) else forfragan.full_url
        groq = urllib.parse.parse_qs(urllib.parse.urlsplit(adress).query)["query"][0]
        typer = set(TYP_I_FRAGAN.findall(groq))
        traffar = [d for d in self.dokument if d["_type"] in typer]
        return Svar(json.dumps({"query": groq, "result": traffar}).encode())


def _testinnehallet(*extra: dict[str, Any]) -> list[dict[str, Any]]:
    """Testinnehållet som testprojektet har det, utan fakta, och dokumenten i `extra`."""
    dokumenten = ladda_testinnehall.sanity_dokument(DATA)
    return [{**d, "_updatedAt": UPPDATERAD} for d in dokumenten] + list(extra)


def _hamta(monkeypatch: pytest.MonkeyPatch, dokumenten: list[dict[str, Any]]) -> Any:
    monkeypatch.setattr(urllib.request, "urlopen", LatsadSanity(dokumenten))
    return SanityKalla(projekt_id=PROJEKT).hamta_innehallet()


def test_hamtat_innehall_utan_fakta_har_ingen_fakta(monkeypatch: pytest.MonkeyPatch) -> None:
    """En enskild typ utan dokument utelämnas, som i ögonblicksbilden (T383 (a))."""
    hamtat = _hamta(monkeypatch, _testinnehallet())

    assert "fakta" not in hamtat.dokument
    assert "installningar" in hamtat.dokument


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_hamtat_innehall_har_kundernas_logotyper_bland_bilderna(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hamtat = _hamta(monkeypatch, _testinnehallet(_fakta()))

    assert LOGO_ID in {bild.namn for bild in hamtat.bilder}
