"""Sanity-källan med uppspelade API-svar (T101, T110, FR-029, contracts/innehallsmodell.md).

Källan hämtar med en GROQ-fråga per dokumenttyp via
`https://<projekt>.api.sanity.io/v<datum>/data/query/production`, API:t direkt och inte CDN:et
`apicdn`, så att ett bygge direkt efter en publicering inte får ett gammalt svar (R19, ändring
2026-12-28). Bara publicerade dokument (utan `drafts.`-prefix), och svaret görs om till
domänens värdeobjekt. Fält som saknas eller är fel ger `FelIInnehall` med dokumentets namn
och fältets svenska etikett.

Svaren är hela dokument som de ligger i Sanity, så källan gör om dem i Python. Dokumenten tas
fram ur ögonblicksbilden med `scripts/ladda_testinnehall.py` (T375), som är det format testprojektet
får, och Sanity sätter `_updatedAt`. Datumet blir `uppdaterad` (contracts/innehallsmodell.md).
I testerna av utkast svarar det låtsade nätet också med utkast, som ett svar med en token kan
innehålla, och källan ska ändå bara ge publicerade dokument. Källan anropar
`urllib.request.urlopen`, som testerna byter mot det låtsade nätet, så inget når Sanity.
"""

import html
import json
import re
import sys
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.innehall import (
    FelIInnehall,
    InnehallsKalla,
    SanityKalla,
    Text,
    las_ogonblicksbild,
    las_svaren,
)

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "scripts"))

import ladda_testinnehall  # noqa: E402

DATA = ROT / "tests" / "data" / "innehall"
PROJEKT = "abc123xy"
QUERY = re.compile(r"/v\d{4}-\d{2}-\d{2}/data/query/production")
TYP_I_FRAGAN = re.compile(r"""_type\s*==\s*["'](\w+)["']""")
ETT_DOKUMENT = re.compile(r"\[0\]")

UPPDATERAD = "2026-12-20T11:00:00Z"
TILLVALENS_UPPDATERAD = "2026-12-24T11:00:00Z"
"""`_updatedAt` i svaren, mitt på dagen så att datumet är detsamma i UTC och i Sverige."""

DOKUMENTTYPER = {
    "sida",
    "eventtyp",
    "omrade",
    "fraga",
    "dj",
    "tillval_text",
    "installningar",
    "bokningsvillkor",
    "fakta",
}
SAKNAS = object()
"""Värdet för ett fält som tas bort ur dokumentet."""

BILD_UTAN_ALT = {
    "_type": "image",
    "asset": {"_type": "reference", "_ref": "image-a1-2400x1600-jpg"},
}
ALT = "DJ Stig bakom DJ-bordet en sommarkväll med ljusslingor i taket"


@dataclass
class Svar:
    innehall: bytes

    def getcode(self) -> int:
        return 200

    def read(self) -> bytes:
        return self.innehall

    def __enter__(self) -> "Svar":
        return self

    def __exit__(self, *_: object) -> None:
        return None


def _adress(forfragan: str | urllib.request.Request) -> str:
    return forfragan if isinstance(forfragan, str) else forfragan.full_url


def _groq(forfragan: str | urllib.request.Request) -> str:
    """Frågan i adressen (GET) eller i kroppen (POST)."""
    if isinstance(forfragan, urllib.request.Request) and isinstance(forfragan.data, bytes):
        return str(json.loads(forfragan.data)["query"])
    return urllib.parse.parse_qs(urllib.parse.urlsplit(_adress(forfragan)).query)["query"][0]


@dataclass
class LatsadSanity:
    """Byter ut `urllib.request.urlopen` och svarar som Sanitys query-API med `dokument`.
    Frågan nämner typen som `_type == "<typ>"`. En fråga med `[0]` får det första dokumentet
    av typen, eller `null`, och andra frågor en lista."""

    dokument: list[dict[str, Any]]
    adresser: list[str] = field(default_factory=list)
    fragor: list[str] = field(default_factory=list)

    def __call__(self, forfragan: str | urllib.request.Request, **_: Any) -> Svar:
        self.adresser.append(_adress(forfragan))
        groq = _groq(forfragan)
        self.fragor.append(groq)
        return Svar(json.dumps({"query": groq, "result": self._resultat(groq), "ms": 1}).encode())

    def _resultat(self, groq: str) -> Any:
        typer = set(TYP_I_FRAGAN.findall(groq))
        traffar = [d for d in self.dokument if d["_type"] in typer]
        if ETT_DOKUMENT.search(groq):
            return traffar[0] if traffar else None
        return traffar


def _med_datum(dokument: dict[str, Any]) -> dict[str, Any]:
    datum = TILLVALENS_UPPDATERAD if dokument["_type"] == "tillval_text" else UPPDATERAD
    return {**dokument, "_updatedAt": datum}


def _publicerade() -> list[dict[str, Any]]:
    """Testinnehållet som testprojektet har det, med `_updatedAt` från Sanity."""
    return [_med_datum(dokument) for dokument in ladda_testinnehall.sanity_dokument(DATA)]


@pytest.fixture
def natet(monkeypatch: pytest.MonkeyPatch) -> LatsadSanity:
    latsad = LatsadSanity(_publicerade())
    monkeypatch.setattr(urllib.request, "urlopen", latsad)
    return latsad


def _kalla() -> SanityKalla:
    return SanityKalla(projekt_id=PROJEKT)


def _dokumentet(natet: LatsadSanity, id_: str) -> dict[str, Any]:
    return next(dokument for dokument in natet.dokument if dokument["_id"] == id_)


def _andra(natet: LatsadSanity, id_: str, falt: str, varde: object) -> None:
    """Sätter fältet i dokumentet, eller tar bort det när värdet är `SAKNAS`."""
    dokument = _dokumentet(natet, id_)
    dokument.pop(falt, None)
    if varde is not SAKNAS:
        dokument[falt] = varde


def _utkast(natet: LatsadSanity, id_: str, **andring: Any) -> None:
    """Lägger till ett utkast av dokumentet med fälten i `andring` ändrade."""
    natet.dokument.append({**_dokumentet(natet, id_), **andring, "_id": f"drafts.{id_}"})


def _las_allt(kalla: InnehallsKalla) -> None:
    kalla.sidor()
    kalla.eventtyper()
    kalla.omraden()
    kalla.fragor()
    kalla.djar()
    kalla.tillvalstexter()
    kalla.installningar()
    kalla.bokningsvillkor()
    kalla.fakta()


def _snapshot(filnamn: str) -> Any:
    return json.loads((DATA / f"{filnamn}.json").read_text(encoding="utf-8"))


# --- Frågorna --------------------------------------------------------------------------------


def test_kallan_fragar_testprojektets_api_och_datasetet_production(natet: LatsadSanity) -> None:
    _las_allt(_kalla())

    assert natet.adresser
    for adress in map(urllib.parse.urlsplit, natet.adresser):
        assert adress.scheme == "https"
        assert adress.hostname == f"{PROJEKT}.api.sanity.io"
        assert QUERY.fullmatch(adress.path), adress.path


def test_varje_fraga_galler_en_dokumenttyp(natet: LatsadSanity) -> None:
    _las_allt(_kalla())

    assert [groq for groq in natet.fragor if len(set(TYP_I_FRAGAN.findall(groq))) != 1] == []


def test_kallan_fragar_efter_varje_dokumenttyp(natet: LatsadSanity) -> None:
    _las_allt(_kalla())

    fragade = {typ for groq in natet.fragor for typ in TYP_I_FRAGAN.findall(groq)}

    assert fragade == DOKUMENTTYPER


# --- Bara publicerade dokument ---------------------------------------------------------------


@pytest.mark.scenario("001", "us4_s2")
def test_us4_s2_ett_utkast_av_en_ny_dj_blir_inte_innehall(natet: LatsadSanity) -> None:
    _utkast(natet, "dj-stig", namn="Ture Utkast", slug={"_type": "slug", "current": "ture"})

    assert [dj.slug for dj in _kalla().djar()] == ["stig"]


@pytest.mark.scenario("001", "us4_s2")
def test_us4_s2_ett_utkast_av_en_publicerad_sida_andrar_inte_sidan(natet: LatsadSanity) -> None:
    publicerad = _dokumentet(natet, "start")["rubrik"]["sv"]
    _utkast(natet, "start", rubrik={"sv": "Rubrik som bara finns i utkastet"})

    assert _kalla().sidor()["start"].rubrik.sv == publicerad


# --- Mappningen ------------------------------------------------------------------------------


def test_sidans_falt_och_datum_lases(natet: LatsadSanity) -> None:
    start = next(sida for sida in _snapshot("sida") if sida["id"] == "start")

    sida = _kalla().sidor()["start"]

    assert sida.titel.sv == start["titel"]["sv"]
    assert sida.beskrivning.sv == start["beskrivning"]["sv"]
    assert sida.uppdaterad == date(2026, 12, 20)


def test_eventtypernas_och_omradenas_id_lases(natet: LatsadSanity) -> None:
    kalla = _kalla()

    assert set(kalla.eventtyper()) == {e["id"] for e in _snapshot("eventtyp")}
    assert set(kalla.omraden()) == {"linkoping-och-ostergotland", "goteborgsregionen"}


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_djns_slug_eventtyper_och_datum_lases(natet: LatsadSanity) -> None:
    (stig,) = _snapshot("dj")

    (dj,) = _kalla().djar()

    assert dj.namn == "DJ Stig"
    assert dj.slug == "stig"
    assert dj.eventtyper == tuple(stig["eventtyper"])
    assert dj.uppdaterad == date(2026, 12, 20)


def test_tillvalstextens_datum_ar_sanitys_andringsdatum(natet: LatsadSanity) -> None:
    """T355: `tillval_text` dateras med `_updatedAt` (contracts/innehallsmodell.md)."""
    toppar = _kalla().tillvalstexter()["toppar"]

    assert toppar.beskrivning.sv == "Toppar, högtalarna som ger ljudet i lokalen."
    assert toppar.uppdaterad == date(2026, 12, 24)


def test_fragorna_sorteras_efter_ordning_och_far_sina_omraden(natet: LatsadSanity) -> None:
    fragor = _kalla().fragor()

    assert [fraga.ordning for fraga in fragor] == sorted(f["ordning"] for f in _snapshot("fraga"))
    assert [fraga.omraden for fraga in fragor if fraga.omraden] == [
        ("linkoping-och-ostergotland", "goteborgsregionen")
    ]


def test_bokningsvillkoren_och_installningarna_lases(natet: LatsadSanity) -> None:
    kalla = _kalla()

    villkor = kalla.bokningsvillkor()

    assert villkor.galler_fran == date(2026, 12, 23)
    assert villkor.uppdaterad == date(2026, 12, 20)
    assert kalla.installningar().sociala_lankar == ()


def test_utan_fakta_ar_faktan_none(natet: LatsadSanity) -> None:
    assert _kalla().fakta() is None


def test_faktan_och_dess_datum_lases(natet: LatsadSanity) -> None:
    """T355: `fakta` dateras med `_updatedAt`. Ett enskilt dokument med typens namn som id."""
    siffra = {"_key": "s1", "varde": "120", "etikett": {"sv": "bröllop sedan 2015"}}
    natet.dokument.append(
        {"_id": "fakta", "_type": "fakta", "_updatedAt": UPPDATERAD, "siffror": [siffra]}
    )

    fakta = _kalla().fakta()

    assert fakta is not None
    assert [(s.varde, s.etikett.sv) for s in fakta.siffror] == [("120", "bröllop sedan 2015")]
    assert fakta.uppdaterad == date(2026, 12, 20)


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_djns_foto_med_alternativtext_lases(natet: LatsadSanity) -> None:
    _andra(natet, "dj-stig", "foto", {**BILD_UTAN_ALT, "alt": {"sv": ALT}})

    (dj,) = _kalla().djar()

    assert dj.foto is not None
    assert dj.foto.alt.sv == ALT


def _startsidans_bild(kalla: InnehallsKalla) -> object:
    return kalla.sidor()["start"].bild


def _stigs_foto(kalla: InnehallsKalla) -> object:
    (dj,) = kalla.djar()
    return dj.foto


BILD_UTAN_TILLGANG = [
    pytest.param("start", "bild", _startsidans_bild, id="sidans_bild"),
    pytest.param("dj-stig", "foto", _stigs_foto, id="djns_foto"),
]


@pytest.mark.parametrize(("id_", "falt", "bilden"), BILD_UTAN_TILLGANG)
def test_en_bild_utan_tillgang_ar_ingen_bild(
    natet: LatsadSanity, id_: str, falt: str, bilden: Any
) -> None:
    """En bild är `{asset: {_ref}, alt}`. Bilden och fotot är valfria, och en bild där
    redigeraren har tagit bort filen men lämnat alternativtexten är ingen bild."""
    _andra(natet, id_, falt, {"_type": "image", "alt": {"sv": ALT}})

    assert bilden(_kalla()) is None


def test_faktans_kunder_lases(natet: LatsadSanity) -> None:
    """`kunder` är en lista av `{namn, logotyp, tillstand}` (contracts/innehallsmodell.md)."""
    kund = {
        "_key": "k1",
        "namn": "Linköpings bryggeri",
        "logotyp": {
            "_type": "image",
            "asset": {"_type": "reference", "_ref": "image-a1-2000x500-png"},
            "alt": {"sv": "Linköpings bryggeris logotyp"},
        },
        "tillstand": True,
    }
    natet.dokument.append(
        {"_id": "fakta", "_type": "fakta", "_updatedAt": UPPDATERAD, "kunder": [kund]}
    )

    fakta = _kalla().fakta()

    assert fakta is not None
    assert [(k.namn, k.logotyp.alt.sv, k.tillstand) for k in fakta.kunder] == [
        ("Linköpings bryggeri", "Linköpings bryggeris logotyp", True)
    ]


ENSKILDA_SOM_SAKNAS = [
    pytest.param("installningar", "Inställningarna", id="installningar"),
    pytest.param("bokningsvillkor", "Bokningsvillkoren", id="bokningsvillkor"),
]


@pytest.mark.parametrize(("id_", "dokumentets_namn"), ENSKILDA_SOM_SAKNAS)
def test_ett_enskilt_dokument_som_saknas_ger_fel_med_dokumentets_namn(
    natet: LatsadSanity, id_: str, dokumentets_namn: str
) -> None:
    natet.dokument.remove(_dokumentet(natet, id_))

    with pytest.raises(FelIInnehall, match=dokumentets_namn):
        _las_allt(_kalla())


# --- Fel i innehållet (FR-029) ---------------------------------------------------------------


@dataclass(frozen=True)
class Fel:
    """Ändringen i dokumentet `id_` och mönstret som felet ska matcha."""

    id_: str
    falt: str
    varde: object
    felet: str


FEL_I_INNEHALLET = [
    pytest.param(Fel("start", "titel", SAKNAS, r"start.*Titel"), id="sidans_titel_saknas"),
    pytest.param(
        Fel("start", "beskrivning", {"sv": "För kort."}, r"start.*Beskrivning"), id="kort"
    ),
    pytest.param(Fel("brollop", "kort_text", SAKNAS, r"brollop.*Kort text"), id="kort_text"),
    pytest.param(Fel("dj-stig", "slug", SAKNAS, r"DJ Stig.*Slug"), id="slug_saknas"),
    pytest.param(
        Fel("dj-stig", "kort_presentation", {"sv": "x" * 156}, r"DJ Stig.*Kort presentation"),
        id="kort_presentation_for_lang",
    ),
    pytest.param(Fel("dj-stig", "foto", BILD_UTAN_ALT, r"DJ Stig.*Alternativtext"), id="alt"),
    pytest.param(
        Fel("tillval_text-toppar", "beskrivning", SAKNAS, r"toppar.*Beskrivning"), id="tillval"
    ),
    pytest.param(
        Fel("bokningsvillkor", "galler_fran", SAKNAS, r"Bokningsvillkoren.*Gäller från"),
        id="datum",
    ),
]


@pytest.mark.parametrize("fel", FEL_I_INNEHALLET)
def test_fel_i_innehallet_ger_fel_med_dokumentet_och_etiketten(
    natet: LatsadSanity, fel: Fel
) -> None:
    _andra(natet, fel.id_, fel.falt, fel.varde)

    with pytest.raises(FelIInnehall, match=fel.felet):
        _las_allt(_kalla())


def test_fraga_utan_svar_ger_fel_med_etiketten(natet: LatsadSanity) -> None:
    fraga = next(d for d in natet.dokument if d["_type"] == "fraga")
    _andra(natet, fraga["_id"], "svar", SAKNAS)

    with pytest.raises(FelIInnehall, match="Svar"):
        _las_allt(_kalla())


# --- En DJ utan namn (T404) och dokument utan ordning (T405) --------------------------------
# I Sanity är slug ett objekt med `current`, och ett fält som redigeraren har tömt saknas.


@dataclass(frozen=True)
class Andring:
    """Fälten som ändras i dokumentet `id_`, och hela felet som bygget ger."""

    id_: str
    falten: dict[str, object]
    felet: str


TOM_SLUG = {"_type": "slug"}
SLUG_MED_BLANKSTEG = {"_type": "slug", "current": "  "}
DJ_MED_SLUG = "DJ:n med slug 'stig': Namn saknas."
DJ_UTAN_SLUG = "En DJ utan namn och slug: Namn saknas."
UTAN_NAMN_ELLER_ORDNING = {
    "namn_saknas": Andring("dj-stig", {"namn": SAKNAS}, DJ_MED_SLUG),
    "namn_tomt": Andring("dj-stig", {"namn": "  "}, DJ_MED_SLUG),
    "slug_saknas": Andring("dj-stig", {"namn": SAKNAS, "slug": SAKNAS}, DJ_UTAN_SLUG),
    "slug_utan_current": Andring("dj-stig", {"namn": SAKNAS, "slug": TOM_SLUG}, DJ_UTAN_SLUG),
    "slug_tom": Andring("dj-stig", {"namn": SAKNAS, "slug": SLUG_MED_BLANKSTEG}, DJ_UTAN_SLUG),
    "djns_ordning": Andring("dj-stig", {"ordning": SAKNAS}, "DJ:n 'DJ Stig': Ordning saknas."),
    "fragans_ordning": Andring(
        "fraga-1",
        {"fraga": {"sv": "Vad ingår i priset?"}, "ordning": SAKNAS},
        "Frågan 'Vad ingår i priset?': Ordning saknas.",
    ),
    "fragans_text_och_ordning": Andring(
        "fraga-1",
        {"fraga": SAKNAS, "ordning": SAKNAS},
        "En fråga utan text och ordning: Ordning saknas.",
    ),
}


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize(
    "andring", UTAN_NAMN_ELLER_ORDNING.values(), ids=UTAN_NAMN_ELLER_ORDNING.keys()
)
def test_us4_s5_utan_namn_eller_ordning_ger_sanity_ett_fel_som_gar_att_forsta(
    natet: LatsadSanity, andring: Andring
) -> None:
    for falt, varde in andring.falten.items():
        _andra(natet, andring.id_, falt, varde)

    with pytest.raises(FelIInnehall) as felet:
        _las_allt(_kalla())

    assert str(felet.value) == andring.felet


# --- Rik text i sektionerna (contracts/innehallsmodell.md, *Begränsad rik text*) ------------
# Sektionens text är begränsad rik text, och fetstil, länkar och punktlistor ska komma med till
# sajten, i samma HTML som de andra rika texterna.


def _spann(nyckel: str, text: str, markeringar: list[str] | None = None) -> dict[str, Any]:
    return {"_type": "span", "_key": nyckel, "text": text, "marks": markeringar or []}


def _listpunkt(nyckel: str, text: str) -> dict[str, Any]:
    return {
        "_type": "block",
        "_key": nyckel,
        "style": "normal",
        "listItem": "bullet",
        "level": 1,
        "markDefs": [],
        "children": [_spann(f"{nyckel}s", text)],
    }


STYCKE_MED_FETSTIL_OCH_LANK = {
    "_type": "block",
    "_key": "b1",
    "style": "normal",
    "markDefs": [{"_type": "link", "_key": "l1", "href": "/pris-och-boka/"}],
    "children": [
        _spann("s1", "Vi spelar "),
        _spann("s2", "hela kvällen", ["strong"]),
        _spann("s3", ". Se priset på "),
        _spann("s4", "Pris och boka", ["l1"]),
        _spann("s5", "."),
    ],
}
SEKTION_MED_RIK_TEXT = {
    "_key": "k1",
    "_type": "sektion",
    "rubrik": {"sv": "Så spelar vi"},
    "text": {
        "sv": [
            STYCKE_MED_FETSTIL_OCH_LANK,
            _listpunkt("b2", "Bröllop"),
            _listpunkt("b3", "Företagsfest"),
        ]
    },
}
MARKERINGAR_I_SEKTIONEN = [
    pytest.param("<strong>hela kvällen</strong>", id="fetstil"),
    pytest.param('<a href="/pris-och-boka/">Pris och boka</a>', id="lank"),
    pytest.param("<ul><li>Bröllop</li><li>Företagsfest</li></ul>", id="punktlista"),
]


def _sektionens_html(kalla: InnehallsKalla) -> str:
    (sektion,) = kalla.sidor()["start"].sektioner
    return "".join(stycke.sv for stycke in sektion.stycken)


@pytest.mark.parametrize("markering", MARKERINGAR_I_SEKTIONEN)
def test_fetstil_lankar_och_punktlistor_i_en_sektion_kommer_med(
    natet: LatsadSanity, markering: str
) -> None:
    _andra(natet, "start", "sektioner", [SEKTION_MED_RIK_TEXT])

    assert markering in _sektionens_html(_kalla())


# --- Språkfält med bara engelska (contracts/innehallsmodell.md, *Språkfält*) ----------------
# Svenska är obligatoriskt och engelska valfritt, och engelska visas inte än (FR-024). Ett
# valfritt fält med bara engelska tolkas därför som tomt. Ett obligatoriskt fält med bara
# engelska ger `FelIInnehall` med dokumentets namn och fältets etikett, inte ett `KeyError`.

ENGELSK_TEXT = {"en": "Weddings and parties all over Sweden."}
ENGELSK_RIK_TEXT = {
    "en": [
        {
            "_type": "block",
            "_key": "e1",
            "style": "normal",
            "markDefs": [],
            "children": [_spann("e1s", "We have played at many venues in the area.")],
        }
    ]
}


def _startsidans_ingress(kalla: InnehallsKalla) -> Text | None:
    ingress: Text | None = kalla.sidor()["start"].ingress
    return ingress


def _linkopings_lokala_text(kalla: InnehallsKalla) -> Text | None:
    lokalt: Text | None = kalla.omraden()["linkoping-och-ostergotland"].lokalt
    return lokalt


def _ar_tomt(text: Text | None) -> bool:
    """Sant om fältet saknas eller inte har någon svensk text."""
    return text is None or not text.sv


@dataclass(frozen=True)
class ValfrittFalt:
    """Ändringen i dokumentet `id_` och funktionen som läser fältet ur källan."""

    id_: str
    falt: str
    varde: object
    las: Callable[[InnehallsKalla], Text | None]


VALFRIA_MED_BARA_ENGELSKA = [
    pytest.param(
        ValfrittFalt("start", "ingress", ENGELSK_TEXT, _startsidans_ingress),
        id="sidans_ingress",
    ),
    pytest.param(
        ValfrittFalt(
            "linkoping-och-ostergotland", "lokalt", ENGELSK_RIK_TEXT, _linkopings_lokala_text
        ),
        id="omradets_lokala_text",
    ),
]


@pytest.mark.parametrize("faltet", VALFRIA_MED_BARA_ENGELSKA)
def test_ett_valfritt_sprakfalt_med_bara_engelska_tolkas_som_tomt(
    natet: LatsadSanity, faltet: ValfrittFalt
) -> None:
    _andra(natet, faltet.id_, faltet.falt, faltet.varde)

    assert _ar_tomt(faltet.las(_kalla()))


KRAVDA_MED_BARA_ENGELSKA = [
    pytest.param(Fel("start", "titel", ENGELSK_TEXT, r"start.*Titel"), id="sidans_titel"),
    pytest.param(Fel("brollop", "kort_text", ENGELSK_TEXT, r"brollop.*Kort text"), id="kort_text"),
    pytest.param(
        Fel("dj-stig", "presentation", ENGELSK_RIK_TEXT, r"DJ Stig.*Presentation"),
        id="djns_presentation",
    ),
]


@pytest.mark.parametrize("fel", KRAVDA_MED_BARA_ENGELSKA)
def test_ett_obligatoriskt_sprakfalt_med_bara_engelska_ger_fel_med_dokumentet_och_etiketten(
    natet: LatsadSanity, fel: Fel
) -> None:
    _andra(natet, fel.id_, fel.falt, fel.varde)

    with pytest.raises(FelIInnehall, match=fel.felet):
        _las_allt(_kalla())


# --- Blanksteg runt texten (T374, contracts/innehallsmodell.md, *Gemensamt*) ----------------


def _startsidan(kalla: InnehallsKalla) -> object:
    return kalla.sidor()["start"]


def _brollop(kalla: InnehallsKalla) -> object:
    return kalla.eventtyper()["brollop"]


def _topparna(kalla: InnehallsKalla) -> object:
    return kalla.tillvalstexter()["toppar"]


def _stig(kalla: InnehallsKalla) -> object:
    (dj,) = kalla.djar()
    return dj


BLANKSTEG_RUNT = [
    pytest.param("start", "beskrivning", _startsidan, id="sidans_beskrivning"),
    pytest.param("start", "titel", _startsidan, id="sidans_titel"),
    pytest.param("brollop", "kort_text", _brollop, id="eventtypens_kort_text"),
    pytest.param("dj-stig", "kort_presentation", _stig, id="djns_kort_presentation"),
    pytest.param("tillval_text-toppar", "beskrivning", _topparna, id="tillvalets_beskrivning"),
]


@pytest.mark.parametrize(("id_", "falt", "dokumentet"), BLANKSTEG_RUNT)
def test_texten_publiceras_utan_blanksteg_runt(
    natet: LatsadSanity, id_: str, falt: str, dokumentet: Any
) -> None:
    texten = _dokumentet(natet, id_)[falt]["sv"]
    _andra(natet, id_, falt, {"sv": f"  \n{texten}\n "})

    publicerad = getattr(dokumentet(_kalla()), falt)

    assert publicerad.sv == texten


# --- Samma innehåll som ögonblicksbilden (T375 och T110) -------------------------------------
# Testinnehållet som skriptet laddar upp ska ge samma innehåll som ögonblicksbilden. Rik text
# jämförs på den text som syns, eftersom formatet i Sanity är ett annat. Datumen kommer från
# Sanity och bilderna hör till T111, så de jämförs inte.


def _synlig_text(text: Text | None) -> str:
    if text is None:
        return ""
    utan_taggar = re.sub(r"<[^>]+>", " ", text.sv)
    return " ".join(html.unescape(utan_taggar).split())


def _sidans_texter(sida: Any) -> list[str]:
    stycken = [_synlig_text(s) for sektion in sida.sektioner for s in sektion.stycken]
    rubriker = [sektion.rubrik.sv for sektion in sida.sektioner]
    falten = [sida.titel.sv, sida.beskrivning.sv, sida.rubrik.sv, _synlig_text(sida.ingress)]
    return [*falten, *rubriker, " ".join(stycken)]


def _alla_sidors_texter(kalla: InnehallsKalla) -> dict[str, list[str]]:
    sidor = {**kalla.sidor(), **kalla.eventtyper(), **kalla.omraden()}
    return {id_: _sidans_texter(sida) for id_, sida in sidor.items()}


def _extra_texter(kalla: InnehallsKalla) -> dict[str, str]:
    """Eventtypernas korta text och områdenas lokala text."""
    korta = {id_: e.kort_text.sv for id_, e in kalla.eventtyper().items()}
    lokala = {id_: _synlig_text(o.lokalt) for id_, o in kalla.omraden().items()}
    return {**korta, **lokala}


def _fragornas_innehall(kalla: InnehallsKalla) -> list[tuple[object, ...]]:
    return [
        (f.fraga.sv, _synlig_text(f.svar), f.amne, f.ordning, f.omraden) for f in kalla.fragor()
    ]


def _djarnas_innehall(kalla: InnehallsKalla) -> list[tuple[object, ...]]:
    return [
        (
            dj.namn,
            dj.slug,
            dj.kort_presentation.sv,
            _synlig_text(dj.presentation),
            dj.eventtyper,
            dj.genrer,
            dj.spelar_sedan,
            dj.ordning,
        )
        for dj in kalla.djar()
    ]


def _ovrigt_innehall(kalla: InnehallsKalla) -> tuple[object, ...]:
    villkor = kalla.bokningsvillkor()
    tillval = {id_: t.beskrivning.sv for id_, t in kalla.tillvalstexter().items()}
    return (tillval, _synlig_text(villkor.text), villkor.galler_fran, kalla.installningar())


INNEHALLET = [
    pytest.param(_alla_sidors_texter, id="sidor_eventtyper_omraden"),
    pytest.param(_extra_texter, id="kort_text_och_lokalt"),
    pytest.param(_fragornas_innehall, id="fragor"),
    pytest.param(_djarnas_innehall, id="djar"),
    pytest.param(_ovrigt_innehall, id="tillval_villkor_installningar"),
]


@pytest.mark.parametrize("innehallet", INNEHALLET)
def test_testinnehallet_i_sanity_ger_samma_innehall_som_ogonblicksbilden(
    natet: LatsadSanity, innehallet: Any
) -> None:
    assert innehallet(_kalla()) == innehallet(las_ogonblicksbild(DATA))


# --- Sparade svar från en annan version av koden (T409, research R61 punkt 4) ---


def _las_svar_med(katalog: Path, svaren: dict[str, Any]) -> dict[str, Any]:
    """Svaren i en sparad fil, som `las_svaren` läser dem."""
    fil = katalog / "sanity-svaret.json"
    fil.write_text(json.dumps(svaren), encoding="utf-8")
    return dict(las_svaren(fil))


def test_en_dokumenttyp_som_saknas_i_de_sparade_svaren_har_inga_dokument(tmp_path: Path) -> None:
    """Reserven kan vara äldre än en ny dokumenttyp."""
    sidorna = [{"_id": "start", "_type": "sida"}]

    svaren = _las_svar_med(tmp_path, {"sida": sidorna})

    assert svaren == {**{typ: [] for typ in DOKUMENTTYPER}, "sida": sidorna}


def test_en_okand_dokumenttyp_i_de_sparade_svaren_utelamnas(tmp_path: Path) -> None:
    svaren = _las_svar_med(tmp_path, {"borttagen_typ": [{"_id": "x", "_type": "borttagen_typ"}]})

    assert set(svaren) == DOKUMENTTYPER
