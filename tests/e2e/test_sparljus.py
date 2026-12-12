"""Sidor utanför user storyna. Spårljusets prisflöde täcks av test_us1_kalkylator.py."""

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.e2e


def test_okand_adress_ger_404_sidan(page: Page, bas_url: str) -> None:
    svar = page.goto(f"{bas_url}/finns-inte/")
    assert svar is not None
    assert svar.status == 404
    expect(page.get_by_role("heading", level=1)).to_contain_text("Sidan finns inte")
