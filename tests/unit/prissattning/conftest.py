"""Gemensamma fixturer för prissättningens tester.

Prisreglerna är de riktiga i config/prisregler.toml, så att varje prisändring testas
(FR-011). Kommunkopplingen är en liten tabell med postnumren från research R8, så att
testerna inte beror på den genererade filen data/postnummer.json.
"""

from collections.abc import Callable
from datetime import date, time
from pathlib import Path

import pytest

from djpiggvar.prissattning.adaptrar.toml_prisregler import las_prisregler
from djpiggvar.prissattning.doman.kommuner import OKAND_KOMMUN, Kommunkoppling
from djpiggvar.prissattning.doman.modeller import Prisforfragan
from djpiggvar.prissattning.doman.regler import Prisregler

PROJEKTROT = Path(__file__).resolve().parents[3]
PRISREGLER = PROJEKTROT / "config" / "prisregler.toml"
IDAG = date(2027, 3, 1)

# Kontrollerade exempel i research R8.
POSTNUMMER = {
    "58222": "0580",  # Linköping
    "60222": "0581",  # Norrköping
    "43130": "1481",  # Mölndal
    "41105": "1480",  # Göteborg
    "43430": "1384",  # Kungsbacka (Göteborgsregionen)
    "11120": "0180",  # Stockholm
    "99999": OKAND_KOMMUN,  # giltigt postnummer utan känd kommun
}

Fraga = Callable[..., Prisforfragan]


@pytest.fixture
def idag() -> date:
    """Testernas "i dag" i Europe/Stockholm."""
    return IDAG


@pytest.fixture(scope="session")
def regler() -> Prisregler:
    return las_prisregler(PRISREGLER)


@pytest.fixture(scope="session")
def kommuner() -> Kommunkoppling:
    return Kommunkoppling(POSTNUMMER)


@pytest.fixture
def fraga() -> Fraga:
    """Skapar en giltig prisförfrågan. Ändra enskilda fält med nyckelord."""

    def skapa(**andringar: object) -> Prisforfragan:
        falt: dict[str, object] = {
            "eventtyp": "privatfest",
            "datum": date(2027, 6, 12),
            "starttid": time(20, 0),
            "timmar": 3,
            "postnummer": "58222",
            "tillval": frozenset[str](),
        }
        falt.update(andringar)
        return Prisforfragan(**falt)  # type: ignore[arg-type]

    return skapa
