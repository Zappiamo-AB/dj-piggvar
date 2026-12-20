"""Acceptanstesterna för US2-11 i webbläsaren (T243): länken i bekräftelsemejlet fyller i
kalkylatorn på Pris och boka.

Det första testet skickar en förfrågan på den lokala servern, läser bekräftelsen som hamnar i
utkorgen och öppnar länken ur den. Det andra öppnar en länk med ogiltiga värden. Kalkylatorns
skript har inga egna enhetstester, så de prövas här (research R38). Skärmbilden sparas som bevis
i PR:ens granskningsunderlag (research R30).
"""

import email
import re
import uuid
from collections.abc import Callable, Iterator
from datetime import date, timedelta
from email import policy
from email.message import EmailMessage

import pytest
from playwright.sync_api import Browser, Page, expect

from djpiggvar.ingangar.dev_server import STANDARD_UTKORG
from djpiggvar.ingangar.sokvagar import BAS_URL

pytestmark = pytest.mark.e2e

Bevis = Callable[[Page, str], None]
DATUM = (date.today() + timedelta(days=60)).isoformat()
SPELTID = "Speltid (timmar)"
LANK_I_TEXT = re.compile(r"Ändra och skicka en ny förfrågan: (\S+)")
RUTA_TOPPAR = re.compile("^Toppar")
RUTA_BASLADA = re.compile("^Baslåda")


@pytest.fixture
def sida(browser: Browser) -> Iterator[Page]:
    kontext = browser.new_context(java_script_enabled=True)
    kontext.set_extra_http_headers({"cloudfront-viewer-address": "203.0.113.200:4711"})
    yield kontext.new_page()
    kontext.close()


def _skicka_forfragan(sida: Page, bas_url: str, epost: str) -> str:
    """Skickar en förfrågan med JavaScript och returnerar summan som kalkylatorn visade."""
    sida.goto(f"{bas_url}/pris-och-boka/")
    sida.get_by_label("Typ av event").select_option("privatfest")
    sida.get_by_label("Datum").fill(DATUM)
    sida.get_by_label("Starttid").fill("21:30")
    sida.get_by_label(SPELTID).fill("5")
    sida.get_by_role("checkbox", name=RUTA_TOPPAR).check()
    sida.get_by_role("checkbox", name=RUTA_BASLADA).check()
    sida.get_by_label("Postnummer").fill("60222")
    sida.get_by_label("Eventets adress").fill("Storgatan 1, Norrköping")
    summa = sida.locator("[data-resultat] .dp-calc__amount")
    expect(summa).to_be_visible()
    belopp = summa.inner_text()
    sida.get_by_role("button", name="Fortsätt").click()
    sida.get_by_label("Namn", exact=True).fill("Testa Testsson")
    sida.get_by_label("E-post", exact=True).fill(epost)
    sida.get_by_label("Telefon").fill("070-123 45 67")
    sida.get_by_role("button", name="Fortsätt").click()
    sida.get_by_role("checkbox", name=re.compile("^Jag godkänner")).check()
    sida.get_by_role("button", name="Skicka bokningsförfrågan").click()
    expect(sida.locator("[data-kvitto]")).to_be_visible()
    return belopp


def _bekraftelse_till(epost: str) -> EmailMessage:
    for fil in sorted(STANDARD_UTKORG.glob("*.eml")):
        meddelande = email.message_from_bytes(fil.read_bytes(), policy=policy.default)
        if epost in str(meddelande["To"]) and isinstance(meddelande, EmailMessage):
            return meddelande
    raise AssertionError(f"ingen bekräftelse till {epost} i {STANDARD_UTKORG}")


def _lank_i(meddelande: EmailMessage, bas_url: str) -> str:
    text = meddelande.get_body(("plain",))
    assert text is not None
    traff = LANK_I_TEXT.search(str(text.get_content()))
    assert traff is not None
    return traff.group(1).replace(BAS_URL, bas_url)


@pytest.mark.scenario("001", "us2_s11")
def test_us2_s11_lanken_i_bekraftelsen_fyller_i_kalkylatorn(
    sida: Page, bas_url: str, bevis: Bevis
) -> None:
    epost = f"besokare-{uuid.uuid4().hex[:10]}@exempel.se"
    belopp = _skicka_forfragan(sida, bas_url, epost)
    lank = _lank_i(_bekraftelse_till(epost), bas_url)

    sida.goto(lank)

    expect(sida.get_by_label("Datum")).to_have_value(DATUM)
    expect(sida.get_by_label("Starttid")).to_have_value("21:30")
    expect(sida.get_by_label(SPELTID)).to_have_value("5")
    expect(sida.get_by_label("Postnummer")).to_have_value("60222")
    expect(sida.get_by_role("checkbox", name=RUTA_TOPPAR)).to_be_checked()
    expect(sida.get_by_role("checkbox", name=RUTA_BASLADA)).to_be_checked()
    expect(sida.locator("[data-resultat] .dp-calc__amount")).to_have_text(belopp)
    bevis(sida, "us2_s11")


@pytest.mark.scenario("001", "us2_s11")
def test_us2_s11_ogiltiga_varden_i_lanken_ignoreras_och_de_andra_fylls_i(
    sida: Page, bas_url: str
) -> None:
    sida.goto(
        f"{bas_url}/pris-och-boka/?eventtyp=finns-inte&datum=2020-01-01&starttid=21:30"
        "&timmar=99&postnummer=abc&tillval=finns-inte&tillval=toppar"
    )

    expect(sida.get_by_label("Typ av event")).to_have_value("")  # ingen förvald eventtyp (US1-11)
    expect(sida.get_by_label("Datum")).to_have_value("")
    expect(sida.get_by_label("Starttid")).to_have_value("21:30")
    expect(sida.get_by_label(SPELTID)).to_have_value(
        sida.get_by_label(SPELTID).get_attribute("min") or ""
    )
    expect(sida.get_by_label("Postnummer")).to_have_value("")
    expect(sida.get_by_role("checkbox", name=RUTA_TOPPAR)).to_be_checked()
    expect(sida.get_by_role("checkbox", name=RUTA_BASLADA)).not_to_be_checked()
    expect(sida.locator("[data-resultat] .dp-calc__amount")).to_have_count(0)


@pytest.mark.parametrize("postnummer", ["60 222", "602  22", "60222 ", "%20602%2022"])
@pytest.mark.scenario("001", "us2_s11")
def test_us2_s11_postnummer_med_udda_blanksteg_i_lanken_fylls_i_utan_blanksteg(
    sida: Page, bas_url: str, postnummer: str
) -> None:
    sida.goto(f"{bas_url}/pris-och-boka/?datum={DATUM}&postnummer={postnummer.replace(' ', '%20')}")

    expect(sida.get_by_label("Postnummer")).to_have_value("60222")
    sida.get_by_label("Typ av event").select_option("privatfest")
    expect(sida.locator("[data-resultat] .dp-calc__amount")).to_be_visible()


@pytest.mark.scenario("001", "us2_s11")
def test_us2_s11_datum_mer_an_tva_ar_fram_i_lanken_ignoreras(sida: Page, bas_url: str) -> None:
    for_langt_fram = (date.today() + timedelta(days=2 * 366 + 1)).isoformat()

    sida.goto(f"{bas_url}/pris-och-boka/?datum={for_langt_fram}&starttid=21:30")

    expect(sida.get_by_label("Datum")).to_have_value("")
    expect(sida.get_by_label("Starttid")).to_have_value("21:30")
