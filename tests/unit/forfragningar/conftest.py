"""Gemensamma fixturer för Förfrågningars tester.

Prisförslaget räknas av Prissättning med de riktiga prisreglerna, precis som när en
förfrågan tas emot (FR-014). Testdatan är fiktiv (T019).
"""

from datetime import date, time
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.prissattning import (
    Kommunkoppling,
    Prisforfragan,
    Prisforslag,
    Prisregler,
    berakna_prisforslag,
    las_prisregler,
)

PROJEKTROT = Path(__file__).resolve().parents[3]

GILTIG_PRIVAT: dict[str, Any] = {
    "eventtyp": "privatfest",
    "datum": "2027-06-12",
    "starttid": "20:00",
    "timmar": 3,
    "postnummer": "582 22",
    "tillval": [],
    "namn": "Testa Testsson",
    "epost": "testa@exempel.se",
    "telefon": "070-123 45 67",
    "kundtyp": "privat",
    "adress": "Storgatan 1, Linköping",
    "samtycke": True,
}
"""En giltig förfrågan från en privatperson, som JSON."""

GILTIG_FORETAG: dict[str, Any] = {
    **GILTIG_PRIVAT,
    "eventtyp": "foretagsfest",
    "kundtyp": "foretag",
    "foretagsnamn": "Testbolaget AB",
    "organisationsnummer": "5566778899",
    "fakturaadress": "Box 1, 581 01 Linköping",
    "fakturareferens": "Projekt 42",
    "faktura_epost": "faktura@exempel.se",
}
"""En giltig förfrågan från ett företag, som JSON."""


@pytest.fixture
def privat() -> dict[str, Any]:
    """En kopia av den giltiga förfrågan från en privatperson, som testet får ändra i."""
    return dict(GILTIG_PRIVAT)


@pytest.fixture
def foretag() -> dict[str, Any]:
    """En kopia av den giltiga förfrågan från ett företag, som testet får ändra i."""
    return dict(GILTIG_FORETAG)


@pytest.fixture(scope="session")
def regler() -> Prisregler:
    return las_prisregler(PROJEKTROT / "config" / "prisregler.toml")


@pytest.fixture
def prisforfragan() -> Prisforfragan:
    return Prisforfragan(
        eventtyp="privatfest",
        datum=date(2027, 6, 12),
        starttid=time(20, 0),
        timmar=3,
        postnummer="582 22",
        tillval=frozenset(),
    )


@pytest.fixture
def prisforslag(regler: Prisregler, prisforfragan: Prisforfragan) -> Prisforslag:
    return berakna_prisforslag(regler, Kommunkoppling({"58222": "0580"}), prisforfragan)
