"""Felen när ett fält i innehållet saknas eller är fel (T352, T379, T384, T404, T405, T407,
US4-5, FR-029).

Felet börjar med dokumentets namn och har fältets svenska etikett, så att felmejlet går att
förstå för en redigerare (contracts/innehallsmodell.md, *Vad bygget hämtar*). Testerna ändrar en
kopia av ögonblicksbilden. Kunderna och siffrorna är påhittade och finns bara här. Sanity-källan
använder samma regler (`Dokumentkalla`).
"""

import json
import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.innehall import FelIInnehall, InnehallsKalla, las_ogonblicksbild

DATA = Path(__file__).resolve().parents[1] / "data" / "innehall"
SAKNAS = object()
"""Värdet för ett fält som tas bort."""
BLANKSTEG = "  "

Dokument = dict[str, Any]
Las = Callable[[InnehallsKalla], Any]


def _med_andring(dokument: Dokument, falt: str, varde: object) -> Dokument:
    """Dokumentet med fältet ändrat, eller utan fältet när värdet är `SAKNAS`."""
    andrat = {**dokument, falt: varde}
    return {namn: v for namn, v in andrat.items() if v is not SAKNAS}


def _felet(katalog: Path, las: Las) -> str:
    with pytest.raises(FelIInnehall) as felet:
        las(las_ogonblicksbild(katalog))
    return str(felet.value)


# --- Dokumentets namn först i felet (T379) -------------------------------------------------------

LASARNA: dict[str, Las] = {
    "sida": lambda kalla: kalla.sidor(),
    "eventtyp": lambda kalla: kalla.eventtyper(),
    "omrade": lambda kalla: kalla.omraden(),
    "dj": lambda kalla: kalla.djar(),
    "tillval_text": lambda kalla: kalla.tillvalstexter(),
    "fraga": lambda kalla: kalla.fragor(),
}


def _forsta_dokumentet(typ: str) -> Dokument:
    dokument: Dokument = json.loads((DATA / f"{typ}.json").read_text(encoding="utf-8"))[0]
    return dokument


def _felet_i(katalog: Path, typ: str, dokument: Dokument) -> str:
    """Felet när källan bara har det här dokumentet av typen."""
    shutil.copytree(DATA, katalog, dirs_exist_ok=True)
    (katalog / f"{typ}.json").write_text(json.dumps([dokument]), encoding="utf-8")
    return _felet(katalog, LASARNA[typ])


@dataclass(frozen=True)
class SaknatFalt:
    """Fältet som saknas i ett dokument av typen, dokumentets namn i ögonblicksbildens form
    (`namnet`) och felet som det ger."""

    typ: str
    namnet: Dokument
    falt: str
    felet: str


SAKNADE_FALT = {
    "sida": SaknatFalt("sida", {"id": "start"}, "titel", "Sidan 'start': Titel saknas."),
    "eventtyp": SaknatFalt(
        "eventtyp", {"id": "brollop"}, "titel", "Eventtypen 'brollop': Titel saknas."
    ),
    "kort_text": SaknatFalt(
        "eventtyp", {"id": "brollop"}, "kort_text", "Eventtypen 'brollop': Kort text saknas."
    ),
    "omrade": SaknatFalt(
        "omrade",
        {"id": "goteborgsregionen"},
        "rubrik",
        "Området 'goteborgsregionen': Rubrik saknas.",
    ),
    "dj": SaknatFalt(
        "dj", {"namn": "DJ Stig"}, "presentation", "DJ:n 'DJ Stig': Presentation saknas."
    ),
    "tillval_text": SaknatFalt(
        "tillval_text",
        {"tillval_id": "rokmaskin"},
        "beskrivning",
        "Tillvalstexten 'rokmaskin': Beskrivning saknas.",
    ),
    "fraga": SaknatFalt("fraga", {"ordning": 3}, "svar", "Frågan med ordning 3: Svar saknas."),
    "fraga_med_ordningen_0": SaknatFalt(
        "fraga", {"ordning": 0}, "svar", "Frågan med ordning 0: Svar saknas."
    ),
}


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize("saknat", SAKNADE_FALT.values(), ids=SAKNADE_FALT.keys())
def test_us4_s5_felet_borjar_med_dokumentets_namn(saknat: SaknatFalt, tmp_path: Path) -> None:
    hela = {**_forsta_dokumentet(saknat.typ), **saknat.namnet}

    felet = _felet_i(tmp_path, saknat.typ, _med_andring(hela, saknat.falt, SAKNAS))

    assert felet == saknat.felet


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize(
    ("typ", "id_", "namnet"),
    [
        ("sida", "start", "Sidan 'start'"),
        ("eventtyp", "brollop", "Eventtypen 'brollop'"),
        ("omrade", "goteborgsregionen", "Området 'goteborgsregionen'"),
    ],
    ids=["sida", "eventtyp", "omrade"],
)
def test_us4_s5_felet_i_en_sektion_borjar_med_dokumentets_namn(
    typ: str, id_: str, namnet: str, tmp_path: Path
) -> None:
    dokument = {**_forsta_dokumentet(typ), "id": id_, "sektioner": [{"stycken": []}]}

    assert _felet_i(tmp_path, typ, dokument) == f"{namnet}: Sektionsrubrik saknas."


# --- En DJ utan namn (T404) och dokument utan ordning (T405) --------------------------------------


@dataclass(frozen=True)
class Andring:
    """Dokumentet av typen med fälten ändrade, och felet som det ger."""

    typ: str
    falten: Dokument
    felet: str

    def dokumentet(self) -> Dokument:
        dokument = _forsta_dokumentet(self.typ)
        for falt, varde in self.falten.items():
            dokument = _med_andring(dokument, falt, varde)
        return dokument


DJ_MED_SLUG = "DJ:n med slug 'stig': Namn saknas."
DJ_UTAN_SLUG = "En DJ utan namn och slug: Namn saknas."
DJ_UTAN_NAMN = {
    "namn_saknas": Andring("dj", {"namn": SAKNAS}, DJ_MED_SLUG),
    "namn_tomt": Andring("dj", {"namn": BLANKSTEG}, DJ_MED_SLUG),
    "slug_saknas": Andring("dj", {"namn": SAKNAS, "slug": SAKNAS}, DJ_UTAN_SLUG),
    "slug_none": Andring("dj", {"namn": SAKNAS, "slug": None}, DJ_UTAN_SLUG),
    "slug_tom": Andring("dj", {"namn": BLANKSTEG, "slug": BLANKSTEG}, DJ_UTAN_SLUG),
}
FRAGAN = {"sv": "Vad ingår i priset?"}
FRAGA_UTAN_TEXT = "En fråga utan text och ordning: Ordning saknas."
UTAN_ORDNING = {
    "dj": Andring("dj", {"namn": "DJ Stig", "ordning": SAKNAS}, "DJ:n 'DJ Stig': Ordning saknas."),
    "fraga": Andring(
        "fraga",
        {"fraga": FRAGAN, "ordning": SAKNAS},
        "Frågan 'Vad ingår i priset?': Ordning saknas.",
    ),
    "fraga_utan_text": Andring("fraga", {"fraga": SAKNAS, "ordning": SAKNAS}, FRAGA_UTAN_TEXT),
    "fraga_med_tom_text": Andring(
        "fraga", {"fraga": {"sv": BLANKSTEG}, "ordning": SAKNAS}, FRAGA_UTAN_TEXT
    ),
}


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize("andring", DJ_UTAN_NAMN.values(), ids=DJ_UTAN_NAMN.keys())
def test_us4_s5_en_dj_utan_namn_anges_med_sin_slug(andring: Andring, tmp_path: Path) -> None:
    assert _felet_i(tmp_path, andring.typ, andring.dokumentet()) == andring.felet


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize("andring", UTAN_ORDNING.values(), ids=UTAN_ORDNING.keys())
def test_us4_s5_ett_dokument_utan_ordning_stoppar_bygget(andring: Andring, tmp_path: Path) -> None:
    assert _felet_i(tmp_path, andring.typ, andring.dokumentet()) == andring.felet


@pytest.mark.parametrize("typ", ["dj", "fraga"])
def test_ordningen_0_ar_giltig(typ: str, tmp_path: Path) -> None:
    dokument = _med_andring(_forsta_dokumentet(typ), "ordning", 0)
    (tmp_path / f"{typ}.json").write_text(json.dumps([dokument]), encoding="utf-8")

    (last,) = LASARNA[typ](las_ogonblicksbild(tmp_path))

    assert last.ordning == 0


# --- En tillvalstext utan id (T407) ---------------------------------------------------------------

KORT_BESKRIVNING = {"sv": "Två toppar på stativ"}
LANG_BESKRIVNING = {
    "sv": "Två toppar på stativ och en subbas, som räcker till en lokal för 80 gäster"
}
TILLVAL_UTAN_ID = "Tillvalstexten som börjar 'Två toppar på stativ': Tillvalets id saknas."
TILLVAL_UTAN_ALLT = "En tillvalstext utan id och beskrivning: Tillvalets id saknas."
TILLVAL = {
    "id_saknas": ({"tillval_id": SAKNAS, "beskrivning": KORT_BESKRIVNING}, TILLVAL_UTAN_ID),
    "id_none": ({"tillval_id": None, "beskrivning": KORT_BESKRIVNING}, TILLVAL_UTAN_ID),
    "id_tomt": ({"tillval_id": BLANKSTEG, "beskrivning": KORT_BESKRIVNING}, TILLVAL_UTAN_ID),
    "beskrivning_saknas": ({"tillval_id": SAKNAS, "beskrivning": SAKNAS}, TILLVAL_UTAN_ALLT),
    "beskrivning_tom": (
        {"tillval_id": SAKNAS, "beskrivning": {"sv": BLANKSTEG}},
        TILLVAL_UTAN_ALLT,
    ),
}
BORJAN = re.compile(r"Tillvalstexten som börjar '(.*)': Tillvalets id saknas\.")


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize(("falten", "felet"), TILLVAL.values(), ids=TILLVAL.keys())
def test_us4_s5_en_tillvalstext_utan_id_anges_med_sin_beskrivning(
    falten: Dokument, felet: str, tmp_path: Path
) -> None:
    andring = Andring("tillval_text", falten, felet)

    assert _felet_i(tmp_path, andring.typ, andring.dokumentet()) == andring.felet


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_en_lang_beskrivning_kortas_till_hogst_40_tecken(tmp_path: Path) -> None:
    falten = {"tillval_id": SAKNAS, "beskrivning": LANG_BESKRIVNING}
    dokument = Andring("tillval_text", falten, "").dokumentet()

    traff = BORJAN.fullmatch(_felet_i(tmp_path, "tillval_text", dokument))

    assert traff is not None
    assert 20 < len(traff.group(1)) <= 40
    assert LANG_BESKRIVNING["sv"].startswith(traff.group(1))


# --- Sektionens bild (T384) ----------------------------------------------------------------------


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize(
    ("alt", "felet"),
    [
        (None, "Alternativtext saknas."),
        ({"sv": "För kort"}, "Alternativtext ska vara 10–160 tecken, är 8."),
        ({"sv": "Vårt grundpaket {pris:grundpaket}"}, "Alternativtext får inte ha platshållare"),
    ],
    ids=["saknas", "for_kort", "platshallare"],
)
def test_us4_s3_sektionens_bild_kraver_en_giltig_alternativtext(
    alt: dict[str, str] | None, felet: str, tmp_path: Path
) -> None:
    """Samma regler som för sidans bild (contracts/innehallsmodell.md, *Bild*)."""
    sektion = {
        "rubrik": {"sv": "Så spelar vi"},
        "stycken": [],
        "bild": {"fil": "start-hero", "alt": alt},
    }
    dokument = {**_forsta_dokumentet("sida"), "id": "om-oss", "sektioner": [sektion]}

    assert _felet_i(tmp_path, "sida", dokument).startswith(f"Sidan 'om-oss': {felet}")


# --- Fakta (T352, FR-051) ------------------------------------------------------------------------

SIFFRA: Dokument = {"varde": "120", "etikett": {"sv": "bröllop sedan 2015"}}
KUND: Dokument = {
    "namn": "Exempel AB",
    "logotyp": {"fil": "exempel", "alt": {"sv": "Exempelkundens logotyp"}},
    "tillstand": True,
}


def _skriv_fakta(katalog: Path, **listor: list[Dokument]) -> Path:
    fakta = {"uppdaterad": "2026-12-29", "siffror": [], "kunder": [], **listor}
    (katalog / "fakta.json").write_text(json.dumps(fakta), encoding="utf-8")
    return katalog


def _faktans_fel(katalog: Path, **listor: list[Dokument]) -> str:
    return _felet(_skriv_fakta(katalog, **listor), lambda kalla: kalla.fakta())


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize(
    ("falt", "varde", "felet"),
    [
        ("varde", SAKNAS, "Fakta: Värde saknas."),
        ("varde", BLANKSTEG, "Fakta: Värde saknas."),
        ("etikett", SAKNAS, "Fakta: Etikett saknas."),
        ("etikett", {"sv": BLANKSTEG}, "Fakta: Etikett saknas."),
    ],
    ids=["varde_saknas", "varde_tomt", "etikett_saknas", "etikett_tom"],
)
def test_us4_s5_en_siffra_utan_varde_eller_etikett_stoppar_bygget(
    falt: str, varde: object, felet: str, tmp_path: Path
) -> None:
    assert _faktans_fel(tmp_path, siffror=[_med_andring(SIFFRA, falt, varde)]) == felet


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize("namn", [SAKNAS, BLANKSTEG], ids=["saknas", "tomt"])
def test_us4_s5_en_kund_utan_namn_anges_med_sin_plats_i_listan(
    namn: object, tmp_path: Path
) -> None:
    kunder = [KUND, _med_andring(KUND, "namn", namn)]

    assert _faktans_fel(tmp_path, kunder=kunder) == "Kund nummer 2: Namn saknas."


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize(
    ("logotyp", "felet"),
    [
        (SAKNAS, "Kunden 'Exempel AB': Logotyp saknas."),
        (None, "Kunden 'Exempel AB': Logotyp saknas."),
        ({"fil": "exempel"}, "Kunden 'Exempel AB': Alternativtext saknas."),
    ],
    ids=["saknas", "utan_bild", "utan_alternativtext"],
)
def test_us4_s5_en_kund_utan_logotyp_eller_alternativtext_stoppar_bygget(
    logotyp: object, felet: str, tmp_path: Path
) -> None:
    kunder = [_med_andring(KUND, "logotyp", logotyp)]

    assert _faktans_fel(tmp_path, kunder=kunder) == felet


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize(
    ("alt", "felet"),
    [
        (BLANKSTEG, "Alternativtext"),
        ("För kort", "Alternativtext ska vara 10–160 tecken, är 8."),
        ("x" * 161, "Alternativtext ska vara 10–160 tecken, är 161."),
        ("Logotyp för {pris:grundpaket}", "Alternativtext får inte ha platshållare"),
    ],
    ids=["tom", "for_kort", "for_lang", "platshallare"],
)
def test_us4_s5_logotypen_kraver_en_giltig_alternativtext(
    alt: str, felet: str, tmp_path: Path
) -> None:
    """Samma regler som för de andra bilderna (contracts/innehallsmodell.md, *Bild*)."""
    kunder = [_med_andring(KUND, "logotyp", {"fil": "exempel", "alt": {"sv": alt}})]

    assert _faktans_fel(tmp_path, kunder=kunder).startswith(f"Kunden 'Exempel AB': {felet}")


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_fler_an_fyra_siffror_stoppar_bygget(tmp_path: Path) -> None:
    felet = _faktans_fel(tmp_path, siffror=[SIFFRA] * 5)

    assert felet.startswith("Fakta: Siffror")
    assert "högst 4" in felet


def test_fyra_siffror_godkanns(tmp_path: Path) -> None:
    fakta = las_ogonblicksbild(_skriv_fakta(tmp_path, siffror=[SIFFRA] * 4)).fakta()

    assert fakta is not None
    assert len(fakta.siffror) == 4
