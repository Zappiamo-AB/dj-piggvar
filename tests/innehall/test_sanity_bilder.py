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

Sektionernas bilder visas i 16:9 med redaktörens beskärning och hotspot (T384). SVG stoppar
bygget i alla bildfält, och en logotyp är PNG eller WebP (T388). En logotyp utan bild stoppar
bygget (T352). Felen prövas som i bygget: innehållet hämtas, sparas och läses (ägarens beslut
2026-12-29, contracts/innehallsmodell.md, *Bild* och *fakta*).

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

from djpiggvar.innehall import (
    FelIInnehall,
    SanityKalla,
    las_ogonblicksbild,
    spara_ogonblicksbild,
)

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


# --- Sektionernas bilder (T384) ------------------------------------------------------------------

SEKTIONSBILD_ID = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"
SEKTIONSBILD = f"image-{SEKTIONSBILD_ID}-2400x1600-jpg"
SEKTIONSBILDENS_ALT = {"sv": "Dansgolvet på en sommarfest, med ljusslingor i taket"}
UTSNITTET = {
    "crop": {"_type": "sanity.imageCrop", "top": 0.125, "bottom": 0.125, "left": 0, "right": 0},
    "hotspot": {"_type": "sanity.imageHotspot", "x": 0.3, "y": 0.6, "height": 0.2, "width": 0.2},
}
TYPER_MED_SEKTIONER = ["sida", "eventtyp", "omrade"]


def _bildfalt(tillgang: str, **extra: Any) -> dict[str, Any]:
    asset = {"_type": "reference", "_ref": tillgang}
    return {"_type": "image", "asset": asset, "alt": SEKTIONSBILDENS_ALT, **extra}


def _sektion(bild: dict[str, Any]) -> dict[str, Any]:
    return {"_key": "s1", "_type": "sektion", "rubrik": {"sv": "Så spelar vi"}, "bild": bild}


def _med_sektionsbild(typ: str, bild: dict[str, Any]) -> dict[str, Any]:
    return {"_id": "x", "_type": typ, "_updatedAt": UPPDATERAD, "sektioner": [_sektion(bild)]}


def _sektionens_bild(typ: str, dokument: dict[str, Any]) -> Any:
    """Bilden i dokumentets enda sektion, i ögonblicksbildens form."""
    (sektion,) = _sanity().som_ogonblicksbild(typ, dokument)["sektioner"]
    return sektion.get("bild")


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize("typ", TYPER_MED_SEKTIONER)
def test_us4_s3_sektionens_bild_foljer_med_i_16_9(typ: str) -> None:
    dokument = _med_sektionsbild(typ, _bildfalt(SEKTIONSBILD))

    assert _sektionens_bild(typ, dokument) == {
        "fil": f"{SEKTIONSBILD_ID}-16x9",
        "alt": SEKTIONSBILDENS_ALT,
    }


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize("typ", TYPER_MED_SEKTIONER)
def test_us4_s3_sektionens_bild_hamtas_med_beskarning_och_hotspot(typ: str) -> None:
    """Bilden som hämtas har samma namn som sidan visar, med redaktörens utsnitt."""
    dokument = _med_sektionsbild(typ, _bildfalt(SEKTIONSBILD, **UTSNITTET))

    bilderna = _sanity().sanitybilder(typ, dokument)

    assert len(bilderna) == 1, "sektionens bild hämtas inte"
    bilden = bilderna[0]
    assert bilden.bildformat == (16, 9)
    assert bilden.ar_beskuren()
    assert bilden.fokus is not None
    assert _sektionens_bild(typ, dokument)["fil"] == bilden.namn


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_en_sektionsbild_utan_tillgang_ar_ingen_bild() -> None:
    dokument = _med_sektionsbild("sida", {"_type": "image", "alt": SEKTIONSBILDENS_ALT})

    assert _sektionens_bild("sida", dokument) is None
    assert _sanity().sanitybilder("sida", dokument) == []


# --- Bilder som stoppar bygget (T352, T388) ------------------------------------------------------

SVG = f"image-{SEKTIONSBILD_ID}-2400x1600-svg"
KUNDEN = "Exempel AB"


def _hamta_spara_och_las(
    monkeypatch: pytest.MonkeyPatch, katalog: Path, dokumenten: list[dict[str, Any]]
) -> None:
    """Innehållet hämtas, sparas och läses som i bygget från Sanity."""
    spara_ogonblicksbild(katalog, _hamta(monkeypatch, dokumenten).dokument)
    kalla = las_ogonblicksbild(katalog)
    for las in (kalla.sidor, kalla.eventtyper, kalla.omraden, kalla.djar, kalla.fakta):
        las()
    kalla.tillvalstexter()


def _felet_i_bygget(
    monkeypatch: pytest.MonkeyPatch, katalog: Path, dokumenten: list[dict[str, Any]]
) -> str:
    with pytest.raises(FelIInnehall) as felet:
        _hamta_spara_och_las(monkeypatch, katalog, dokumenten)
    return str(felet.value)


def _testinnehallet_med(id_: str, **andring: Any) -> list[dict[str, Any]]:
    """Testinnehållet där dokumentet `id_` har fälten i `andring`."""
    return [{**d, **andring} if d["_id"] == id_ else d for d in _testinnehallet()]


def _fakta_med_logotyp(logotyp: dict[str, Any]) -> dict[str, Any]:
    return {**_fakta(), "kunder": [_kund(KUNDEN, logotyp)]}


@dataclass(frozen=True)
class Bildfaltet:
    """Ett bildfält i dokumentet `id_`, och början på felet när bilden är en SVG."""

    id_: str
    falt: str
    borjan: str


BILDFALTEN = {
    "sida": Bildfaltet("start", "bild", "Sidan 'start': Bild"),
    "eventtyp": Bildfaltet("brollop", "bild", "Eventtypen 'brollop': Bild"),
    "omrade": Bildfaltet("goteborgsregionen", "bild", "Området 'goteborgsregionen': Bild"),
    "dj": Bildfaltet("dj-stig", "foto", "DJ:n 'DJ Stig': Foto"),
    "tillval_text": Bildfaltet("tillval_text-toppar", "foto", "Tillvalstexten 'toppar': Foto"),
}


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize("bildfaltet", BILDFALTEN.values(), ids=BILDFALTEN.keys())
def test_us4_s5_svg_i_ett_bildfalt_stoppar_bygget(
    bildfaltet: Bildfaltet, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    dokumenten = _testinnehallet_med(bildfaltet.id_, **{bildfaltet.falt: _bildfalt(SVG)})

    felet = _felet_i_bygget(monkeypatch, tmp_path, dokumenten)

    assert felet.startswith(bildfaltet.borjan)
    assert "SVG" in felet


SVG_FELET = "Foto får inte vara SVG. Använd JPEG, PNG eller WebP."
SLUGEN = {"_type": "slug", "current": "stig"}
DJ_UTAN_NAMN = {
    "namn_saknas": ({"slug": SLUGEN}, "DJ:n med slug 'stig'"),
    "namn_tomt": ({"namn": "  ", "slug": SLUGEN}, "DJ:n med slug 'stig'"),
    "slug_saknas": ({}, "En DJ utan namn och slug"),
    "slug_utan_current": ({"slug": {"_type": "slug"}}, "En DJ utan namn och slug"),
    "slug_tom": ({"slug": {"_type": "slug", "current": "  "}}, "En DJ utan namn och slug"),
}
"""DJ:ns namn och slug i Sanity (de som finns), och hur DJ:n anges i felet (T404)."""


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize(("falten", "djn"), DJ_UTAN_NAMN.values(), ids=DJ_UTAN_NAMN.keys())
def test_us4_s5_svg_hos_en_dj_utan_namn_anges_med_djns_slug(
    falten: dict[str, Any], djn: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    dj = {"_id": "dj-ny", "_type": "dj", "_updatedAt": UPPDATERAD, "foto": _bildfalt(SVG)}

    felet = _felet_i_bygget(monkeypatch, tmp_path, _testinnehallet({**dj, **falten}))

    assert felet == f"{djn}: {SVG_FELET}"


TILLVAL_UTAN_ID = {
    "beskrivning": (
        {"beskrivning": {"sv": "Två toppar på stativ"}},
        "Tillvalstexten som börjar 'Två toppar på stativ'",
    ),
    "utan_beskrivning": ({}, "En tillvalstext utan id och beskrivning"),
}
"""Fälten i Sanity för en tillvalstext utan `tillval_id`, och hur den anges i felet (T407)."""


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize(("falten", "texten"), TILLVAL_UTAN_ID.values(), ids=TILLVAL_UTAN_ID.keys())
def test_us4_s5_svg_hos_en_tillvalstext_utan_id_anges_med_beskrivningen(
    falten: dict[str, Any], texten: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    text = {"_id": "t-ny", "_type": "tillval_text", "_updatedAt": UPPDATERAD}
    med_svg = {**text, "foto": _bildfalt(SVG), **falten}

    felet = _felet_i_bygget(monkeypatch, tmp_path, _testinnehallet(med_svg))

    assert felet == f"{texten}: {SVG_FELET}"


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_svg_i_en_sektionsbild_stoppar_bygget(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    dokumenten = _testinnehallet_med("om-oss", sektioner=[_sektion(_bildfalt(SVG))])

    felet = _felet_i_bygget(monkeypatch, tmp_path, dokumenten)

    assert felet.startswith("Sidan 'om-oss': ")
    assert "SVG" in felet


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize("andelse", ["svg", "jpg"])
def test_us4_s5_en_logotyp_som_inte_ar_png_eller_webp_stoppar_bygget(
    andelse: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    logotyp = _bildfalt(f"image-{LOGO_ID}-2000x500-{andelse}")
    dokumenten = _testinnehallet(_fakta_med_logotyp(logotyp))

    felet = _felet_i_bygget(monkeypatch, tmp_path, dokumenten)

    assert felet.startswith(f"Kunden '{KUNDEN}': Logotyp")


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_en_logotyp_utan_bild_stoppar_bygget(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    logotyp = {"_type": "image", "alt": LOGOTYPENS_ALT}
    dokumenten = _testinnehallet(_fakta_med_logotyp(logotyp))

    felet = _felet_i_bygget(monkeypatch, tmp_path, dokumenten)

    assert felet == f"Kunden '{KUNDEN}': Logotyp saknas."
