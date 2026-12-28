"""Bygger dist/ från ögonblicksbilden en gång per testkörning (research R15), eller prövar den
redan byggda katalogen i miljövariabeln `SAJT_DIST` (FR-029, T114, `sajtkatalog.py`)."""

import os
import sys
from collections.abc import Callable
from datetime import date, time
from pathlib import Path

import pytest

from djpiggvar.ingangar.bygg import Skripten, kor_bygget
from djpiggvar.prissattning import (
    Prisforfragan,
    Prisforslag,
    berakna_prisforslag,
    las_kommunkoppling,
    las_prisregler,
)

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sajtkatalog import byggd_katalog, foretagets_fil  # noqa: E402

OMRADENAS_POSTNUMMER = {
    "linkoping-och-ostergotland": "59130",
    "goteborgsregionen": "41101",
    "linkoping": "58222",
}
"""Ett postnummer i områdets zon i prisreglerna (research R54 punkt 8 och 10). Sidan för
Linköping och Östergötland räknar med övriga Östergötland (Motala i zonen `ostergotland`),
eftersom resan i Linköping (zonen `linkoping`) ingår. `linkoping` är undantaget, som sidan
också säger något om. Göteborg ligger i `goteborgsregionen`."""
PRISEXEMPLETS_TIMMAR = 4
"""Prisexemplet på en områdessida är grundpaketet och 4 timmar, plus resa (research R26, T092)."""

Prisexempel = Callable[..., Prisforslag]


@pytest.fixture(scope="session")
def dist(tmp_path_factory: pytest.TempPathFactory) -> Path:
    byggd = byggd_katalog(os.environ)
    if byggd is not None:
        return byggd
    utkatalog = tmp_path_factory.mktemp("dist")
    kor_bygget(
        utkatalog=utkatalog,
        innehall_katalog=ROT / "tests" / "data" / "innehall",
        foretag_fil=foretagets_fil(os.environ),
        skripten=Skripten(kompilera_js=False),
    )
    return utkatalog


@pytest.fixture(scope="session")
def html_sidor(dist: Path) -> dict[str, str]:
    return {
        str(fil.relative_to(dist)): fil.read_text(encoding="utf-8")
        for fil in sorted(dist.rglob("*.html"))
    }


@pytest.fixture(scope="session")
def prisexempel() -> Prisexempel:
    """Kalkylatorns prisförslag för ett område med de allmänna prisreglerna, inte klubbens
    (research R54 punkt 8): `prisexempel("linkoping-och-ostergotland")`, eller med tillval
    `prisexempel("goteborgsregionen", frozenset({"toppar"}))`."""
    regler = las_prisregler(ROT / "config" / "prisregler.toml")
    kommuner = las_kommunkoppling(ROT / "data" / "postnummer.json")

    def rakna(omrade: str, tillval: frozenset[str] = frozenset()) -> Prisforslag:
        forfragan = Prisforfragan(
            eventtyp="privatfest",
            datum=date(2027, 6, 12),
            starttid=time(18, 0),
            timmar=PRISEXEMPLETS_TIMMAR,
            postnummer=OMRADENAS_POSTNUMMER[omrade],
            tillval=tillval,
        )
        return berakna_prisforslag(regler, kommuner, forfragan)

    return rakna
