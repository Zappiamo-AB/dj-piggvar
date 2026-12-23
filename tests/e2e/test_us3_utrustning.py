"""Acceptanstestet för US3-13 i webbläsaren (T345, spec revision 16, research R55).

Besökaren följer länken Utrustning i huvudmenyn och ser grundpaketet först och sedan tillvalen,
ett kort per del, med priset inklusive moms från prisreglerna. Ett tillval utan pris visar att
priset lämnas på förfrågan. Skärmbilden sparas som bevis i PR:ens granskningsunderlag
(research R30).
"""

import re
from collections.abc import Callable
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from djpiggvar.prissattning import las_prisregler

pytestmark = pytest.mark.e2e

Bevis = Callable[[Page, str], None]
ROT = Path(__file__).resolve().parents[2]
TILLVALEN = las_prisregler(ROT / "config" / "prisregler.toml").tillval
UTRUSTNING = "Utrustning"
"""Länktexten i huvudmenyn (ägarens val, research R55)."""
GRUNDPAKETET = "4 000 kr"  # US1-1
TOPPARNA = "1 250 kr"  # US1-2
PA_FORFRAGAN = re.compile("pris på förfrågan", re.IGNORECASE)  # pris.pa_forfragan i ui.toml


@pytest.mark.scenario("001", "us3_s13")
def test_us3_s13_utrustning_visar_grundpaketet_och_tillvalen_med_pris(
    page: Page, bas_url: str, bevis: Bevis
) -> None:
    page.goto(f"{bas_url}/")
    lanken = page.locator(".dp-nav").get_by_role("link", name=UTRUSTNING, exact=True)
    expect(lanken).to_be_visible()
    lanken.click()
    kort = page.locator(".dp-equip__item")

    expect(page).to_have_url(f"{bas_url}/utrustning/")
    expect(kort).to_have_count(len(TILLVALEN) + 1)
    expect(kort.first).to_contain_text(GRUNDPAKETET)
    expect(kort.nth(1)).to_contain_text(TOPPARNA)
    expect(kort.last).to_contain_text(PA_FORFRAGAN)
    bevis(page, "us3_s13")
