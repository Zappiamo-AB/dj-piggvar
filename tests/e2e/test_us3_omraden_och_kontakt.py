"""Acceptanstesterna för US3-5 och US3-6 i webbläsaren (T343, skiva C, research R54).

US3-5: besökaren läser sidfoten, ser att DJ Piggvar drivs av bolaget med organisationsnummer
och följer länken till Kontakt, där företagsuppgifterna finns. US3-6: besökaren går från
startsidan till sidan för Norrköping och ser resekostnaden och ett prisexempel inklusive moms
som stämmer med kalkylatorn. Skärmbilderna sparas som bevis i PR:ens granskningsunderlag
(research R30).
"""

import json
from collections.abc import Callable
from datetime import date, time
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from djpiggvar.prissattning import (
    Prisforfragan,
    berakna_prisforslag,
    las_kommunkoppling,
    las_prisregler,
)

pytestmark = pytest.mark.e2e

Bevis = Callable[[Page, str], None]
ROT = Path(__file__).resolve().parents[2]
OMRADEN = ROT / "tests" / "data" / "innehall" / "omrade.json"
BOLAGET = "DJ Piggvar drivs av Exempelbolaget AB"
ORGANISATIONSNUMMER = "556677-8899"
MOMSREGISTRERINGSNUMMER = "SE556677889901"
RESA_INOM_OSTERGOTLAND = "1 250 kr"
"""Resan till Norrköpings kommun, inklusive moms (US1-3)."""
NORRKOPING = "60222"


def _kronor(belopp: int) -> str:
    return f"{belopp:,}".replace(",", " ") + " kr"


def _prisexemplet_i_norrkoping() -> str:
    """Grundpaketet och 4 timmar plus resa med de allmänna reglerna (research R26, R54 punkt 8),
    som kalkylatorn räknar det."""
    forfragan = Prisforfragan(
        eventtyp="privatfest",
        datum=date(2027, 6, 12),
        starttid=time(18, 0),
        timmar=4,
        postnummer=NORRKOPING,
        tillval=frozenset(),
    )
    regler = las_prisregler(ROT / "config" / "prisregler.toml")
    kommuner = las_kommunkoppling(ROT / "data" / "postnummer.json")
    return _kronor(berakna_prisforslag(regler, kommuner, forfragan).summa_inkl_moms)


def _norrkopings_rubrik() -> str:
    omraden = json.loads(OMRADEN.read_text(encoding="utf-8"))
    return next(d["rubrik"]["sv"] for d in omraden if d["id"] == "norrkoping")


@pytest.mark.scenario("001", "us3_s5")
def test_us3_s5_sidfoten_leder_till_kontakt_med_foretagsuppgifterna(
    page: Page, bas_url: str, bevis: Bevis
) -> None:
    page.goto(f"{bas_url}/")
    sidfot = page.locator("footer")
    expect(sidfot).to_contain_text(BOLAGET)
    expect(sidfot).to_contain_text(ORGANISATIONSNUMMER)

    sidfot.get_by_role("link", name="Kontakt").click()

    expect(page).to_have_url(f"{bas_url}/kontakt/")
    innehall = page.locator("main")
    expect(innehall.get_by_role("heading", name="Företagsuppgifter")).to_be_visible()
    expect(innehall).to_contain_text(ORGANISATIONSNUMMER)
    expect(innehall).to_contain_text(MOMSREGISTRERINGSNUMMER)
    bevis(page, "us3_s5")


@pytest.mark.scenario("001", "us3_s6")
def test_us3_s6_omradessidan_visar_resekostnad_och_prisexempel(
    page: Page, bas_url: str, bevis: Bevis
) -> None:
    page.goto(f"{bas_url}/")

    page.locator('main a[href="/dj-norrkoping/"]').first.click()

    expect(page).to_have_url(f"{bas_url}/dj-norrkoping/")
    expect(page.locator("h1")).to_have_text(_norrkopings_rubrik())
    innehall = page.locator("main")
    expect(innehall).to_contain_text(RESA_INOM_OSTERGOTLAND)
    expect(innehall).to_contain_text(_prisexemplet_i_norrkoping())
    expect(innehall.locator('a[href^="/pris-och-boka/"]').first).to_be_visible()
    bevis(page, "us3_s6")
