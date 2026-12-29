"""Byggkontrollerna för eventtyper, vanliga frågor och platshållarna i sidornas text (US3,
data-model.md §7, contracts/innehallsmodell.md)."""

import html
import json
import re
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from djpiggvar.ingangar.bygg import Skripten, kor_bygget
from djpiggvar.innehall import FelIInnehall

Andring = Callable[[list[dict]], list[dict]]

ROT = Path(__file__).resolve().parents[2]
INNEHALL = ROT / "tests" / "data" / "innehall"
FORETAG = ROT / "tests" / "data" / "foretag.toml"


def _bygg_med_andrad_fil(
    tmp_path: Path, filnamn: str, andra: Andring, foretag_fil: Path = FORETAG
) -> Path:
    """Bygger med en ändrad kopia av en fil i ögonblicksbilden och returnerar dist/."""
    fil = INNEHALL / filnamn
    innehall = andra(json.loads(fil.read_text(encoding="utf-8")))
    return _bygg_med_fil(tmp_path, filnamn, innehall, foretag_fil)


def _bygg_med_fil(
    tmp_path: Path, filnamn: str, innehall: object, foretag_fil: Path = FORETAG
) -> Path:
    """Bygger med en kopia av ögonblicksbilden där filen har innehållet, också en fil som inte
    finns i ögonblicksbilden, och returnerar dist/."""
    katalog = tmp_path / "innehall"
    shutil.copytree(INNEHALL, katalog)
    (katalog / filnamn).write_text(json.dumps(innehall), encoding="utf-8")
    kor_bygget(
        utkatalog=tmp_path / "dist",
        innehall_katalog=katalog,
        foretag_fil=foretag_fil,
        skripten=Skripten(kompilera_js=False),
    )
    return tmp_path / "dist"


def _bygg_med_andrade_eventtyper(tmp_path: Path, andra: Andring) -> None:
    _bygg_med_andrad_fil(tmp_path, "eventtyp.json", andra)


def _utan(eventtyp_id: str) -> Andring:
    return lambda dokument: [d for d in dokument if d["id"] != eventtyp_id]


def _med_kort_text(langd: int) -> Andring:
    def andra(dokument: list[dict]) -> list[dict]:
        dokument[0]["kort_text"] = {"sv": "x" * langd}
        return dokument

    return andra


@pytest.mark.scenario("001", "us3_s4")
@pytest.mark.parametrize(
    "eventtyp_id", ["brollop", "foretagsfest", "fodelsedag", "student", "klubb", "privatfest"]
)
def test_us3_s4_bygget_stoppas_nar_en_eventtyp_saknas_i_innehallet(
    eventtyp_id: str, tmp_path: Path
) -> None:
    with pytest.raises(FelIInnehall, match=eventtyp_id):
        _bygg_med_andrade_eventtyper(tmp_path, _utan(eventtyp_id))


@pytest.mark.scenario("001", "us3_s4")
def test_us3_s4_bygget_stoppas_nar_kort_text_ar_over_160_tecken(tmp_path: Path) -> None:
    with pytest.raises(FelIInnehall, match="Kort text"):
        _bygg_med_andrade_eventtyper(tmp_path, _med_kort_text(161))


@pytest.mark.scenario("001", "us3_s4")
def test_us3_s4_bygget_godtar_kort_text_pa_160_tecken(tmp_path: Path) -> None:
    _bygg_med_andrade_eventtyper(tmp_path, _med_kort_text(160))


# --- Vanliga frågor (T338, FR-047, research R26) -----------------------------------------------

AMNEN_I_FR047 = [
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
]


def _bygg_med_andrade_fragor(tmp_path: Path, andra: Andring) -> Path:
    """Bygger med en ändrad kopia av fraga.json och returnerar sidan Vanliga frågor."""
    return _bygg_med_andrad_fil(tmp_path, "fraga.json", andra) / "vanliga-fragor" / "index.html"


def _utan_amne(amne: str) -> Andring:
    return lambda dokument: [d for d in dokument if d["amne"] != amne]


def _med_svar(svar: str) -> Andring:
    def andra(dokument: list[dict]) -> list[dict]:
        dokument[0]["svar"] = {"sv": svar}
        return dokument

    return andra


def _text_pa_sidan(sida: Path) -> str:
    """Sidans text utan taggar, med vanliga mellanslag."""
    text = re.sub(r"<[^>]+>", " ", html.unescape(sida.read_text(encoding="utf-8")))
    return " ".join(text.replace("\u00a0", " ").split())


@pytest.mark.scenario("001", "us3_s7")
@pytest.mark.parametrize("amne", AMNEN_I_FR047)
def test_us3_s7_bygget_stoppas_nar_ett_amne_saknar_publicerad_fraga(
    amne: str, tmp_path: Path
) -> None:
    with pytest.raises(FelIInnehall, match=amne):
        _bygg_med_andrade_fragor(tmp_path, _utan_amne(amne))


@pytest.mark.scenario("001", "us3_s7")
def test_us3_s7_bygget_stoppas_vid_okand_prisplatshallare(tmp_path: Path) -> None:
    with pytest.raises(FelIInnehall, match=r"\{pris:okant\}"):
        _bygg_med_andrade_fragor(tmp_path, _med_svar("Det kostar {pris:okant}."))


@pytest.mark.scenario("001", "us3_s7")
@pytest.mark.parametrize(
    "fel_form", ["{pris:grundpaket", "{Pris:grundpaket}", "{PRIS:grundpaket}", "{ pris:grundpaket}"]
)
def test_us3_s7_bygget_stoppas_vid_prisplatshallare_med_fel_form(
    fel_form: str, tmp_path: Path
) -> None:
    """En platshållare med fel form är okänd och publiceras inte som rå text
    (contracts/innehallsmodell.md, avsnittet `fraga`)."""
    with pytest.raises(FelIInnehall, match=re.escape(fel_form.removesuffix("}"))):
        _bygg_med_andrade_fragor(tmp_path, _med_svar(f"Det kostar {fel_form}."))


@pytest.mark.scenario("001", "us3_s7")
def test_us3_s7_prisplatshallaren_fylls_i_fran_prisreglerna(tmp_path: Path) -> None:
    """Grundpaketet kostar 4 000 kr inklusive moms (US1-1)."""
    sida = _bygg_med_andrade_fragor(tmp_path, _med_svar("Grundpaketet kostar {pris:grundpaket}."))

    assert "Grundpaketet kostar 4 000 kr." in _text_pa_sidan(sida)


@pytest.mark.scenario("001", "us3_s7")
def test_us3_s7_timmarna_fylls_i_fran_prisreglerna(tmp_path: Path) -> None:
    """Grundpaketet har 3 timmars spelning (FR-002, spec revision 13)."""
    sida = _bygg_med_andrade_fragor(tmp_path, _med_svar("Det ingår {pris:timmar} timmar."))

    assert "Det ingår 3 timmar." in _text_pa_sidan(sida)


@pytest.mark.scenario("001", "us3_s7")
def test_us3_s7_tillval_utan_pris_visas_som_pris_pa_forfragan(tmp_path: Path) -> None:
    """Rökmaskinen har inget pris i prisreglerna, så svaret får `pris.pa_forfragan_i_text` i
    ui.toml, "pris på förfrågan" med liten bokstav mitt i meningen (contracts/innehallsmodell.md).
    """
    svar = "Rökmaskin ({pris:tillval.rokmaskin})."
    sida = _bygg_med_andrade_fragor(tmp_path, _med_svar(svar))

    assert "Rökmaskin (pris på förfrågan)." in _text_pa_sidan(sida)


@pytest.mark.scenario("001", "us3_s7")
def test_us3_s7_bygget_stoppas_vid_tillval_som_inte_finns(tmp_path: Path) -> None:
    with pytest.raises(FelIInnehall, match=r"\{pris:tillval\.finns_inte\}"):
        _bygg_med_andrade_fragor(tmp_path, _med_svar("Det kostar {pris:tillval.finns_inte}."))


# --- Platshållare i all redaktionell text (T339, T340, contracts/innehallsmodell.md) -----------

SVARSTID = "1–3 dagar"
"""`{kontakt:svarstid}` ifylld: svarstiden i FR-049, "oftast inom 1–3 dagar"."""
F_SKATT = "DJ Piggvar drivs av Exempelbolaget AB, som är godkänt för F-skatt."
"""`{foretag:f_skatt}` ifylld med varumärket och bolagsnamnet i tests/data/foretag.toml."""
FEL_FORMER = ["{pris :grundpaket}", "{pris.grundpaket}", "{Pris:timmar}", "{kontakt.svarstid}"]

Sokvag = tuple[str | int, ...]
"""Vägen till ett textfält i ett dokument, till exempel `("sektioner", 0, "rubrik")`."""

# Textfälten i `sida` och `eventtyp` med en text som håller fältets längd (innehallsmodell.md).
# `{}` byts mot platshållaren.
SIDANS_TEXTFALT = [
    pytest.param(("titel",), "Om oss, svar inom {}", id="titel"),
    pytest.param(
        ("beskrivning",),
        "Om DJ Piggvar och företaget bakom, och hur snabbt vi svarar: inom {}.",
        id="beskrivning",
    ),
    pytest.param(("rubrik",), "Svar inom {}", id="rubrik"),
    pytest.param(("ingress",), "Vi svarar oftast inom {}.", id="ingress"),
    pytest.param(("sektioner", 0, "rubrik"), "Svar inom {}", id="sektionens_rubrik"),
    pytest.param(("sektioner", 0, "stycken", 0), "Vi svarar oftast inom {}.", id="stycke"),
]
EVENTTYPENS_TEXTFALT = [
    *SIDANS_TEXTFALT,
    pytest.param(("kort_text",), "Bröllops-DJ som svarar inom {}.", id="kort_text"),
]


def _satt_text(dokument: dict, sokvag: Sokvag, text: str) -> None:
    *vagen, sista = sokvag
    nod = dokument
    for steg in vagen:
        nod = nod[steg]
    nod[sista] = {"sv": text}


def _med_text(dokument_id: str, sokvag: Sokvag, text: str) -> Andring:
    """Byter texten i ett fält i dokumentet med id:t."""

    def andra(dokument: list[dict]) -> list[dict]:
        _satt_text(next(d for d in dokument if d["id"] == dokument_id), sokvag, text)
        return dokument

    return andra


def _med_fraga(fraga: str) -> Andring:
    def andra(dokument: list[dict]) -> list[dict]:
        dokument[0]["fraga"] = {"sv": fraga}
        return dokument

    return andra


def _html(sida: Path) -> str:
    """Sidans HTML med tecknen avkodade, så att också `<title>` och meta-beskrivningen syns."""
    return html.unescape(sida.read_text(encoding="utf-8")).replace("\u00a0", " ")


def _sidan_med_faltet(dist: Path, adress: str, sokvag: Sokvag) -> Path:
    """`kort_text` visas på startsidan, de andra fälten på dokumentets egen sida."""
    if sokvag == ("kort_text",):
        return dist / "index.html"
    return dist / adress / "index.html"


def _fel_form(fel_form: str) -> str:
    return re.escape(fel_form.removesuffix("}"))


@pytest.mark.scenario("001", "us3_s7")
def test_us3_s7_platshallaren_for_svarstiden_fylls_i_i_ett_svar(tmp_path: Path) -> None:
    sida = _bygg_med_andrade_fragor(
        tmp_path, _med_svar("Vi svarar oftast inom {kontakt:svarstid}.")
    )

    assert f"Vi svarar oftast inom {SVARSTID}." in _text_pa_sidan(sida)


@pytest.mark.scenario("001", "us3_s7")
def test_us3_s7_platshallaren_for_f_skatt_fylls_i_i_ett_svar(tmp_path: Path) -> None:
    sida = _bygg_med_andrade_fragor(tmp_path, _med_svar("Om företaget. {foretag:f_skatt}"))

    assert f"Om företaget. {F_SKATT}" in _text_pa_sidan(sida)


@pytest.mark.scenario("001", "us3_s7")
def test_us3_s7_platshallare_i_fragan_fylls_i(tmp_path: Path) -> None:
    sida = _bygg_med_andrade_fragor(tmp_path, _med_fraga("Kostar {pris:timmar} timmar mer?"))

    assert "Kostar 3 timmar mer?" in _text_pa_sidan(sida)


@pytest.mark.scenario("001", "us3_s7")
@pytest.mark.parametrize("fel_form", FEL_FORMER)
def test_us3_s7_bygget_stoppas_vid_platshallare_med_fel_form_i_fragan(
    fel_form: str, tmp_path: Path
) -> None:
    with pytest.raises(FelIInnehall, match=_fel_form(fel_form)):
        _bygg_med_andrade_fragor(tmp_path, _med_fraga(f"Vad kostar {fel_form}?"))


@pytest.mark.scenario("001", "us3_s7")
@pytest.mark.parametrize("fel_form", FEL_FORMER)
def test_us3_s7_bygget_stoppas_vid_platshallare_med_fel_form_i_svaret(
    fel_form: str, tmp_path: Path
) -> None:
    with pytest.raises(FelIInnehall, match=_fel_form(fel_form)):
        _bygg_med_andrade_fragor(tmp_path, _med_svar(f"Det kostar {fel_form}."))


@pytest.mark.scenario("001", "us3_s7")
def test_us3_s7_bygget_stoppas_nar_foretaget_saknar_f_skatt_och_platshallaren_anvands(
    tmp_path: Path,
) -> None:
    """Svaret om betalning och Om oss i ögonblicksbilden använder `{foretag:f_skatt}`, så
    bygget stoppas när `f_skatt` är falskt, i stället för att påstå något som inte stämmer."""
    utan_f_skatt = tmp_path / "foretag.toml"
    utan_f_skatt.write_text(
        FORETAG.read_text(encoding="utf-8").replace("f_skatt = true", "f_skatt = false"),
        encoding="utf-8",
    )

    with pytest.raises(FelIInnehall, match=r"\{foretag:f_skatt\}"):
        _bygg_med_andrad_fil(tmp_path, "fraga.json", lambda dokument: dokument, utan_f_skatt)


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize(("sokvag", "text"), SIDANS_TEXTFALT)
def test_us3_s1_platshallaren_fylls_i_i_sidans_textfalt(
    sokvag: Sokvag, text: str, tmp_path: Path
) -> None:
    andring = _med_text("om-oss", sokvag, text.format("{kontakt:svarstid}"))
    dist = _bygg_med_andrad_fil(tmp_path, "sida.json", andring)

    assert text.format(SVARSTID) in _html(dist / "om-oss" / "index.html")


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize(("sokvag", "text"), EVENTTYPENS_TEXTFALT)
def test_us3_s1_platshallaren_fylls_i_i_eventtypens_textfalt(
    sokvag: Sokvag, text: str, tmp_path: Path
) -> None:
    andring = _med_text("brollop", sokvag, text.format("{kontakt:svarstid}"))
    dist = _bygg_med_andrad_fil(tmp_path, "eventtyp.json", andring)

    assert text.format(SVARSTID) in _html(_sidan_med_faltet(dist, "brollop", sokvag))


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("sid_id", ["start", "om-oss", "vanliga-fragor"])
@pytest.mark.parametrize("fel_form", FEL_FORMER)
def test_us3_s1_bygget_stoppas_vid_platshallare_med_fel_form_i_sidans_ingress(
    sid_id: str, fel_form: str, tmp_path: Path
) -> None:
    andring = _med_text(sid_id, ("ingress",), f"Vi svarar inom {fel_form}.")

    with pytest.raises(FelIInnehall, match=_fel_form(fel_form)):
        _bygg_med_andrad_fil(tmp_path, "sida.json", andring)


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize(("sokvag", "text"), SIDANS_TEXTFALT)
def test_us3_s1_bygget_stoppas_vid_platshallare_med_fel_form_i_sidans_textfalt(
    sokvag: Sokvag, text: str, tmp_path: Path
) -> None:
    andring = _med_text("om-oss", sokvag, text.format("{pris.grundpaket}"))

    with pytest.raises(FelIInnehall, match=_fel_form("{pris.grundpaket}")):
        _bygg_med_andrad_fil(tmp_path, "sida.json", andring)


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize(("sokvag", "text"), EVENTTYPENS_TEXTFALT)
def test_us3_s1_bygget_stoppas_vid_platshallare_med_fel_form_i_eventtypens_textfalt(
    sokvag: Sokvag, text: str, tmp_path: Path
) -> None:
    andring = _med_text("brollop", sokvag, text.format("{Pris:timmar}"))

    with pytest.raises(FelIInnehall, match=_fel_form("{Pris:timmar}")):
        _bygg_med_andrad_fil(tmp_path, "eventtyp.json", andring)


# --- Längdgränserna efter ifyllningen (T339, T340, contracts/innehallsmodell.md) ---------------
# Längdgränserna gäller texten efter ifyllningen. Blir en text för lång när platshållarna fylls
# i ger det fel, och felet nämner platshållarna i texten. `{foretag:f_skatt}` (17 tecken) blir
# meningen F_SKATT (66 tecken), så texterna nedan håller gränsen före ifyllningen men inte efter.

BESKRIVNING_SOM_BLIR_FOR_LANG = (
    "Om DJ Piggvar, företaget bakom musiken och hur vi arbetar med bröllop, fester och klubbar "
    "i hela Östergötland. {foretag:f_skatt}"
)
"""128 tecken före ifyllningen och 177 efter. Sidans beskrivning får ha 50–155."""
KORT_TEXT_SOM_BLIR_FOR_LANG = (
    "Bröllops-DJ i Östergötland som läser av dansgolvet, spelar det ni vill höra och svarar "
    "inom {kontakt:svarstid}. {foretag:f_skatt}"
)
"""129 tecken före ifyllningen och 169 efter. Eventtypens `kort_text` får ha 1–160."""
BESKRIVNING_SOM_RACKER_EFTER_IFYLLNINGEN = "Om oss och företaget bakom. {foretag:f_skatt}"
"""45 tecken före ifyllningen och 94 efter. Sidans beskrivning får ha 50–155."""


def _fel_vid_bygget(tmp_path: Path, filnamn: str, andring: Andring) -> str:
    """Meddelandet i felet som stoppar bygget."""
    with pytest.raises(FelIInnehall) as fel:
        _bygg_med_andrad_fil(tmp_path, filnamn, andring)
    return str(fel.value)


@pytest.mark.scenario("001", "us3_s1")
def test_us3_s1_bygget_stoppas_nar_platshallaren_gor_sidans_beskrivning_for_lang(
    tmp_path: Path,
) -> None:
    andring = _med_text("om-oss", ("beskrivning",), BESKRIVNING_SOM_BLIR_FOR_LANG)

    meddelande = _fel_vid_bygget(tmp_path, "sida.json", andring)

    assert "{foretag:f_skatt}" in meddelande
    assert "Beskrivning" in meddelande


@pytest.mark.scenario("001", "us3_s1")
def test_us3_s1_sidans_beskrivning_raknas_efter_ifyllningen(tmp_path: Path) -> None:
    """Texten är för kort före ifyllningen men håller gränsen efter, och den gäller."""
    andring = _med_text("om-oss", ("beskrivning",), BESKRIVNING_SOM_RACKER_EFTER_IFYLLNINGEN)
    dist = _bygg_med_andrad_fil(tmp_path, "sida.json", andring)

    assert f"Om oss och företaget bakom. {F_SKATT}" in _html(dist / "om-oss" / "index.html")


@pytest.mark.scenario("001", "us3_s4")
def test_us3_s4_bygget_stoppas_nar_platshallarna_gor_kort_text_for_lang(tmp_path: Path) -> None:
    andring = _med_text("brollop", ("kort_text",), KORT_TEXT_SOM_BLIR_FOR_LANG)

    meddelande = _fel_vid_bygget(tmp_path, "eventtyp.json", andring)

    assert "{kontakt:svarstid}" in meddelande
    assert "{foretag:f_skatt}" in meddelande
    assert "Kort text" in meddelande


# --- Platshållare i tillvalstexterna (T340, US1-12, FR-050, contracts/innehallsmodell.md) -----

PRIS_OCH_BOKA = Path("pris-och-boka") / "index.html"
TILLVALSTEXT_SOM_BLIR_FOR_LANG = "Toppar, högtalarna som ger ljudet i lokalen. " * 6 + (
    "{foretag:f_skatt}"
)
"""287 tecken före ifyllningen och 336 efter. Tillvalstextens `beskrivning` får ha 1–300."""


def _med_tillvalstext(tillval_id: str, beskrivning: str) -> Andring:
    """Byter beskrivningen i tillvalstexten för tillvalet."""

    def andra(dokument: list[dict]) -> list[dict]:
        text = next(d for d in dokument if d["tillval_id"] == tillval_id)
        text["beskrivning"] = {"sv": beskrivning}
        return dokument

    return andra


@pytest.mark.scenario("001", "us1_s12")
def test_us1_s12_platshallaren_fylls_i_i_tillvalets_beskrivning(tmp_path: Path) -> None:
    """Topparna kostar 1 250 kr inklusive moms (US1-1)."""
    andring = _med_tillvalstext("toppar", "Toppar för {pris:tillval.toppar}.")
    dist = _bygg_med_andrad_fil(tmp_path, "tillval_text.json", andring)

    assert "Toppar för 1 250 kr." in _html(dist / PRIS_OCH_BOKA)


@pytest.mark.scenario("001", "us1_s12")
@pytest.mark.parametrize("fel_form", FEL_FORMER)
def test_us1_s12_bygget_stoppas_vid_platshallare_med_fel_form_i_tillvalets_beskrivning(
    fel_form: str, tmp_path: Path
) -> None:
    andring = _med_tillvalstext("toppar", f"Toppar för {fel_form}.")

    with pytest.raises(FelIInnehall, match=_fel_form(fel_form)):
        _bygg_med_andrad_fil(tmp_path, "tillval_text.json", andring)


@pytest.mark.scenario("001", "us1_s12")
def test_us1_s12_bygget_stoppas_nar_platshallaren_gor_tillvalets_beskrivning_for_lang(
    tmp_path: Path,
) -> None:
    andring = _med_tillvalstext("toppar", TILLVALSTEXT_SOM_BLIR_FOR_LANG)

    meddelande = _fel_vid_bygget(tmp_path, "tillval_text.json", andring)

    assert "{foretag:f_skatt}" in meddelande
    assert "toppar" in meddelande


# --- Okända sorter och platshållare i alternativtexten (T340, contracts/innehallsmodell.md) ----
# Allt med formen `{<sort>:<namn>}` och en annan sort än pris, kontakt och foretag ger fel som en
# okänd platshållare. I bildernas alternativtext får platshållare inte stå (agentgranskningen av
# #175).

OKANDA_SORTER = ["{pirs:grundpaket}", "{kontakt_svarstid:x}"]
TITEL_SOM_AR_FOR_LANG = "Om DJ Piggvar och företaget bakom musiken i Östergötland {pirs:grundpaket}"
"""74 tecken. Sidans titel får ha 1–60."""


def _okand_platshallare(platshallare: str) -> str:
    return re.escape(f"Okänd platshållare {platshallare}")


def _med_bild(sid_id: str, alt: str) -> Andring:
    """Byter alternativtexten i sidans bild."""

    def andra(dokument: list[dict]) -> list[dict]:
        sida = next(d for d in dokument if d["id"] == sid_id)
        sida["bild"] = {"fil": "start-hero", "alt": {"sv": alt}}
        return dokument

    return andra


def _med_foto(tillval_id: str, alt: str) -> Andring:
    """Ger tillvalstexten ett foto med alternativtexten."""

    def andra(dokument: list[dict]) -> list[dict]:
        text = next(d for d in dokument if d["tillval_id"] == tillval_id)
        text["foto"] = {"fil": "start-hero", "alt": {"sv": alt}}
        return dokument

    return andra


@pytest.mark.scenario("001", "us3_s1")
@pytest.mark.parametrize("platshallare", OKANDA_SORTER)
def test_us3_s1_bygget_stoppas_vid_okand_sort_i_sidans_titel(
    platshallare: str, tmp_path: Path
) -> None:
    andring = _med_text("om-oss", ("titel",), f"Om oss {platshallare}")

    with pytest.raises(FelIInnehall, match=_okand_platshallare(platshallare)):
        _bygg_med_andrad_fil(tmp_path, "sida.json", andring)


@pytest.mark.scenario("001", "us3_s1")
def test_us3_s1_bygget_stoppas_vid_for_lang_titel_med_okand_sort(tmp_path: Path) -> None:
    andring = _med_text("om-oss", ("titel",), TITEL_SOM_AR_FOR_LANG)

    with pytest.raises(FelIInnehall):
        _bygg_med_andrad_fil(tmp_path, "sida.json", andring)


@pytest.mark.scenario("001", "us3_s7")
@pytest.mark.parametrize("platshallare", OKANDA_SORTER)
def test_us3_s7_bygget_stoppas_vid_okand_sort_i_svaret(platshallare: str, tmp_path: Path) -> None:
    with pytest.raises(FelIInnehall, match=_okand_platshallare(platshallare)):
        _bygg_med_andrade_fragor(tmp_path, _med_svar(f"Det kostar {platshallare}."))


@pytest.mark.scenario("001", "us3_s7")
@pytest.mark.parametrize("fel_form", ["{Pirs:x}", "{pirs :x}"])
def test_us3_s7_bygget_stoppas_vid_okand_sort_med_fel_form_i_svaret(
    fel_form: str, tmp_path: Path
) -> None:
    """En okänd sort med versaler eller mellanslag publiceras inte som rå text (T342)."""
    with pytest.raises(FelIInnehall, match=_fel_form(fel_form)):
        _bygg_med_andrade_fragor(tmp_path, _med_svar(f"Det kostar {fel_form}."))


@pytest.mark.scenario("001", "us3_s1")
def test_us3_s1_bygget_stoppas_vid_platshallare_i_bildens_alternativtext(tmp_path: Path) -> None:
    andring = _med_bild("start", "DJ Piggvar vid DJ-bordet, grundpaket för {pris:grundpaket}")

    with pytest.raises(FelIInnehall, match="Alternativtext"):
        _bygg_med_andrad_fil(tmp_path, "sida.json", andring)


@pytest.mark.scenario("001", "us1_s12")
def test_us1_s12_bygget_stoppas_vid_platshallare_i_fotots_alternativtext(tmp_path: Path) -> None:
    andring = _med_foto("toppar", "Två toppar på stativ, {pris:tillval.toppar}")

    with pytest.raises(FelIInnehall, match=r"toppar.*Alternativtext"):
        _bygg_med_andrad_fil(tmp_path, "tillval_text.json", andring)


# --- Områdessidorna och bokningsvillkoren (T343, skiva C, FR-046, FR-048, research R26) -------

OMRADEN = ["linkoping-och-ostergotland", "goteborgsregionen"]
"""Områdenas fasta id (contracts/innehallsmodell.md, `omrade`), två sedan 2026-12-23 (FR-046,
research R54 punkt 10)."""
OMRADESSIDOR = {
    "linkoping-och-ostergotland": "dj-linkoping-och-ostergotland",
    "goteborgsregionen": "dj-goteborg",
}


def _med_kort_omradestext(omrade_id: str) -> Andring:
    """Ger områdets dokument en egen text på ett tjugotal ord, långt under 250 (research R26)."""

    def andra(dokument: list[dict]) -> list[dict]:
        omrade = next(d for d in dokument if d["id"] == omrade_id)
        omrade["ingress"] = {"sv": "DJ för fester i området."}
        omrade["sektioner"] = [
            {"rubrik": {"sv": "Om området"}, "stycken": [{"sv": "Vi spelar gärna här."}]}
        ]
        omrade["lokalt"] = {"sv": "Vi har spelat på flera ställen i området."}
        return dokument

    return andra


@pytest.mark.scenario("001", "us3_s6")
@pytest.mark.parametrize("omrade_id", OMRADEN)
def test_us3_s6_bygget_stoppas_nar_en_omradessida_har_under_250_ord(
    omrade_id: str, tmp_path: Path
) -> None:
    meddelande = _fel_vid_bygget(tmp_path, "omrade.json", _med_kort_omradestext(omrade_id))

    assert omrade_id in meddelande
    assert "250" in meddelande


@pytest.mark.scenario("001", "us3_s6")
@pytest.mark.parametrize("sokvag", [("ingress",), ("lokalt",)])
def test_us3_s6_platshallaren_fylls_i_i_omradets_text(sokvag: Sokvag, tmp_path: Path) -> None:
    """Områdessidornas textfält fylls i som sidornas (T092, contracts/innehallsmodell.md)."""
    omrade = "linkoping-och-ostergotland"
    andring = _med_text(omrade, sokvag, "Vi svarar oftast inom {kontakt:svarstid}.")
    dist = _bygg_med_andrad_fil(tmp_path, "omrade.json", andring)

    assert f"Vi svarar oftast inom {SVARSTID}." in _html(dist / OMRADESSIDOR[omrade] / "index.html")


def _ersatt_med(villkor: dict) -> Callable[[dict], dict]:
    """Byter hela dokumentet i bokningsvillkor.json, som är ett enda dokument."""
    return lambda _dokument: villkor


@pytest.mark.parametrize(
    "villkor",
    [
        pytest.param({"galler_fran": "2026-11-02"}, id="utan_text"),
        pytest.param({"galler_fran": "2026-11-02", "text": {"sv": ""}}, id="tom_text"),
        pytest.param({"galler_fran": "2026-11-02", "text": {"sv": "  \n "}}, id="bara_blanktecken"),
    ],
)
def test_fr_048_bygget_stoppas_nar_bokningsvillkoren_saknar_text(
    villkor: dict, tmp_path: Path
) -> None:
    """Fältet `text` är obligatoriskt, och felet nämner dokumentet och fältets svenska
    etikett (contracts/innehallsmodell.md, `bokningsvillkor`)."""
    with pytest.raises(FelIInnehall) as fel:
        _bygg_med_andrad_fil(tmp_path, "bokningsvillkor.json", _ersatt_med(villkor))

    assert "bokningsvillkor" in str(fel.value).lower()
    assert "Text" in str(fel.value)


# --- Grundpaketet och tillvalen på Utrustning (T345, FR-050, US3-13, research R55) -------------
# Grundpaketet har en egen tillvalstext med id:t `grundpaket` (contracts/innehallsmodell.md,
# `tillval_text`). Felet nämner tillvalet och fältets svenska etikett, "Beskrivning".


def _utan_tillvalstext(tillval_id: str) -> Andring:
    return lambda dokument: [d for d in dokument if d["tillval_id"] != tillval_id]


def _med_tillvalstext_utan_beskrivning(tillval_id: str) -> Andring:
    """Tillvalstexten för tillvalet, utan fältet beskrivning."""

    def andra(dokument: list[dict]) -> list[dict]:
        utan_beskrivning = {"tillval_id": tillval_id, "uppdaterad": "2026-12-21"}
        return [*_utan_tillvalstext(tillval_id)(dokument), utan_beskrivning]

    return andra


@pytest.mark.scenario("001", "us3_s13")
def test_us3_s13_bygget_stoppas_nar_grundpaketet_saknar_text(tmp_path: Path) -> None:
    with pytest.raises(FelIInnehall, match="grundpaket"):
        _bygg_med_andrad_fil(tmp_path, "tillval_text.json", _utan_tillvalstext("grundpaket"))


@pytest.mark.scenario("001", "us3_s13")
@pytest.mark.parametrize("tillval_id", ["grundpaket", "toppar", "rokmaskin"])
def test_us3_s13_bygget_stoppas_nar_beskrivningen_saknas(tillval_id: str, tmp_path: Path) -> None:
    andring = _med_tillvalstext_utan_beskrivning(tillval_id)

    with pytest.raises(FelIInnehall, match=rf"{tillval_id}.*Beskrivning"):
        _bygg_med_andrad_fil(tmp_path, "tillval_text.json", andring)


# --- Fakta (T345, FR-051, research R55, contracts/innehallsmodell.md, `fakta`) ------------------
# Ögonblicksbilden har inget fakta-innehåll förrän det finns verkliga uppgifter (research R55).
# Testerna skriver en egen fakta.json i kopian av ögonblicksbilden. Uppgifterna där är testdata,
# inte innehåll. Siffrorna och logotyperna visas med designsystemets Facts (`.dp-facts` och
# `.dp-logos`) på Start och Om oss (FR-051).

KUND = "Exempelkunden AB"
LOGOTYPENS_ALT = "Exempelkundens logotyp"
SIFFRANS_ETIKETT = "bröllop sedan 2015"
SIDOR_MED_FAKTA = [Path("index.html"), Path("om-oss") / "index.html"]
FAKTA_UTAN_INNEHALL = {"uppdaterad": "2026-12-21", "siffror": [], "kunder": []}


def _fakta(tillstand: bool) -> dict:
    return {
        "uppdaterad": "2026-12-21",
        "siffror": [{"varde": "120", "etikett": {"sv": SIFFRANS_ETIKETT}}],
        "kunder": [
            {
                "namn": KUND,
                "logotyp": {"fil": "start-hero", "alt": {"sv": LOGOTYPENS_ALT}},
                "tillstand": tillstand,
            }
        ],
    }


def _bygg_med_fakta(tmp_path: Path, fakta: dict) -> Path:
    return _bygg_med_fil(tmp_path, "fakta.json", fakta)


def test_fr_051_bygget_stoppas_nar_en_kund_i_fakta_saknar_tillstand(tmp_path: Path) -> None:
    with pytest.raises(FelIInnehall) as fel:
        _bygg_med_fakta(tmp_path, _fakta(tillstand=False))

    assert KUND in str(fel.value)
    assert "Tillstånd" in str(fel.value)


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_felet_om_tillstandet_borjar_med_kundens_namn(tmp_path: Path) -> None:
    """Felet börjar med dokumentets namn (T379, contracts/innehallsmodell.md, *Vad bygget
    hämtar*)."""
    with pytest.raises(FelIInnehall) as fel:
        _bygg_med_fakta(tmp_path, _fakta(tillstand=False))

    assert str(fel.value).startswith(f"Kunden '{KUND}': Tillstånd måste vara sant")


@pytest.mark.parametrize("sida", SIDOR_MED_FAKTA, ids=str)
def test_fr_051_sidan_visar_fakta_och_kunden_med_tillstand(sida: Path, tmp_path: Path) -> None:
    text = _html(_bygg_med_fakta(tmp_path, _fakta(tillstand=True)) / sida)

    assert "dp-facts" in text
    assert SIFFRANS_ETIKETT in text
    assert f'alt="{LOGOTYPENS_ALT}"' in text


@pytest.mark.parametrize("sida", SIDOR_MED_FAKTA, ids=str)
def test_fr_051_sidan_visar_inte_fakta_utan_fakta_dokument(sida: Path, tmp_path: Path) -> None:
    """Ögonblicksbilden har ingen fakta.json (research R55)."""
    text = _html(_bygg_med_andrad_fil(tmp_path, "sida.json", lambda sidor: sidor) / sida)

    assert "dp-facts" not in text
    assert "dp-logos" not in text


@pytest.mark.parametrize("sida", SIDOR_MED_FAKTA, ids=str)
def test_fr_051_sidan_visar_inte_fakta_med_tomma_listor(sida: Path, tmp_path: Path) -> None:
    text = _html(_bygg_med_fakta(tmp_path, FAKTA_UTAN_INNEHALL) / sida)

    assert "dp-facts" not in text
    assert "dp-logos" not in text
