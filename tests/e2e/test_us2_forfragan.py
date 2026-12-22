"""Acceptanstesterna för US2 i webbläsaren (T079): bokningsförfrågan på Pris och boka.

US2-1, US2-5, US2-8, US2-9, US2-12, US2-15 och US2-16 med och utan JavaScript. Varje test får
en egen IP-adress och en egen e-postadress, så att begränsningarna (5 förfrågningar per IP och
timme, 3 per e-post och dygn) inte stoppar ett annat test. Varje acceptanstest sparar en
skärmbild som bevis i PR:ens granskningsunderlag (research R30).
"""

import email
import json
import re
import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime, timedelta
from email import policy
from email.message import EmailMessage
from itertools import count

import pytest
from playwright.sync_api import Browser, BrowserContext, Locator, Page, Request, Route, expect

from djpiggvar.gemensamt.adaptrar.minne_begransning import MinnesBegransning
from djpiggvar.gemensamt.tillampning.begransning import Regel, inom_gransen
from djpiggvar.ingangar.dev_server import STANDARD_UTKORG

pytestmark = pytest.mark.e2e

Bevis = Callable[[Page, str], None]
DATUM = (date.today() + timedelta(days=60)).isoformat()
REFERENS = re.compile(r"DP-[0-9A-HJKMNP-TV-Z]{6}")
_ip_nummer = count(1)


def _ny_kontext(browser: Browser, *, javascript: bool) -> BrowserContext:
    """Ett eget "besökar-IP" i headern som CloudFront skickar (`cloudfront-viewer-address`)."""
    kontext = browser.new_context(java_script_enabled=javascript)
    ip = f"203.0.113.{next(_ip_nummer) % 250 + 1}"
    kontext.set_extra_http_headers({"cloudfront-viewer-address": f"{ip}:4711"})
    return kontext


@pytest.fixture
def epost() -> str:
    return f"besokare-{uuid.uuid4().hex[:10]}@exempel.se"


@pytest.fixture
def med_js(browser: Browser, bas_url: str) -> Iterator[Page]:
    kontext = _ny_kontext(browser, javascript=True)
    sida = kontext.new_page()
    sida.goto(f"{bas_url}/pris-och-boka/")
    yield sida
    kontext.close()


@pytest.fixture
def utan_js(browser: Browser, bas_url: str) -> Iterator[Page]:
    kontext = _ny_kontext(browser, javascript=False)
    sida = kontext.new_page()
    sida.goto(f"{bas_url}/pris-och-boka/")
    yield sida
    kontext.close()


# --- Fält ------------------------------------------------------------------------------------


def _fyll_event(sida: Page) -> None:
    sida.get_by_label("Typ av event").select_option("privatfest")
    sida.get_by_label("Datum").fill(DATUM)
    sida.get_by_label("Postnummer").fill("582 22")
    sida.get_by_label("Eventets adress").fill("Storgatan 1, Linköping")


def _fyll_kontakt(sida: Page, epost: str) -> None:
    sida.get_by_label("Namn", exact=True).fill("Testa Testsson")
    sida.get_by_label("E-post", exact=True).fill(epost)
    sida.get_by_label("Telefon").fill("070-123 45 67")


def _fyll_foretag(sida: Page, organisationsnummer: str) -> None:
    sida.get_by_label("Jag bokar som").select_option("foretag")
    sida.get_by_label("Företagsnamn").fill("Testbolaget AB")
    sida.get_by_label("Organisationsnummer").fill(organisationsnummer)
    sida.get_by_label("Fakturaadress").fill("Box 1, 581 01 Linköping")


def _godkann(sida: Page) -> None:
    sida.get_by_role("checkbox", name=re.compile("^Jag godkänner")).check()


def _fortsatt(sida: Page) -> None:
    sida.get_by_role("button", name="Fortsätt").click()


def _skicka(sida: Page) -> None:
    sida.get_by_role("button", name="Skicka bokningsförfrågan").click()


def _med_js_till_sista_steget(
    sida: Page, epost: str, organisationsnummer: str | None = None
) -> None:
    _fyll_event(sida)
    _fortsatt(sida)
    _fyll_kontakt(sida, epost)
    if organisationsnummer is not None:
        _fyll_foretag(sida, organisationsnummer)
    _fortsatt(sida)
    _godkann(sida)


def _utan_js_fyll_allt(sida: Page, epost: str, organisationsnummer: str | None = None) -> None:
    _fyll_event(sida)
    _fyll_kontakt(sida, epost)
    if organisationsnummer is not None:
        _fyll_foretag(sida, organisationsnummer)
    _godkann(sida)


def _referens(sida: Page) -> str:
    text = sida.locator("body").inner_text()
    traff = REFERENS.search(text)
    assert traff, "sidan visar inget referensnummer"
    return traff.group(0)


# --- US2-1: skicka en förfrågan --------------------------------------------------------------


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_privatperson_med_javascript(med_js: Page, epost: str, bevis: Bevis) -> None:
    _med_js_till_sista_steget(med_js, epost)
    expect(med_js.locator("[data-resultat] .dp-calc__amount")).to_have_text("4 000 kr")
    _skicka(med_js)
    kvitto = med_js.locator("[data-kvitto]")
    expect(kvitto).to_be_visible()
    expect(kvitto).to_contain_text("Det här är en förfrågan och inte en bekräftad bokning")
    expect(kvitto.locator("[data-referens]")).to_have_text(REFERENS)
    bevis(med_js, "us2_s1")


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_privatperson_utan_javascript(utan_js: Page, epost: str, bevis: Bevis) -> None:
    _utan_js_fyll_allt(utan_js, epost)
    utan_js.get_by_role("button", name="Räkna ut pris").click()
    expect(utan_js.locator("[data-resultat] .dp-calc__amount")).to_have_text("4 000 kr")
    expect(utan_js.get_by_label("Namn", exact=True)).to_have_value("Testa Testsson")
    _godkann(utan_js)  # godkännandet är aldrig förkryssat
    _skicka(utan_js)
    expect(utan_js.get_by_role("heading", name="Tack för din förfrågan")).to_be_visible()
    assert _referens(utan_js)
    bevis(utan_js, "us2_s1_utan_js")


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_ett_dubbelklick_ger_en_forfragan(med_js: Page, epost: str) -> None:
    forfragningar: list[str] = []
    med_js.on(
        "request",
        lambda anrop: (
            forfragningar.append(anrop.url) if anrop.url.endswith("/api/forfragan") else None
        ),
    )
    _med_js_till_sista_steget(med_js, epost)
    med_js.get_by_role("button", name="Skicka bokningsförfrågan").dblclick()
    expect(med_js.locator("[data-kvitto]")).to_be_visible()
    assert len(forfragningar) == 1


# --- US2-15: taket för bekräftelsemejl per dygn ----------------------------------------------

# Texten ordagrant ur specen (US2-15) och contracts/sajt.md.
OVER_TAKET = (
    "Förfrågan är skickad, men vi kan inte skicka någon bekräftelse via mejl just nu. "
    "Spara referensnumret. DJ Piggvar svarar som vanligt."
)
LOVAR_BEKRAFTELSE = "Du får en bekräftelse via mejl"
BEKRAFTELSER_DYGN = Regel("bekraftelser_dygn", 30, "dygn")
"""Regeln för taket i data-model §6: högst 30 bekräftelser per dygn (FR-059)."""


@pytest.fixture
def taket_ar_nat(raknare: MinnesBegransning) -> None:
    """30 förfrågningar har redan sparats under dygnet (US2-15, Given).

    Regeln `bekraftelser_dygn` räknas 30 gånger med avsändaren `alla` (data-model §6) i testets
    egna räknare (fixturen `raknare` i conftest.py), så att taket inte följer med till andra
    tester.
    """
    for _ in range(BEKRAFTELSER_DYGN.max_antal):
        inom_gransen(raknare, BEKRAFTELSER_DYGN, "alla", datetime.now(UTC))


@pytest.mark.scenario("001", "us2_s15")
@pytest.mark.usefixtures("taket_ar_nat")
def test_us2_s15_over_taket_med_javascript(med_js: Page, epost: str, bevis: Bevis) -> None:
    _med_js_till_sista_steget(med_js, epost)
    _skicka(med_js)
    kvitto = med_js.locator("[data-kvitto]")
    expect(kvitto).to_be_visible()
    expect(kvitto.locator("[data-referens]")).to_have_text(REFERENS)
    expect(kvitto.get_by_text(OVER_TAKET)).to_be_visible()
    expect(kvitto.get_by_text(LOVAR_BEKRAFTELSE)).to_be_hidden()
    bevis(med_js, "us2_s15")


@pytest.mark.scenario("001", "us2_s15")
@pytest.mark.usefixtures("taket_ar_nat")
def test_us2_s15_over_taket_utan_javascript(utan_js: Page, epost: str, bevis: Bevis) -> None:
    _utan_js_fyll_allt(utan_js, epost)
    _skicka(utan_js)
    expect(utan_js.get_by_role("heading", name="Tack för din förfrågan")).to_be_visible()
    assert _referens(utan_js)
    expect(utan_js.get_by_text(OVER_TAKET)).to_be_visible()
    expect(utan_js.get_by_text(LOVAR_BEKRAFTELSE)).to_be_hidden()
    bevis(utan_js, "us2_s15_utan_js")


# --- US2-5: fel vid fältet -------------------------------------------------------------------


@pytest.mark.scenario("001", "us2_s5")
def test_us2_s5_fel_vid_faltet_med_javascript(med_js: Page, bevis: Bevis) -> None:
    _fyll_event(med_js)
    _fortsatt(med_js)
    med_js.get_by_label("E-post", exact=True).fill("inte-en-adress")
    _fortsatt(med_js)
    expect(med_js.locator("#fel-namn")).to_have_text("Skriv ditt namn, högst 100 tecken.")
    expect(med_js.locator("#fel-epost")).to_have_text(re.compile("Skriv en giltig e-postadress"))
    expect(med_js.get_by_label("Namn", exact=True)).to_have_attribute("aria-invalid", "true")
    expect(med_js.locator("[data-kvitto]")).to_be_hidden()  # inget skickas
    bevis(med_js, "us2_s5")


@pytest.mark.scenario("001", "us2_s5")
def test_us2_s5_fel_vid_faltet_utan_javascript(utan_js: Page, bevis: Bevis) -> None:
    _utan_js_fyll_allt(utan_js, "inte-en-adress")
    _skicka(utan_js)
    expect(utan_js.locator("#fel-epost")).to_have_text(re.compile("Skriv en giltig e-postadress"))
    expect(utan_js.get_by_label("Namn", exact=True)).to_have_value("Testa Testsson")
    bevis(utan_js, "us2_s5_utan_js")


@pytest.mark.scenario("001", "us2_s5")
def test_us2_s5_fel_medan_besokaren_lamnar_faltet(med_js: Page) -> None:
    _fyll_event(med_js)
    _fortsatt(med_js)
    namn = med_js.get_by_label("Namn", exact=True)
    namn.focus()
    med_js.get_by_label("E-post", exact=True).focus()  # lämnar namnfältet tomt
    expect(med_js.locator("#fel-namn")).to_be_visible()


# --- US2-8: företag --------------------------------------------------------------------------


@pytest.mark.scenario("001", "us2_s8")
def test_us2_s8_foretag_med_javascript(med_js: Page, epost: str, bevis: Bevis) -> None:
    _med_js_till_sista_steget(med_js, epost, organisationsnummer="556677-8899")
    _skicka(med_js)
    expect(med_js.locator("[data-kvitto] [data-referens]")).to_have_text(REFERENS)
    bevis(med_js, "us2_s8")


@pytest.mark.scenario("001", "us2_s8")
def test_us2_s8_foretag_utan_javascript(utan_js: Page, epost: str, bevis: Bevis) -> None:
    expect(utan_js.get_by_text("Fylls i om du bokar som företag")).to_be_visible()
    _utan_js_fyll_allt(utan_js, epost, organisationsnummer="556677-8899")
    _skicka(utan_js)
    expect(utan_js.get_by_role("heading", name="Tack för din förfrågan")).to_be_visible()
    bevis(utan_js, "us2_s8_utan_js")


@pytest.mark.scenario("001", "us2_s8")
def test_us2_s8_organisationsnummer_saknas_med_javascript(med_js: Page, epost: str) -> None:
    _fyll_event(med_js)
    _fortsatt(med_js)
    _fyll_kontakt(med_js, epost)
    _fyll_foretag(med_js, "")
    _fortsatt(med_js)
    expect(med_js.locator("#fel-organisationsnummer")).to_have_text(
        "Skriv organisationsnumret med tio siffror, NNNNNN-NNNN."
    )


@pytest.mark.scenario("001", "us2_s8")
def test_us2_s8_fel_kontrollsiffra_visas_vid_faltet_i_steg_2(med_js: Page, epost: str) -> None:
    """Kontrollsiffran prövas bara av servern, och formuläret går till steget med felet."""
    _med_js_till_sista_steget(med_js, epost, organisationsnummer="556677-8890")
    _skicka(med_js)
    expect(med_js.locator("#fel-organisationsnummer")).to_have_text(
        "Kontrollera organisationsnumret"
    )
    expect(med_js.get_by_label("Organisationsnummer")).to_be_visible()
    expect(med_js.locator("[data-kvitto]")).to_be_hidden()


@pytest.mark.scenario("001", "us2_s8")
def test_us2_s8_fel_kontrollsiffra_utan_javascript(utan_js: Page, epost: str) -> None:
    _utan_js_fyll_allt(utan_js, epost, organisationsnummer="556677-8890")
    _skicka(utan_js)
    expect(utan_js.locator("#fel-organisationsnummer")).to_have_text(
        "Kontrollera organisationsnumret"
    )


# --- US2-16: klubb utan tillval (FR-060) ------------------------------------------------------

GRUNDPAKET_KLUBB = "Grundpaket: DJ och 3 timmar"  # data-model §1, prisrader.grundpaket_klubb


def _fyll_klubb(sida: Page) -> None:
    """Klubb i Norrköping i 4 timmar, som i US1-14. Priset är 6 250 kr."""
    sida.get_by_label("Typ av event").select_option("klubb")
    sida.get_by_label("Datum").fill(DATUM)
    sida.get_by_label("Speltid (timmar)").fill("4")
    sida.get_by_label("Postnummer").fill("602 22")
    sida.get_by_label("Eventets adress").fill("Storgatan 1, Norrköping")


def _bekraftelsen_till(epost: str) -> str:
    """Textdelen i bekräftelsen till besökaren i den lokala serverns utkorg."""
    for fil in sorted(STANDARD_UTKORG.glob("*.eml")):
        meddelande = email.message_from_bytes(fil.read_bytes(), policy=policy.default)
        if epost in str(meddelande["To"]) and isinstance(meddelande, EmailMessage):
            return _textdelen(meddelande)
    raise AssertionError(f"ingen bekräftelse till {epost} i {STANDARD_UTKORG}")


def _textdelen(meddelande: EmailMessage) -> str:
    text = meddelande.get_body(("plain",))
    assert text is not None
    return str(text.get_content())


def _bekraftelsen_har_klubben_utan_tillval(epost: str) -> None:
    text = _bekraftelsen_till(epost)
    assert GRUNDPAKET_KLUBB in text
    assert "6 250 kr" in text
    assert "Toppar" not in text


def _tillvalen_i(anrop: list[Request]) -> list[object]:
    """Tillvalen i varje förfrågan som skriptet skickade till /api/forfragan."""
    return [(a.post_data_json or {}).get("tillval", []) for a in anrop]


@pytest.mark.scenario("001", "us2_s16")
def test_us2_s16_klubb_med_javascript(med_js: Page, epost: str, bevis: Bevis) -> None:
    anrop: list[Request] = []
    med_js.on("request", lambda a: anrop.append(a) if a.url.endswith("/api/forfragan") else None)
    _fyll_klubb(med_js)
    expect(med_js.get_by_role("group", name="Tillval", exact=True)).to_be_hidden()
    _fortsatt(med_js)
    _fyll_kontakt(med_js, epost)
    _fortsatt(med_js)
    _godkann(med_js)
    resultat = med_js.locator("[data-resultat]")
    expect(resultat.locator(".dp-calc__row").first).to_contain_text(GRUNDPAKET_KLUBB)
    expect(resultat.locator(".dp-calc__amount")).to_have_text("6 250 kr")
    _skicka(med_js)
    expect(med_js.locator("[data-kvitto] [data-referens]")).to_have_text(REFERENS)
    assert _tillvalen_i(anrop) == [[]]
    _bekraftelsen_har_klubben_utan_tillval(epost)
    bevis(med_js, "us2_s16")


@pytest.mark.scenario("001", "us2_s16")
def test_us2_s16_klubb_utan_javascript(utan_js: Page, epost: str, bevis: Bevis) -> None:
    _fyll_klubb(utan_js)
    utan_js.get_by_role("checkbox", name=re.compile("^Toppar")).check()  # skickas ändå
    _fyll_kontakt(utan_js, epost)
    _godkann(utan_js)
    _skicka(utan_js)
    expect(utan_js.get_by_role("heading", name="Tack för din förfrågan")).to_be_visible()
    _bekraftelsen_har_klubben_utan_tillval(epost)
    bevis(utan_js, "us2_s16_utan_js")


# --- US2-9: omsändning inom 10 minuter (FR-056) ----------------------------------------------


def _skicka_igen_med_js(sida: Page, bas_url: str, epost: str) -> None:
    sida.goto(f"{bas_url}/pris-och-boka/")
    _med_js_till_sista_steget(sida, epost)
    _skicka(sida)


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_ja_ger_en_ny_referens_med_javascript(
    med_js: Page, bas_url: str, epost: str, bevis: Bevis
) -> None:
    _med_js_till_sista_steget(med_js, epost)
    _skicka(med_js)
    forsta = med_js.locator("[data-kvitto] [data-referens]")
    expect(forsta).to_have_text(REFERENS)
    forsta_referens = forsta.inner_text()

    _skicka_igen_med_js(med_js, bas_url, epost)
    dialog = med_js.get_by_role("dialog", name="Du har redan skickat en förfrågan för samma event")
    expect(dialog).to_be_visible()
    expect(dialog).to_contain_text(forsta_referens)
    expect(dialog.get_by_role("button", name="Ja, skicka den här också")).to_be_focused()
    bevis(med_js, "us2_s9")

    dialog.get_by_role("button", name="Ja, skicka den här också").click()
    ny = med_js.locator("[data-kvitto] [data-referens]")
    expect(ny).to_have_text(REFERENS)
    expect(ny).not_to_have_text(forsta_referens)


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_nej_behaller_den_forsta_med_javascript(
    med_js: Page, bas_url: str, epost: str
) -> None:
    _med_js_till_sista_steget(med_js, epost)
    _skicka(med_js)
    forsta_referens = med_js.locator("[data-kvitto] [data-referens]").inner_text()

    _skicka_igen_med_js(med_js, bas_url, epost)
    med_js.get_by_role("button", name="Nej, behåll den första").click()
    expect(med_js.locator("[data-forsta-galler]")).to_contain_text(forsta_referens)
    expect(med_js.locator("[data-kvitto]")).to_be_hidden()


def _skicka_forst_utan_js(sida: Page, bas_url: str, epost: str) -> str:
    _utan_js_fyll_allt(sida, epost)
    _skicka(sida)
    forsta = _referens(sida)
    sida.goto(f"{bas_url}/pris-och-boka/")
    _utan_js_fyll_allt(sida, epost)
    _skicka(sida)
    return forsta


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_ja_ger_en_ny_referens_utan_javascript(
    utan_js: Page, bas_url: str, epost: str, bevis: Bevis
) -> None:
    forsta = _skicka_forst_utan_js(utan_js, bas_url, epost)
    expect(
        utan_js.get_by_role("heading", name="Du har redan skickat en förfrågan för samma event")
    ).to_be_visible()
    expect(utan_js.locator("body")).to_contain_text(forsta)
    bevis(utan_js, "us2_s9_utan_js")

    utan_js.get_by_role("button", name="Ja, skicka den här också").click()
    expect(utan_js.get_by_role("heading", name="Tack för din förfrågan")).to_be_visible()
    assert _referens(utan_js) != forsta


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_nej_sparar_inget_nytt_utan_javascript(
    utan_js: Page, bas_url: str, epost: str
) -> None:
    _skicka_forst_utan_js(utan_js, bas_url, epost)
    utan_js.get_by_role("link", name="Nej, behåll den första").click()
    expect(utan_js).to_have_url(re.compile(r"/pris-och-boka/$"))


# --- Rättelser efter förgranskningen (US1-9, US1-10 och US2-1 i samma formulär) ----------------


@pytest.mark.scenario("001", "us1_s9")
def test_us1_s9_postnummerfelet_star_kvar_nar_besokaren_lamnar_faltet(med_js: Page) -> None:
    _fyll_event(med_js)
    med_js.get_by_label("Postnummer").fill("123 45")
    expect(med_js.locator("#fel-postnummer")).to_have_text(re.compile("Postnumret finns inte"))
    med_js.get_by_label("Eventets adress").focus()  # lämnar postnummerfältet
    expect(med_js.locator("#fel-postnummer")).to_have_text(re.compile("Postnumret finns inte"))


@pytest.mark.scenario("001", "us1_s10")
def test_us1_s10_datumfelet_star_kvar_nar_besokaren_lamnar_faltet(med_js: Page) -> None:
    _fyll_event(med_js)
    igar = (date.today() - timedelta(days=1)).isoformat()
    med_js.get_by_label("Datum").fill(igar)
    expect(med_js.locator("#fel-datum")).to_have_text(re.compile("Datumet har redan passerat"))
    med_js.get_by_label("Postnummer").focus()  # lämnar datumfältet
    expect(med_js.locator("#fel-datum")).to_have_text(re.compile("Datumet har redan passerat"))


@pytest.mark.scenario("001", "us1_s9")
def test_us1_s9_postnummerfelet_star_kvar_efter_ett_tomt_falt(med_js: Page) -> None:
    """Granskningen av a429cce: förfrågans fel för tomt fält får inte ta bort kalkylatorns."""
    _fyll_event(med_js)
    med_js.get_by_label("Postnummer").fill("")
    med_js.get_by_label("Eventets adress").focus()  # lämnar det tomma fältet
    expect(med_js.locator("#fel-postnummer")).to_be_visible()
    med_js.get_by_label("Postnummer").fill("123 45")
    expect(med_js.locator("#fel-postnummer")).to_have_text(re.compile("Postnumret finns inte"))
    med_js.get_by_label("Eventets adress").focus()
    expect(med_js.locator("#fel-postnummer")).to_have_text(re.compile("Postnumret finns inte"))


@pytest.mark.scenario("001", "us1_s10")
def test_us1_s10_datumfelet_star_kvar_efter_ett_tomt_falt(med_js: Page) -> None:
    _fyll_event(med_js)
    med_js.get_by_label("Datum").fill("")
    med_js.get_by_label("Postnummer").focus()  # lämnar det tomma fältet
    expect(med_js.locator("#fel-datum")).to_be_visible()
    igar = (date.today() - timedelta(days=1)).isoformat()
    med_js.get_by_label("Datum").fill(igar)
    expect(med_js.locator("#fel-datum")).to_have_text(re.compile("Datumet har redan passerat"))
    med_js.get_by_label("Postnummer").focus()
    expect(med_js.locator("#fel-datum")).to_have_text(re.compile("Datumet har redan passerat"))


def _med_felaktig_summa(anrop: Route) -> None:
    """Skickar förfrågan med en annan visad summa än den servern räknar fram."""
    kropp = dict(anrop.request.post_data_json or {})
    kropp["visad_summa_inkl_moms"] = 1
    anrop.continue_(post_data=json.dumps(kropp))


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_nytt_pris_nar_servern_svarar_pris_andrat_med_javascript(
    med_js: Page, epost: str
) -> None:
    """T072, research R10: 409 pris_andrat visar det nya priset och väntar på ett nytt klick."""
    med_js.route("**/api/forfragan", _med_felaktig_summa)
    med_js.evaluate(
        "document.querySelector('[data-forfragan]').addEventListener('nyttpris',"
        " handelse => { window.nyttPris = handelse.detail.summa_inkl_moms; })"
    )
    _med_js_till_sista_steget(med_js, epost)
    _skicka(med_js)
    expect(med_js.locator("[data-formularfel]")).to_contain_text("Priset har ändrats")
    expect(med_js.locator("[name=visad_summa_inkl_moms]")).to_have_value("4000")
    assert med_js.evaluate("window.nyttPris") == 4000
    expect(med_js.locator("[data-kvitto]")).to_be_hidden()


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_skicka_gar_att_klicka_igen_efter_ett_natverksfel(med_js: Page, epost: str) -> None:
    med_js.route("**/api/forfragan", lambda anrop: anrop.abort())
    _med_js_till_sista_steget(med_js, epost)
    skicka = med_js.get_by_role("button", name="Skicka bokningsförfrågan")
    skicka.click()
    expect(med_js.locator("[data-formularfel]")).to_be_visible()
    expect(skicka).to_be_enabled()


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_fakturafaltens_ord_raknar_inte_om_priset(med_js: Page, epost: str) -> None:
    anrop: list[str] = []
    med_js.on(
        "request",
        lambda a: anrop.append(a.url) if a.url.endswith("/api/prisforslag") else None,
    )
    _fyll_event(med_js)
    expect(med_js.locator("[data-resultat] .dp-calc__amount")).to_be_visible()
    _fortsatt(med_js)
    antal_fore = len(anrop)
    _fyll_kontakt(med_js, epost)
    med_js.wait_for_timeout(600)  # längre än kalkylatorns fördröjning
    assert len(anrop) == antal_fore


@pytest.mark.scenario("001", "us2_s8")
def test_us2_s8_blanksteg_runt_organisationsnumret_ger_inget_fel(med_js: Page, epost: str) -> None:
    _fyll_event(med_js)
    _fortsatt(med_js)
    _fyll_kontakt(med_js, epost)
    _fyll_foretag(med_js, " 556677-8899 ")
    med_js.get_by_label("Fakturaadress").focus()
    expect(med_js.locator("#fel-organisationsnummer")).to_have_count(0)


# --- US2-12: obligatoriska fält är markerade (FR-012, T252) ----------------------------------

FORKLARING = "Fält med * måste fyllas i"
OBLIGATORISKA_I_STEG_1 = ["eventtyp", "datum", "starttid", "timmar", "postnummer", "adress"]
OBLIGATORISKA_I_STEG_2 = ["namn", "epost", "telefon", "kundtyp"]
FORETAGSFALT = ["foretagsnamn", "organisationsnummer", "fakturaadress"]
VALFRIA = ["antal_gaster", "fakturareferens", "faktura_epost", "fritext"]


def _stjarnan_syns_men_lases_inte_upp(etikett: Locator) -> None:
    stjarna = etikett.locator('[aria-hidden="true"]')
    expect(stjarna).to_have_text("*")
    expect(stjarna).to_be_visible()


def _faltet_sager_att_det_kravs(falt: Locator) -> None:
    # Attributet, inte egenskapen: `to_have_js_property` kör sidans JavaScript och svarar
    # aldrig i Firefox när JavaScript är avstängt (T255).
    expect(falt).to_have_attribute("required", "")
    expect(falt).not_to_have_accessible_name(re.compile(r"\*"))


def _obligatoriska_ar_markerade(sida: Page, falt: list[str]) -> None:
    for namn in falt:
        _stjarnan_syns_men_lases_inte_upp(sida.locator(f'label[for="{namn}"]'))
        _faltet_sager_att_det_kravs(sida.locator(f"#{namn}"))


def _foretagsfalten_ar_markerade(sida: Page) -> None:
    for namn in FORETAGSFALT:
        _stjarnan_syns_men_lases_inte_upp(sida.locator(f'label[for="{namn}"]'))


def _valfria_ar_omarkerade(sida: Page, falt: list[str]) -> None:
    for namn in falt:
        expect(sida.locator(f'label[for="{namn}"]')).not_to_contain_text(re.compile(r"\*|valfritt"))


def _godkannandet_ar_markerat(sida: Page) -> None:
    ruta = sida.locator('[name="samtycke"]')
    _stjarnan_syns_men_lases_inte_upp(sida.locator("label", has=ruta))
    _faltet_sager_att_det_kravs(ruta)


@pytest.mark.scenario("001", "us2_s12")
def test_us2_s12_obligatoriska_falt_ar_markerade_med_javascript(
    med_js: Page, epost: str, bevis: Bevis
) -> None:
    expect(med_js.get_by_text(FORKLARING)).to_be_visible()
    _obligatoriska_ar_markerade(med_js, OBLIGATORISKA_I_STEG_1)
    _valfria_ar_omarkerade(med_js, VALFRIA[:1])
    _fyll_event(med_js)
    _fortsatt(med_js)
    _obligatoriska_ar_markerade(med_js, OBLIGATORISKA_I_STEG_2)
    _foretagsfalten_ar_markerade(med_js)
    _valfria_ar_omarkerade(med_js, VALFRIA[1:])
    _fyll_kontakt(med_js, epost)
    _fortsatt(med_js)
    _godkannandet_ar_markerat(med_js)
    bevis(med_js, "us2_s12")


def _foretagsfalten_kravs(sida: Page, *, kravs: bool) -> None:
    for namn in FORETAGSFALT:
        expect(sida.locator(f"#{namn}")).to_have_js_property("required", kravs)


@pytest.mark.scenario("001", "us2_s12")
def test_us2_s12_foretagsfalten_kravs_bara_nar_foretag_ar_valt(med_js: Page, bevis: Bevis) -> None:
    """FR-012, ägarens beslut 2026-12-17: med JavaScript får företagsfälten `required`."""
    _fyll_event(med_js)
    _fortsatt(med_js)
    _foretagsfalten_kravs(med_js, kravs=False)
    med_js.get_by_label("Jag bokar som").select_option("foretag")
    _foretagsfalten_kravs(med_js, kravs=True)
    med_js.get_by_label("Jag bokar som").select_option("privat")
    _foretagsfalten_kravs(med_js, kravs=False)
    _foretagsfalten_ar_markerade(med_js)
    bevis(med_js, "us2_s12_foretag")


@pytest.mark.scenario("001", "us2_s12")
def test_us2_s12_obligatoriska_falt_ar_markerade_utan_javascript(
    utan_js: Page, bevis: Bevis
) -> None:
    expect(utan_js.get_by_text(FORKLARING)).to_be_visible()
    _obligatoriska_ar_markerade(utan_js, OBLIGATORISKA_I_STEG_1 + OBLIGATORISKA_I_STEG_2)
    _foretagsfalten_ar_markerade(utan_js)
    _godkannandet_ar_markerat(utan_js)
    _valfria_ar_omarkerade(utan_js, VALFRIA)
    bevis(utan_js, "us2_s12_utan_js")


# --- US2-13: webbläsarens bakåt- och framåtknapp i formulärets steg (T267) ------------------

STEG_2 = "Hur når vi dig?"
STEG_3 = "Granska och skicka"


def _till_steg_3(sida: Page, epost: str) -> None:
    _fyll_event(sida)
    _fortsatt(sida)
    _fyll_kontakt(sida, epost)
    _fortsatt(sida)
    expect(sida.get_by_role("heading", name=STEG_3)).to_be_visible()


def _steg_1_syns_med_ifyllda_varden(sida: Page) -> None:
    expect(sida.get_by_role("heading", name="Om eventet")).to_be_visible()
    expect(sida.get_by_label("Typ av event")).to_have_value("privatfest")
    expect(sida.get_by_label("Datum")).to_have_value(DATUM)
    expect(sida.get_by_label("Postnummer")).to_have_value("582 22")


def _steg_2_syns_med_ifyllda_varden(sida: Page, epost: str) -> None:
    expect(sida.get_by_role("heading", name=STEG_2)).to_be_visible()
    expect(sida.get_by_label("E-post", exact=True)).to_have_value(epost)


@pytest.mark.scenario("001", "us2_s13")
def test_us2_s13_bakatknappen_gar_till_foregaende_steg_med_javascript(
    med_js: Page, epost: str, bevis: Bevis
) -> None:
    _till_steg_3(med_js, epost)

    med_js.go_back()
    _steg_2_syns_med_ifyllda_varden(med_js, epost)
    expect(med_js.get_by_role("heading", name=STEG_3)).to_be_hidden()
    bevis(med_js, "us2_s13")

    med_js.go_back()
    _steg_1_syns_med_ifyllda_varden(med_js)


@pytest.mark.scenario("001", "us2_s13")
def test_us2_s13_framatknappen_gar_till_steget_igen(med_js: Page, epost: str) -> None:
    _till_steg_3(med_js, epost)
    med_js.go_back()
    med_js.go_back()

    med_js.go_forward()
    _steg_2_syns_med_ifyllda_varden(med_js, epost)
    med_js.go_forward()
    expect(med_js.get_by_role("heading", name=STEG_3)).to_be_visible()


@pytest.mark.scenario("001", "us2_s13")
def test_us2_s13_bakatknappen_ger_samma_steg_som_knappen_tillbaka(med_js: Page, epost: str) -> None:
    _till_steg_3(med_js, epost)
    med_js.get_by_role("button", name="Tillbaka").click()
    _steg_2_syns_med_ifyllda_varden(med_js, epost)
    med_js.get_by_role("button", name="Tillbaka").click()
    _steg_1_syns_med_ifyllda_varden(med_js)


@pytest.mark.scenario("001", "us2_s13")
def test_us2_s13_tillbaka_lagger_inget_nytt_steg_i_historiken(med_js: Page, epost: str) -> None:
    _till_steg_3(med_js, epost)
    med_js.get_by_role("button", name="Tillbaka").click()
    _steg_2_syns_med_ifyllda_varden(med_js, epost)

    med_js.go_back()
    _steg_1_syns_med_ifyllda_varden(med_js)
    med_js.go_forward()
    _steg_2_syns_med_ifyllda_varden(med_js, epost)


def _fran_startsidan_till_pris_och_boka(sida: Page, bas_url: str) -> None:
    """Besökaren kommer från startsidan, så att bakåtknappen har en sida att gå till."""
    sida.goto(f"{bas_url}/")
    sida.get_by_role("link", name="Pris och boka").first.click()
    sida.wait_for_url(f"{bas_url}/pris-och-boka/")


@pytest.mark.scenario("001", "us2_s13")
def test_us2_s13_ett_tryck_pa_bakatknappen_lamnar_sidan_efter_kvittot(
    med_js: Page, bas_url: str, epost: str
) -> None:
    _fran_startsidan_till_pris_och_boka(med_js, bas_url)
    _med_js_till_sista_steget(med_js, epost)
    _skicka(med_js)
    expect(med_js.locator("[data-kvitto]")).to_be_visible()

    med_js.go_back()

    med_js.wait_for_url(f"{bas_url}/")


def _med_passerat_datum(anrop: Route) -> None:
    """Skickar förfrågan med ett datum som har passerat, så att servern svarar 422 i steg 1."""
    kropp = dict(anrop.request.post_data_json or {})
    kropp["datum"] = "2000-01-01"
    anrop.continue_(post_data=json.dumps(kropp))


def _skicka_och_fa_fel_i_steg_1(sida: Page) -> None:
    sida.route("**/api/forfragan", _med_passerat_datum, times=1)
    _skicka(sida)
    expect(sida.get_by_role("heading", name="Om eventet")).to_be_visible()


@pytest.mark.scenario("001", "us2_s13")
def test_us2_s13_ett_tryck_pa_bakatknappen_lamnar_sidan_efter_fel_fran_servern_i_steg_1(
    med_js: Page, bas_url: str, epost: str
) -> None:
    """Servern svarar 422 med ett fel i steg 1, besökaren trycker på bakåtknappen och skickar
    igen från steg 3. Efter kvittot lämnar ett tryck på bakåtknappen sidan."""
    _fran_startsidan_till_pris_och_boka(med_js, bas_url)
    _med_js_till_sista_steget(med_js, epost)
    _skicka_och_fa_fel_i_steg_1(med_js)

    med_js.go_back()
    expect(med_js.get_by_role("heading", name=STEG_3)).to_be_visible()
    _skicka(med_js)
    expect(med_js.locator("[data-kvitto]")).to_be_visible()

    med_js.go_back()

    med_js.wait_for_url(f"{bas_url}/")


@pytest.mark.scenario("001", "us2_s13")
def test_us2_s13_utan_javascript_ar_alla_steg_en_sida(
    utan_js: Page, epost: str, bevis: Bevis
) -> None:
    _utan_js_fyll_allt(utan_js, epost)
    expect(utan_js.get_by_role("heading", name="Om eventet")).to_be_visible()
    expect(utan_js.get_by_role("heading", name=STEG_2)).to_be_visible()
    expect(utan_js.get_by_role("heading", name=STEG_3)).to_be_visible()
    bevis(utan_js, "us2_s13_utan_js")
