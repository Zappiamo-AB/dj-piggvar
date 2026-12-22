"""Eventtypsregler: prisregler som skiljer sig för en eventtyp (spec revision 12, FR-011,
FR-060, research R52, data-model §1 *Eventtypsregler*, T326).

Valideringen av `eventtypsregler` i prisreglerna och grenarna i kontrollen och beräkningen
som scenarierna US1-14 och US1-15 inte når. Scenarierna själva prövas i test_acceptans_us1.py.
"""

import copy
import json
import tomllib
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.prissattning.adaptrar.toml_prisregler import prisregler_fran_data
from djpiggvar.prissattning.doman.berakna import berakna_prisforslag
from djpiggvar.prissattning.doman.kommuner import Kommunkoppling
from djpiggvar.prissattning.doman.kontroll import kontrollera_forfragan
from djpiggvar.prissattning.doman.modeller import Faltfel, Prisforfragan, Prisforslag
from djpiggvar.prissattning.doman.regler import FelIPrisreglerna, Prisregler

Fraga = Callable[..., Prisforfragan]
PROJEKTROT = Path(__file__).resolve().parents[3]
PRISREGLER = PROJEKTROT / "config" / "prisregler.toml"
SCHEMA = (
    PROJEKTROT / "specs" / "001-webbplats-pris-bokning" / "contracts" / "prisregler.schema.json"
)

# Text-id ordagrant ur data-model §1 och kontraktets exempel.
GRUNDPAKET_KLUBB = "prisrader.grundpaket_klubb"
IGNORERADE_KLUBB = "pris.tillval_ingar_inte_klubb"
ALLA_TILLVAL = [
    "toppar",
    "baslada",
    "discoljus",
    "stroboskop",
    "mikrofon",
    "mixer",
    "silent_disco",
    "rokmaskin",
]


@pytest.fixture
def data() -> dict[str, Any]:
    """En egen kopia av de riktiga prisreglerna, utan eventtypsregler, som testet sätter."""
    innehall = copy.deepcopy(tomllib.loads(PRISREGLER.read_text(encoding="utf-8")))
    innehall.pop("eventtypsregler", None)
    return innehall


def _klubb(**falt: object) -> dict[str, object]:
    """Regler för klubb som i data-model §1, med de fält som testet ändrar."""
    regel: dict[str, object] = {
        "tillval": [],
        "text_id_grundpaket": GRUNDPAKET_KLUBB,
        "text_id_ignorerade_tillval": IGNORERADE_KLUBB,
    }
    regel.update(falt)
    return regel


def _regler_med(data: dict[str, Any], eventtypsregler: dict[str, Any]) -> Prisregler:
    data["eventtypsregler"] = eventtypsregler
    return prisregler_fran_data(data, prisversion="test")


def _underkanns(data: dict[str, Any], eventtypsregler: object, orsak: str) -> None:
    data["eventtypsregler"] = eventtypsregler
    with pytest.raises(FelIPrisreglerna, match=orsak):
        prisregler_fran_data(data, prisversion="test")


# --- De riktiga prisreglerna -------------------------------------------------------------


def test_de_riktiga_prisreglerna_har_texterna_for_klubb(regler: Prisregler) -> None:
    assert {GRUNDPAKET_KLUBB, IGNORERADE_KLUBB} <= regler.text_id()


def test_kontraktets_exempel_har_eventtypsregler_for_klubb() -> None:
    exempel = json.loads(SCHEMA.read_text(encoding="utf-8"))["examples"][0]
    regler = prisregler_fran_data(exempel, prisversion="exempel")
    assert {GRUNDPAKET_KLUBB, IGNORERADE_KLUBB} <= regler.text_id()


# --- Valideringen --------------------------------------------------------------------------


def test_eventtypsregler_for_en_eventtyp_som_inte_finns_underkanns(data: dict[str, Any]) -> None:
    _underkanns(data, {"disco": _klubb()}, "disco")


def test_eventtypsregler_med_ett_okant_tillval_underkanns(data: dict[str, Any]) -> None:
    _underkanns(data, {"klubb": _klubb(tillval=["subwoofer"])}, "subwoofer")


def test_tillval_vars_krav_saknas_i_listan_underkanns(data: dict[str, Any]) -> None:
    """Baslådan kräver toppar, så toppar måste också finnas för eventtypen."""
    _underkanns(data, {"klubb": _klubb(tillval=["baslada"])}, "baslada")


def test_tillval_med_sitt_krav_i_listan_godkanns(data: dict[str, Any]) -> None:
    _regler_med(data, {"klubb": _klubb(tillval=["toppar", "baslada"])})


@pytest.mark.parametrize("tillval", [[], ["toppar"]], ids=["tom", "nagra"])
def test_tillval_som_inte_ar_alla_kraver_text_id_ignorerade_tillval(
    data: dict[str, Any], tillval: list[str]
) -> None:
    regel = _klubb(tillval=tillval)
    del regel["text_id_ignorerade_tillval"]
    _underkanns(data, {"klubb": regel}, "text_id_ignorerade_tillval")


def test_alla_tillval_kraver_inget_text_id_ignorerade_tillval(data: dict[str, Any]) -> None:
    _regler_med(data, {"klubb": {"tillval": ALLA_TILLVAL}})


def test_eventtypsregler_utan_tillval_kraver_inget_text_id_ignorerade_tillval(
    data: dict[str, Any],
) -> None:
    _regler_med(data, {"klubb": {"text_id_grundpaket": GRUNDPAKET_KLUBB}})


def test_samma_tillval_tva_ganger_underkanns(data: dict[str, Any]) -> None:
    _underkanns(data, {"klubb": _klubb(tillval=["toppar", "toppar"])}, "toppar")


def test_okant_falt_i_eventtypsregler_underkanns(data: dict[str, Any]) -> None:
    _underkanns(
        data, {"klubb": _klubb(grundpaket_ingar=["prisrader.ingar_dj"])}, "grundpaket_ingar"
    )


@pytest.mark.parametrize(
    ("eventtypsregler", "orsak"),
    [
        (["klubb"], "eventtypsregler.*tabell"),
        ({"klubb": []}, "klubb"),
        ({"klubb": _klubb(tillval="toppar")}, "tillval"),
        ({"klubb": _klubb(text_id_grundpaket=5)}, "text_id_grundpaket"),
        ({"klubb": _klubb(text_id_ignorerade_tillval="")}, "text_id_ignorerade_tillval"),
    ],
    ids=["inte_tabell", "regel_inte_tabell", "tillval_inte_lista", "text_inte_text", "tom_text"],
)
def test_eventtypsregler_med_fel_form_underkanns(
    data: dict[str, Any], eventtypsregler: object, orsak: str
) -> None:
    _underkanns(data, eventtypsregler, orsak)


@pytest.mark.parametrize(
    "falt", ["text_id_grundpaket", "text_id_ignorerade_tillval"], ids=["grundpaket", "ignorerade"]
)
def test_text_id_i_eventtypsregler_som_saknas_i_sprakfilen_rapporteras(
    data: dict[str, Any], falt: str
) -> None:
    regler = _regler_med(data, {"klubb": _klubb(**{falt: "pris.finns_inte"})})

    def finns_utom_den_nya(text_id: str) -> bool:
        return text_id != "pris.finns_inte"

    assert regler.saknade_text_id(finns_utom_den_nya) == ["pris.finns_inte"]


# --- Kontrollen och beräkningen ------------------------------------------------------------


def _forslag(
    regler: Prisregler, kommuner: Kommunkoppling, forfragan: Prisforfragan, idag: date
) -> Prisforslag:
    """Prisförslaget för en förfrågan som kontrollen godkänner."""
    assert kontrollera_forfragan(regler, kommuner, forfragan, idag) == ()
    return berakna_prisforslag(regler, kommuner, forfragan)


def _tillvalsrader(forslag: Prisforslag) -> list[str]:
    return [rad.id for rad in forslag.rader if rad.typ == "tillval"]


def test_eventtyp_utan_egna_regler_foljer_de_gemensamma(
    regler: Prisregler, kommuner: Kommunkoppling, fraga: Fraga, idag: date
) -> None:
    forfragan = fraga(eventtyp="privatfest", tillval=frozenset({"toppar"}))
    forslag = _forslag(regler, kommuner, forfragan, idag)
    assert forslag.rader[0].text_id == "prisrader.grundpaket"
    assert _tillvalsrader(forslag) == ["toppar"]
    assert forslag.ignorerade_tillval == ()


def test_baslada_utan_toppar_for_klubb_ignoreras_utan_fel(
    regler: Prisregler, kommuner: Kommunkoppling, fraga: Fraga, idag: date
) -> None:
    forfragan = fraga(eventtyp="klubb", tillval=frozenset({"baslada"}))
    forslag = _forslag(regler, kommuner, forfragan, idag)
    assert _tillvalsrader(forslag) == []
    assert forslag.ignorerade_tillval == ("baslada",)
    assert forslag.summa_inkl_moms == 4000


def test_tillval_utan_pris_for_klubb_ger_ingen_kompletterande_offert(
    regler: Prisregler, kommuner: Kommunkoppling, fraga: Fraga, idag: date
) -> None:
    forfragan = fraga(eventtyp="klubb", tillval=frozenset({"rokmaskin", "silent_disco"}))
    forslag = _forslag(regler, kommuner, forfragan, idag)
    assert forslag.exklusive_tillval == ()
    assert not forslag.kraver_kompletterande_offert
    assert set(forslag.ignorerade_tillval) == {"rokmaskin", "silent_disco"}


def test_bara_tillvalen_som_inte_finns_for_eventtypen_ignoreras(
    data: dict[str, Any], kommuner: Kommunkoppling, fraga: Fraga, idag: date
) -> None:
    regler = _regler_med(data, {"brollop": _klubb(tillval=["toppar", "baslada"])})
    forfragan = fraga(eventtyp="brollop", tillval=frozenset({"toppar", "mikrofon"}))
    forslag = _forslag(regler, kommuner, forfragan, idag)
    assert _tillvalsrader(forslag) == ["toppar"]
    assert forslag.ignorerade_tillval == ("mikrofon",)
    assert forslag.summa_inkl_moms == 5250


def test_krav_kontrolleras_for_tillval_som_finns_for_eventtypen(
    data: dict[str, Any], kommuner: Kommunkoppling, fraga: Fraga, idag: date
) -> None:
    regler = _regler_med(data, {"brollop": _klubb(tillval=["toppar", "baslada"])})
    forfragan = fraga(eventtyp="brollop", tillval=frozenset({"baslada"}))
    fel = kontrollera_forfragan(regler, kommuner, forfragan, idag)
    assert fel == (Faltfel("tillval", "fel.kraver.baslada"),)


def test_egen_radtext_for_grundpaketet_utan_tillvalslista_behaller_tillvalen(
    data: dict[str, Any], kommuner: Kommunkoppling, fraga: Fraga, idag: date
) -> None:
    regler = _regler_med(data, {"student": {"text_id_grundpaket": GRUNDPAKET_KLUBB}})
    forfragan = fraga(eventtyp="student", tillval=frozenset({"toppar"}))
    forslag = _forslag(regler, kommuner, forfragan, idag)
    grundpaket = forslag.rader[0]
    assert (grundpaket.text_id, grundpaket.belopp_inkl_moms) == (GRUNDPAKET_KLUBB, 4000)
    assert _tillvalsrader(forslag) == ["toppar"]
    assert forslag.ignorerade_tillval == ()


def test_tillvalslista_utan_egen_radtext_behaller_grundpaketets_text(
    data: dict[str, Any], kommuner: Kommunkoppling, fraga: Fraga, idag: date
) -> None:
    regel = {"tillval": [], "text_id_ignorerade_tillval": IGNORERADE_KLUBB}
    regler = _regler_med(data, {"klubb": regel})
    forslag = _forslag(regler, kommuner, fraga(eventtyp="klubb"), idag)
    assert forslag.rader[0].text_id == "prisrader.grundpaket"
