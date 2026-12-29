"""Ögonblicksbilden av innehållet (research R15) och reglerna för sidor (innehallsmodell.md)."""

import json
from datetime import date
from pathlib import Path

import pytest

from djpiggvar.innehall import FelIInnehall, las_ogonblicksbild, spara_ogonblicksbild

DATA = Path(__file__).resolve().parents[1] / "data" / "innehall"


def test_sidor_och_installningar_lases() -> None:
    kalla = las_ogonblicksbild(DATA)
    start = kalla.sidor()["start"]
    assert start.rubrik.sv == "Dansgolvet är ditt"
    assert start.sektioner[0].stycken[0].sv.startswith("Det här är fiktivt")
    assert kalla.installningar().sociala_lankar == ()


def test_bokningsvillkorens_datum_lases() -> None:
    assert las_ogonblicksbild(DATA).bokningsvillkor().galler_fran == date(2026, 12, 23)


def _skriv_sida(tmp_path: Path, **andring: object) -> Path:
    sidor = json.loads((DATA / "sida.json").read_text(encoding="utf-8"))
    sidor[0].update(andring)
    (tmp_path / "sida.json").write_text(json.dumps(sidor), encoding="utf-8")
    (tmp_path / "installningar.json").write_text('{"sociala_lankar": []}', encoding="utf-8")
    return tmp_path


def test_for_lang_titel_ger_fel_med_svensk_etikett(tmp_path: Path) -> None:
    katalog = _skriv_sida(tmp_path, titel={"sv": "x" * 61})
    with pytest.raises(FelIInnehall, match="Titel"):
        las_ogonblicksbild(katalog).sidor()


@pytest.mark.parametrize("langd", [49, 156])
def test_beskrivningen_ska_vara_50_till_155_tecken(tmp_path: Path, langd: int) -> None:
    katalog = _skriv_sida(tmp_path, beskrivning={"sv": "x" * langd})
    with pytest.raises(FelIInnehall, match="Beskrivning"):
        las_ogonblicksbild(katalog).sidor()


@pytest.mark.parametrize("langd", [50, 155])
def test_beskrivningen_far_vara_50_och_155_tecken(tmp_path: Path, langd: int) -> None:
    katalog = _skriv_sida(tmp_path, beskrivning={"sv": "x" * langd})

    assert las_ogonblicksbild(katalog).sidor()["start"].beskrivning.sv == "x" * langd


def test_ingressen_far_hogst_vara_300_tecken(tmp_path: Path) -> None:
    katalog = _skriv_sida(tmp_path, ingress={"sv": "x" * 301})
    with pytest.raises(FelIInnehall, match="Ingress"):
        las_ogonblicksbild(katalog).sidor()


def test_ingressen_far_vara_300_tecken(tmp_path: Path) -> None:
    katalog = _skriv_sida(tmp_path, ingress={"sv": "x" * 300})
    ingress = las_ogonblicksbild(katalog).sidor()["start"].ingress

    assert ingress is not None
    assert ingress.sv == "x" * 300


def test_startsidan_har_en_bild_med_alternativtext() -> None:
    bild = las_ogonblicksbild(DATA).sidor()["start"].bild
    assert bild is not None
    assert bild.fil == "start-hero"
    assert bild.alt.sv


def test_bild_utan_alternativtext_ger_fel_fr030(tmp_path: Path) -> None:
    katalog = _skriv_sida(tmp_path, bild={"fil": "start-hero", "alt": {"sv": " "}})
    with pytest.raises(FelIInnehall, match="Alternativtext"):
        las_ogonblicksbild(katalog).sidor()


# --- tillval_text (T266, US1-12, FR-050) -------------------------------------------------------


def _skriv_tillvalstexter(tmp_path: Path, texter: list[dict[str, object]]) -> Path:
    (tmp_path / "tillval_text.json").write_text(json.dumps(texter), encoding="utf-8")
    return tmp_path


def _text(tillval_id: str, **andring: object) -> dict[str, object]:
    return {
        "tillval_id": tillval_id,
        "uppdaterad": "2026-12-21",
        "beskrivning": {"sv": "En beskrivning."},
        **andring,
    }


@pytest.mark.scenario("001", "us1_s12")
def test_us1_s12_tillvalens_text_lases() -> None:
    texter = las_ogonblicksbild(DATA).tillvalstexter()
    assert texter["toppar"].beskrivning.sv.startswith("Toppar")
    assert texter["toppar"].foto is None


@pytest.mark.scenario("001", "us1_s12")
def test_us1_s12_tillvalens_foto_lases(tmp_path: Path) -> None:
    foto = {"fil": "start-hero", "alt": {"sv": "Provfoto av toppar"}}
    katalog = _skriv_tillvalstexter(tmp_path, [_text("toppar", foto=foto)])
    lastfoto = las_ogonblicksbild(katalog).tillvalstexter()["toppar"].foto
    assert lastfoto is not None
    assert lastfoto.fil == "start-hero"
    assert lastfoto.alt.sv == "Provfoto av toppar"


@pytest.mark.scenario("001", "us1_s12")
def test_us1_s12_ett_tillval_utan_foto_har_bara_texten() -> None:
    rokmaskin = las_ogonblicksbild(DATA).tillvalstexter()["rokmaskin"]
    assert rokmaskin.beskrivning.sv
    assert rokmaskin.foto is None


def test_fr050_beskrivningen_far_inte_vara_tom(tmp_path: Path) -> None:
    katalog = _skriv_tillvalstexter(tmp_path, [_text("mixer", beskrivning={"sv": " "})])
    with pytest.raises(FelIInnehall, match=r"mixer.*Beskrivning"):
        las_ogonblicksbild(katalog).tillvalstexter()


def test_fr050_beskrivningen_far_hogst_vara_300_tecken(tmp_path: Path) -> None:
    katalog = _skriv_tillvalstexter(tmp_path, [_text("mixer", beskrivning={"sv": "x" * 301})])
    with pytest.raises(FelIInnehall, match=r"mixer.*Beskrivning"):
        las_ogonblicksbild(katalog).tillvalstexter()


def test_fr030_foto_utan_alternativtext_ger_fel(tmp_path: Path) -> None:
    foto = {"fil": "start-hero", "alt": {"sv": " "}}
    katalog = _skriv_tillvalstexter(tmp_path, [_text("mixer", foto=foto)])
    with pytest.raises(FelIInnehall, match=r"mixer.*Alternativtext"):
        las_ogonblicksbild(katalog).tillvalstexter()


def test_tillvalstextens_datum_lases(tmp_path: Path) -> None:
    """T355: `tillval_text` har ett datum, `uppdaterad` i ögonblicksbilden."""
    katalog = _skriv_tillvalstexter(tmp_path, [_text("toppar", uppdaterad="2027-03-14")])

    assert las_ogonblicksbild(katalog).tillvalstexter()["toppar"].uppdaterad == date(2027, 3, 14)


def test_faktans_datum_lases(tmp_path: Path) -> None:
    """T355: `fakta` har ett datum, `uppdaterad` i ögonblicksbilden."""
    fakta = {"uppdaterad": "2026-12-24", "siffror": [], "kunder": []}
    (tmp_path / "fakta.json").write_text(json.dumps(fakta), encoding="utf-8")

    lasta = las_ogonblicksbild(tmp_path).fakta()

    assert lasta is not None
    assert lasta.uppdaterad == date(2026, 12, 24)


@pytest.mark.parametrize(
    ("typ", "dokumentets_namn"),
    [("installningar", "Inställningarna"), ("bokningsvillkor", "Bokningsvillkoren")],
)
def test_ett_enskilt_dokument_som_saknas_ger_fel_med_dokumentets_namn(
    tmp_path: Path, typ: str, dokumentets_namn: str
) -> None:
    """`installningar` och `bokningsvillkor` finns i ett exemplar (contracts/innehallsmodell.md,
    *Enskilda dokument*), och bygget stoppas när ett av dem saknas."""
    with pytest.raises(FelIInnehall, match=dokumentets_namn):
        getattr(las_ogonblicksbild(tmp_path), typ)()


def test_ett_tillval_far_bara_en_text(tmp_path: Path) -> None:
    katalog = _skriv_tillvalstexter(tmp_path, [_text("mixer"), _text("mixer")])
    with pytest.raises(FelIInnehall, match=r"mixer.*flera"):
        las_ogonblicksbild(katalog).tillvalstexter()


# --- fraga (T335, FR-047, contracts/innehallsmodell.md) ---------------------------------------

AMNEN = {
    "ingar",
    "uppsattning",
    "speltid",
    "musik",
    "formote",
    "framforhallning",
    "svarstid",
    "betalning",
    "avbokning",
    "reserv",
    "resor",
    "onskelatar",
    "ljus_och_ljud",
    "publiken",
    "forfragan",
    "ovrigt",
}


def _fragor_i_ogonblicksbilden() -> list[dict[str, object]]:
    return json.loads((DATA / "fraga.json").read_text(encoding="utf-8"))


def _skriv_fraga(tmp_path: Path, **andring: object) -> Path:
    fraga = {**_fragor_i_ogonblicksbilden()[0], **andring}
    (tmp_path / "fraga.json").write_text(json.dumps([fraga]), encoding="utf-8")
    return tmp_path


def test_fragorna_lases_med_amnen_ur_innehallsmodellen() -> None:
    fragor = las_ogonblicksbild(DATA).fragor()

    assert len(fragor) == len(_fragor_i_ogonblicksbilden())
    assert {fraga.amne for fraga in fragor} <= AMNEN


def test_fragorna_lases_i_ordning() -> None:
    ordning = [fraga.ordning for fraga in las_ogonblicksbild(DATA).fragor()]

    assert ordning == sorted(ordning)


@pytest.mark.parametrize("langd", [0, 151])
def test_fragan_ska_vara_1_till_150_tecken(tmp_path: Path, langd: int) -> None:
    katalog = _skriv_fraga(tmp_path, fraga={"sv": "x" * langd})
    with pytest.raises(FelIInnehall, match="Fråga"):
        las_ogonblicksbild(katalog).fragor()


def test_fragan_far_vara_150_tecken(tmp_path: Path) -> None:
    katalog = _skriv_fraga(tmp_path, fraga={"sv": "x" * 150})

    assert las_ogonblicksbild(katalog).fragor()[0].fraga.sv == "x" * 150


def test_svaret_ar_obligatoriskt(tmp_path: Path) -> None:
    katalog = _skriv_fraga(tmp_path, svar={"sv": " "})
    with pytest.raises(FelIInnehall, match="Svar"):
        las_ogonblicksbild(katalog).fragor()


@pytest.mark.parametrize("amne", [None, "julbord"], ids=["saknas", "okant"])
def test_fragan_ska_ha_ett_amne_ur_innehallsmodellen(tmp_path: Path, amne: str | None) -> None:
    katalog = _skriv_fraga(tmp_path, amne=amne)
    with pytest.raises(FelIInnehall, match="Ämne"):
        las_ogonblicksbild(katalog).fragor()


# --- Längden på alternativtext med platshållare (T340, contracts/innehallsmodell.md) -----------
# Platshållare får inte stå i alternativtexten, och dess längd prövas som förut: 10–160 tecken.

ALT_MED_PLATSHALLARE = [
    pytest.param("{pris:x}", id="for_kort"),
    pytest.param("Toppar " * 22 + "{pris:grundpaket}", id="for_lang"),
]
"""8 tecken och 171 tecken."""
ALTERNATIVTEXTENS_LANGD = "Alternativtext ska vara 10–160 tecken"


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("alt", ALT_MED_PLATSHALLARE)
def test_us3_s1_bildens_alternativtext_med_platshallare_provas_pa_langden(
    alt: str, tmp_path: Path
) -> None:
    katalog = _skriv_sida(tmp_path, bild={"fil": "start-hero", "alt": {"sv": alt}})
    with pytest.raises(FelIInnehall, match=ALTERNATIVTEXTENS_LANGD):
        las_ogonblicksbild(katalog).sidor()


@pytest.mark.scenario("001", "us1_s12")
@pytest.mark.parametrize("alt", ALT_MED_PLATSHALLARE)
def test_us1_s12_fotots_alternativtext_med_platshallare_provas_pa_langden(
    alt: str, tmp_path: Path
) -> None:
    foto = {"fil": "start-hero", "alt": {"sv": alt}}
    katalog = _skriv_tillvalstexter(tmp_path, [_text("mixer", foto=foto)])
    with pytest.raises(FelIInnehall, match=ALTERNATIVTEXTENS_LANGD):
        las_ogonblicksbild(katalog).tillvalstexter()


def test_det_sparade_innehallet_ersatter_det_som_fanns_i_katalogen(tmp_path: Path) -> None:
    """Bygget från Sanity sparar innehållet i `build/innehall/` (T383 (a)). En typ som fanns
    efter ett tidigare bygge, till exempel `fakta`, blir inte kvar när den inte hämtas igen."""
    katalog = tmp_path / "innehall"
    spara_ogonblicksbild(katalog, {"fakta": {"siffror": []}, "sida": []})

    spara_ogonblicksbild(katalog, {"sida": []})

    assert sorted(fil.name for fil in katalog.iterdir()) == ["sida.json"]
