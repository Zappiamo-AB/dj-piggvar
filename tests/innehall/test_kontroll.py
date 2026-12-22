"""Byggkontrollerna för eventtyper och vanliga frågor (US3, data-model.md §7, innehallsmodell)."""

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


def _bygg_med_andrad_fil(tmp_path: Path, filnamn: str, andra: Andring) -> Path:
    """Bygger med en ändrad kopia av en fil i ögonblicksbilden och returnerar dist/."""
    katalog = tmp_path / "innehall"
    shutil.copytree(INNEHALL, katalog)
    fil = katalog / filnamn
    fil.write_text(json.dumps(andra(json.loads(fil.read_text(encoding="utf-8")))), encoding="utf-8")
    kor_bygget(
        utkatalog=tmp_path / "dist",
        innehall_katalog=katalog,
        foretag_fil=ROT / "tests" / "data" / "foretag.toml",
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
