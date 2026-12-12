"""Spårljuset hela vägen: sida → skript → API → prissättning → svar på sidan (research R28)."""

import re
from collections.abc import Callable

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.e2e


def test_formularet_hamtar_grundpriset_utan_omladdning(
    page: Page, bas_url: str, bevis: Callable[[Page, str], None]
) -> None:
    page.goto(f"{bas_url}/pris-och-boka/")
    page.get_by_label("Datum").fill("2027-06-12")
    page.get_by_label("Postnummer").fill("582 22")
    url_fore = page.url
    page.get_by_role("button", name="Räkna ut pris").last.click()
    expect(page.locator("[data-resultat]")).to_contain_text(re.compile(r"5 000 kr inkl\. moms"))
    assert page.url == url_fore
    bevis(page, "sparljus_prisforslag")


def test_okand_adress_ger_404_sidan(page: Page, bas_url: str) -> None:
    svar = page.goto(f"{bas_url}/finns-inte/")
    assert svar is not None
    assert svar.status == 404
    expect(page.get_by_role("heading", level=1)).to_contain_text("Sidan finns inte")
