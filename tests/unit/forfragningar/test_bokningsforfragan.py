"""Aggregatet Bokningsforfragan och händelsen ForfraganMottagen (T061, data-model §5a och §5b).

Ett test per invariant. Ett objekt som bryter mot en invariant går inte att skapa.
"""

import dataclasses
from datetime import UTC, date, datetime, time, timedelta, timezone
from typing import Any

import pytest

from djpiggvar.forfragningar import (
    Bokningsforfragan,
    Eventuppgifter,
    Faktureringsuppgifter,
    ForfraganMottagen,
    Forfragningsuppgifter,
    Kontaktuppgifter,
    OgiltigBokningsforfragan,
    OmraknatPris,
    Referens,
)
from djpiggvar.gemensamt.doman.organisationsnummer import Organisationsnummer
from djpiggvar.prissattning import Prisforfragan, Prisforslag

REFERENS = Referens("DP-7K3M9Q")
SKAPAD = datetime(2027, 3, 1, 12, 30, tzinfo=UTC)
PRIVAT = Kontaktuppgifter(
    namn="Testa Testsson", epost="testa@exempel.se", telefon="070-123 45 67", kundtyp="privat"
)
FORETAG = dataclasses.replace(PRIVAT, kundtyp="foretag")
FAKTURERING = Faktureringsuppgifter(
    foretagsnamn="Testbolaget AB",
    organisationsnummer=Organisationsnummer("556677-8899"),
    fakturaadress="Box 1, 581 01 Linköping",
    fakturareferens=None,
    faktura_epost=None,
)
RADERA_EFTER_2028_06_12 = 1844373600
"""2028-06-12 00:00 i Stockholm (sommartid, UTC+2) = 2028-06-11 22:00 UTC."""


def _event(forfragan: Prisforfragan, **andringar: Any) -> Eventuppgifter:
    event = Eventuppgifter.fran_prisforfragan(
        forfragan, adress="Storgatan 1, Linköping", antal_gaster=80, fritext=None
    )
    return dataclasses.replace(event, **andringar)


def _ta_emot(
    prisforfragan: Prisforfragan,
    prisforslag: Prisforslag,
    skapad: datetime = SKAPAD,
    **andringar: Any,
) -> tuple[Bokningsforfragan, ForfraganMottagen]:
    """Tar emot en giltig förfrågan. Ändra enskilda uppgifter eller prisversionen med nyckelord."""
    uppgifter = Forfragningsuppgifter(
        kontakt=andringar.get("kontakt", PRIVAT),
        fakturering=andringar.get("fakturering"),
        event=andringar.get("event", _event(prisforfragan)),
        samtycke=andringar.get("samtycke", True),
    )
    pris = OmraknatPris(
        prisforfragan=prisforfragan,
        prisforslag=prisforslag,
        gallande_prisversion=andringar.get("gallande_prisversion", prisforslag.prisversion),
    )
    return Bokningsforfragan.ta_emot(
        referens=REFERENS, skapad=skapad, uppgifter=uppgifter, pris=pris
    )


def test_ta_emot_ger_en_forfragan_med_omraknat_pris(
    prisforfragan: Prisforfragan, prisforslag: Prisforslag
) -> None:
    forfragan, _ = _ta_emot(prisforfragan, prisforslag)

    assert forfragan.referens == REFERENS
    assert forfragan.fakturering is None
    assert forfragan.skapad == SKAPAD
    assert forfragan.kontakt == PRIVAT
    assert forfragan.event == _event(prisforfragan)
    assert forfragan.prisforslag == prisforslag


def test_ta_emot_ger_handelsen_forfragan_mottagen(
    prisforfragan: Prisforfragan, prisforslag: Prisforslag
) -> None:
    _, handelse = _ta_emot(prisforfragan, prisforslag)

    assert handelse == ForfraganMottagen(referens=REFERENS, tidpunkt=SKAPAD)


def test_handelsen_innehaller_inga_personuppgifter() -> None:
    assert [falt.name for falt in dataclasses.fields(ForfraganMottagen)] == [
        "referens",
        "tidpunkt",
    ]


# Invariant 1: kundtyp foretag ⇔ fakturering finns.


def test_invariant_1_foretag_har_faktureringsuppgifter(
    prisforfragan: Prisforfragan, prisforslag: Prisforslag
) -> None:
    forfragan, _ = _ta_emot(prisforfragan, prisforslag, kontakt=FORETAG, fakturering=FAKTURERING)

    assert forfragan.fakturering == FAKTURERING


def test_invariant_1_foretag_utan_faktureringsuppgifter_gar_inte(
    prisforfragan: Prisforfragan, prisforslag: Prisforslag
) -> None:
    with pytest.raises(OgiltigBokningsforfragan, match="fakturering"):
        _ta_emot(prisforfragan, prisforslag, kontakt=FORETAG)


def test_invariant_1_privatperson_har_aldrig_faktureringsuppgifter(
    prisforfragan: Prisforfragan, prisforslag: Prisforslag
) -> None:
    with pytest.raises(OgiltigBokningsforfragan, match="fakturering"):
        _ta_emot(prisforfragan, prisforslag, fakturering=FAKTURERING)


# Invariant 2: prisförslaget är räknat med de gällande prisreglerna.


def test_invariant_2_prisforslag_med_annan_prisversion_gar_inte(
    prisforfragan: Prisforfragan, prisforslag: Prisforslag
) -> None:
    with pytest.raises(OgiltigBokningsforfragan, match="prisversion"):
        _ta_emot(prisforfragan, prisforslag, gallande_prisversion="000000000000")


# Invariant 3: samtycke är sant.


def test_invariant_3_utan_samtycke_gar_inte(
    prisforfragan: Prisforfragan, prisforslag: Prisforslag
) -> None:
    with pytest.raises(OgiltigBokningsforfragan, match="samtycke"):
        _ta_emot(prisforfragan, prisforslag, samtycke=False)


# Invariant 4: radera_efter = eventdatum + 12 månader, 00:00 Europe/Stockholm.


def test_invariant_4_radera_efter_ar_eventdatum_plus_12_manader(
    prisforfragan: Prisforfragan, prisforslag: Prisforslag
) -> None:
    forfragan, _ = _ta_emot(prisforfragan, prisforslag)

    assert forfragan.radera_efter == RADERA_EFTER_2028_06_12


def test_invariant_4_skottdag_raderas_den_28_februari(
    prisforfragan: Prisforfragan, prisforslag: Prisforslag
) -> None:
    skottdag = dataclasses.replace(prisforfragan, datum=date(2028, 2, 29))
    forfragan, _ = _ta_emot(skottdag, prisforslag, event=_event(skottdag))

    # 2029-02-28 00:00 i Stockholm (vintertid, UTC+1) = 2029-02-27 23:00 UTC.
    assert forfragan.radera_efter == 1866927600


def test_invariant_4_radera_efter_kan_inte_anges_utifran(
    prisforfragan: Prisforfragan, prisforslag: Prisforslag
) -> None:
    forfragan, _ = _ta_emot(prisforfragan, prisforslag)

    with pytest.raises(OgiltigBokningsforfragan, match="radera_efter"):
        dataclasses.replace(forfragan, radera_efter=RADERA_EFTER_2028_06_12 + 1)


# Invariant 5: mejlutskicken börjar som vantar.


def test_invariant_5_mejlen_vantar_och_inga_forsok_ar_gjorda(
    prisforfragan: Prisforfragan, prisforslag: Prisforslag
) -> None:
    forfragan, _ = _ta_emot(prisforfragan, prisforslag)

    assert forfragan.mejl_dj == "vantar"
    assert forfragan.mejl_besokare == "vantar"
    assert forfragan.forsok == 0


# Invariant 6: eventet och prisförfrågan har samma datum, timmar, postnummer och tillval.


@pytest.mark.parametrize(
    "andring",
    [
        {"eventtyp": "brollop"},
        {"datum": date(2027, 6, 13)},
        {"starttid": time(21, 0)},
        {"timmar": 4},
        {"postnummer": "602 22"},
        {"tillval": frozenset({"toppar"})},
    ],
)
def test_invariant_6_eventet_maste_vara_det_priset_raknades_for(
    prisforfragan: Prisforfragan, prisforslag: Prisforslag, andring: dict[str, Any]
) -> None:
    with pytest.raises(OgiltigBokningsforfragan, match="event"):
        _ta_emot(prisforfragan, prisforslag, event=_event(prisforfragan, **andring))


# Tidpunkten sparas i UTC (data-model §5).


@pytest.mark.parametrize(
    "skapad",
    [
        datetime(2027, 3, 1, 12, 30),
        datetime(2027, 3, 1, 13, 30, tzinfo=timezone(timedelta(hours=1))),
    ],
)
def test_skapad_maste_vara_i_utc(
    prisforfragan: Prisforfragan, prisforslag: Prisforslag, skapad: datetime
) -> None:
    with pytest.raises(OgiltigBokningsforfragan, match="UTC"):
        _ta_emot(prisforfragan, prisforslag, skapad=skapad)
