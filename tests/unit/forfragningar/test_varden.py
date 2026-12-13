"""Värdeobjekten kontrollerar sig själva när de skapas (T064, data-model §5, research R28).

HTTP-adaptern ger fel per fält innan värdeobjekten skapas. De här testerna visar att ett
värdeobjekt som bryter mot reglerna inte går att skapa ens om någon kringgår adaptern.
"""

import dataclasses
from datetime import date, time
from typing import Any

import pytest

from djpiggvar.forfragningar import Eventuppgifter, Faktureringsuppgifter, Kontaktuppgifter
from djpiggvar.forfragningar.doman.varden import OgiltigUppgift
from djpiggvar.gemensamt.doman.organisationsnummer import Organisationsnummer

KONTAKT = Kontaktuppgifter(
    namn="Testa Testsson", epost="testa@exempel.se", telefon="070-123 45 67", kundtyp="privat"
)
FAKTURERING = Faktureringsuppgifter(
    foretagsnamn="Testbolaget AB",
    organisationsnummer=Organisationsnummer("556677-8899"),
    fakturaadress="Box 1, 581 01 Linköping",
    fakturareferens="Projekt 42",
    faktura_epost="faktura@exempel.se",
)
EVENT = Eventuppgifter(
    eventtyp="privatfest",
    datum=date(2027, 6, 12),
    starttid=time(20, 0),
    timmar=3,
    postnummer="582 22",
    tillval=frozenset(),
    adress="Storgatan 1, Linköping",
    antal_gaster=80,
    fritext="Vi vill ha mycket disco.",
)


def _falt_med_fel(objekt: Any, **andring: object) -> str:
    with pytest.raises(OgiltigUppgift) as fangat:
        dataclasses.replace(objekt, **andring)
    return fangat.value.falt


@pytest.mark.parametrize(
    ("falt", "varde"),
    [
        ("namn", ""),
        ("namn", "a" * 101),
        ("epost", "testa@exempel"),
        ("telefon", "070"),
        ("kundtyp", "forening"),
    ],
)
def test_ogiltiga_kontaktuppgifter_gar_inte_att_skapa(falt: str, varde: object) -> None:
    assert _falt_med_fel(KONTAKT, **{falt: varde}) == falt


@pytest.mark.parametrize(
    ("falt", "varde"),
    [
        ("foretagsnamn", " "),
        ("fakturaadress", "a" * 301),
        ("fakturareferens", ""),
        ("faktura_epost", "faktura@"),
    ],
)
def test_ogiltiga_faktureringsuppgifter_gar_inte_att_skapa(falt: str, varde: object) -> None:
    assert _falt_med_fel(FAKTURERING, **{falt: varde}) == falt


@pytest.mark.parametrize(
    ("falt", "varde"),
    [("adress", ""), ("antal_gaster", 0), ("antal_gaster", 2001), ("fritext", "a" * 2001)],
)
def test_ogiltiga_eventuppgifter_gar_inte_att_skapa(falt: str, varde: object) -> None:
    assert _falt_med_fel(EVENT, **{falt: varde}) == falt


def test_valfria_falt_kan_saknas() -> None:
    utan = dataclasses.replace(FAKTURERING, fakturareferens=None, faktura_epost=None)
    assert utan.fakturareferens is None
    assert dataclasses.replace(EVENT, antal_gaster=None, fritext=None).fritext is None


def test_felet_namnger_faltet() -> None:
    assert str(OgiltigUppgift("telefon")) == "Fältet telefon har ett ogiltigt värde."
