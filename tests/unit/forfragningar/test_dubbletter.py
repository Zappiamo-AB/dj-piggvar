"""Dubblettnyckeln för en bokningsförfrågan (T060, research R5, data-model §6).

Samma förfrågan skickad igen inom 10 minuter är en dubblett och får samma referens. Nyckeln
är SHA-256 av det normaliserade innehållet: e-post, datum, starttid, timmar, postnummer och
tillval. Andra fält, som namn och fritext, ingår inte (research R5).
"""

import dataclasses
from datetime import UTC, date, datetime, time
from typing import Any

import pytest

from djpiggvar.forfragningar import (
    DUBBLETT_TTL_SEKUNDER,
    Eventuppgifter,
    Forfragningsuppgifter,
    Kontaktuppgifter,
    dubblett_radera_efter,
    dubblettnyckel,
)

KONTAKT = Kontaktuppgifter(
    namn="Testa Testsson", epost="testa@exempel.se", telefon="070-123 45 67", kundtyp="privat"
)
EVENT = Eventuppgifter(
    eventtyp="privatfest",
    datum=date(2027, 6, 12),
    starttid=time(20, 0),
    timmar=3,
    postnummer="582 22",
    tillval=frozenset({"toppar", "baslada"}),
    adress="Storgatan 1, Linköping",
    antal_gaster=80,
    fritext=None,
)


def _uppgifter(kontakt: dict[str, Any] | None = None, **event: Any) -> Forfragningsuppgifter:
    """En giltig förfrågan, med ändrade kontaktuppgifter eller eventuppgifter."""
    return Forfragningsuppgifter(
        kontakt=dataclasses.replace(KONTAKT, **(kontakt or {})),
        fakturering=None,
        event=dataclasses.replace(EVENT, **event),
        samtycke=True,
    )


def test_nyckeln_borjar_med_dubblett_och_en_sha256() -> None:
    nyckel = dubblettnyckel(_uppgifter())
    prefix, hash_ = nyckel.split("#")
    assert prefix == "DUBBLETT"
    assert len(hash_) == 64
    assert set(hash_) <= set("0123456789abcdef")


def test_samma_innehall_ger_samma_nyckel() -> None:
    assert dubblettnyckel(_uppgifter()) == dubblettnyckel(_uppgifter())


@pytest.mark.parametrize(
    ("kontakt", "event"),
    [
        ({"epost": "Testa@Exempel.SE"}, {}),
        ({}, {"postnummer": "58222"}),
        ({}, {"tillval": frozenset({"baslada", "toppar"})}),
    ],
    ids=["e-post med versaler", "postnummer utan blanksteg", "tillval i annan ordning"],
)
def test_normaliserat_innehall_ger_samma_nyckel(
    kontakt: dict[str, Any], event: dict[str, Any]
) -> None:
    assert dubblettnyckel(_uppgifter(kontakt, **event)) == dubblettnyckel(_uppgifter())


@pytest.mark.parametrize(
    ("kontakt", "event"),
    [
        ({"epost": "annan@exempel.se"}, {}),
        ({}, {"datum": date(2027, 6, 13)}),
        ({}, {"starttid": time(21, 0)}),
        ({}, {"timmar": 4}),
        ({}, {"postnummer": "602 22"}),
        ({}, {"tillval": frozenset({"toppar"})}),
    ],
    ids=["e-post", "datum", "starttid", "timmar", "postnummer", "tillval"],
)
def test_andrat_innehall_ger_en_ny_nyckel(kontakt: dict[str, Any], event: dict[str, Any]) -> None:
    assert dubblettnyckel(_uppgifter(kontakt, **event)) != dubblettnyckel(_uppgifter())


@pytest.mark.parametrize(
    ("kontakt", "event"),
    [
        ({"namn": "Annan Person"}, {}),
        ({"telefon": "070-999 99 99"}, {}),
        ({}, {"fritext": "Vi vill ha mycket disco."}),
        ({}, {"adress": "Lillgatan 2, Linköping"}),
    ],
    ids=["namn", "telefon", "fritext", "adress"],
)
def test_falt_utanfor_innehallet_paverkar_inte_nyckeln(
    kontakt: dict[str, Any], event: dict[str, Any]
) -> None:
    """Research R5: bara e-post, datum, starttid, timmar, postnummer och tillval ingår."""
    assert dubblettnyckel(_uppgifter(kontakt, **event)) == dubblettnyckel(_uppgifter())


def test_nyckeln_raderas_efter_10_minuter() -> None:
    nu = datetime(2027, 3, 1, 12, 30, tzinfo=UTC)
    assert DUBBLETT_TTL_SEKUNDER == 600
    assert dubblett_radera_efter(nu) == int(nu.timestamp()) + 600
