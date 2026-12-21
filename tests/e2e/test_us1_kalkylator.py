"""Acceptanstesterna för US1 i webbläsaren (T056): kalkylatorn på Pris och boka.

US1-1 till US1-10, US1-13 och US1-14 med JavaScript, US1-1, US1-9, US1-14 och US1-15 utan
JavaScript, kantfallet med byte av eventtyp till klubb, och att prisförslaget uppdateras inom en
sekund efter en ändring (SC-001). Varje acceptanstest sparar en skärmbild
som bevis i PR:ens granskningsunderlag (research R30).
"""

import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import date, timedelta

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

pytestmark = pytest.mark.e2e

Bevis = Callable[[Page, str], None]
DATUM = (date.today() + timedelta(days=60)).isoformat()


@dataclass(frozen=True)
class Val:
    """Det besökaren fyller i. Starttid har ett standardvärde, eventtyp har inget (US1-11)."""

    eventtyp: str = "privatfest"
    postnummer: str = "582 22"
    timmar: int = 3
    tillval: tuple[str, ...] = field(default=())
    datum: str = DATUM


def _ruta(sida: Page, namn: str) -> Locator:
    return sida.get_by_role("checkbox", name=re.compile(f"^{namn}"))


def _fyll_i(sida: Page, val: Val) -> None:
    if val.eventtyp:
        sida.get_by_label("Typ av event").select_option(val.eventtyp)
    sida.get_by_label("Datum").fill(val.datum)
    sida.get_by_label("Speltid (timmar)").fill(str(val.timmar))
    for namn in val.tillval:
        _ruta(sida, namn).check()
    sida.get_by_label("Postnummer").fill(val.postnummer)


def _rakna_ut(sida: Page, val: Val, *, med_knapp: bool = False) -> Locator:
    """Fyller i och returnerar sammanfattningen. Med JavaScript räknas priset ut direkt och
    knappen "Räkna ut pris" visas inte (FR-055, T185). Utan JavaScript trycker testet på den."""
    _fyll_i(sida, val)
    if med_knapp:
        sida.get_by_role("button", name="Räkna ut pris").click()
    return sida.locator("[data-resultat]")


def _belopp(resultat: Locator, text: str) -> Locator:
    """Beloppet på raden med `text`: radens andra `span`."""
    return _rad(resultat, text).locator("span").nth(1)


def _rad(resultat: Locator, text: str) -> Locator:
    return resultat.locator(".dp-calc__row").filter(has_text=text)


@pytest.fixture
def sida(page: Page, bas_url: str) -> Page:
    page.goto(f"{bas_url}/pris-och-boka/")
    return page


@pytest.fixture
def utan_js(browser: Browser, bas_url: str) -> Iterator[Page]:
    kontext = browser.new_context(java_script_enabled=False)
    page = kontext.new_page()
    page.goto(f"{bas_url}/pris-och-boka/")
    yield page
    kontext.close()


# --- Med JavaScript --------------------------------------------------------------------------


@pytest.mark.scenario("001", "us1_s1")
def test_us1_s1_tre_timmar_i_linkoping(sida: Page, bevis: Bevis) -> None:
    resultat = _rakna_ut(sida, Val())
    expect(resultat.locator(".dp-calc__amount")).to_have_text("4 000 kr")
    expect(resultat).to_contain_text("varav moms 800 kr")
    expect(resultat.locator(".dp-calc__row")).to_have_count(1)  # ingen resarad i Linköping
    bevis(sida, "us1_s1")


@pytest.mark.scenario("001", "us1_s2")
def test_us1_s2_fem_timmar_med_toppar_och_baslada(sida: Page, bevis: Bevis) -> None:
    resultat = _rakna_ut(sida, Val(timmar=5, tillval=("Toppar", "Baslåda")))
    expect(resultat.locator(".dp-calc__row")).to_have_text(
        [
            re.compile("Grundpaket.*4 000 kr"),
            re.compile("2 extra timmar.*2 000 kr"),
            re.compile("Toppar.*1 250 kr"),
            re.compile("Baslåda.*625 kr"),
        ]
    )
    expect(resultat.locator(".dp-calc__amount")).to_have_text("7 875 kr")
    bevis(sida, "us1_s2")


@pytest.mark.scenario("001", "us1_s3")
def test_us1_s3_resa_inom_ostergotland(sida: Page, bevis: Bevis) -> None:
    resultat = _rakna_ut(sida, Val(postnummer="602 22"))
    expect(_rad(resultat, "Resa inom Östergötland")).to_contain_text("1 250 kr")
    expect(resultat.locator(".dp-calc__amount")).to_have_text("5 250 kr")
    bevis(sida, "us1_s3")


@pytest.mark.scenario("001", "us1_s4")
def test_us1_s4_goteborgsregionen_utan_tillval_ar_resan_0_kr(sida: Page, bevis: Bevis) -> None:
    resultat = _rakna_ut(sida, Val(timmar=4, postnummer="431 30"))
    expect(_belopp(resultat, "Göteborgsregionen")).to_have_text("0 kr")
    expect(resultat.locator(".dp-calc__amount")).to_have_text("5 000 kr")
    bevis(sida, "us1_s4")


@pytest.mark.scenario("001", "us1_s5")
def test_us1_s5_frakt_av_utrustning_till_goteborgsregionen(sida: Page, bevis: Bevis) -> None:
    resultat = _rakna_ut(sida, Val(postnummer="411 05", tillval=("Toppar",)))
    expect(_rad(resultat, "Frakt av utrustning")).to_contain_text("2 500 kr")
    expect(resultat.locator(".dp-calc__amount")).to_have_text("7 750 kr")
    bevis(sida, "us1_s5")


@pytest.mark.scenario("001", "us1_s6")
def test_us1_s6_stockholm_ar_exklusive_resa(sida: Page, bevis: Bevis) -> None:
    resultat = _rakna_ut(sida, Val(postnummer="111 20"))
    expect(_belopp(resultat, "Resekostnad lämnas i vårt svar")).to_have_text("")
    expect(resultat.locator(".dp-calc__total")).to_contain_text("exklusive resa")
    bevis(sida, "us1_s6")


@pytest.mark.scenario("001", "us1_s7")
def test_us1_s7_silent_disco_ar_exklusive_silent_disco(sida: Page, bevis: Bevis) -> None:
    resultat = _rakna_ut(sida, Val(tillval=("Silent disco",)))
    expect(_belopp(resultat, "Silent disco – pris lämnas i vårt svar")).to_have_text("")
    expect(resultat.locator(".dp-calc__total")).to_contain_text("exklusive silent disco")
    bevis(sida, "us1_s7")


@pytest.mark.scenario("001", "us1_s13")
def test_us1_s13_rokmaskin_ar_exklusive_rokmaskin(sida: Page, bevis: Bevis) -> None:
    resultat = _rakna_ut(sida, Val(tillval=("Rökmaskin",)))
    totalsumma = resultat.locator(".dp-calc__total")
    expect(_belopp(resultat, "Rökmaskin – pris lämnas i vårt svar")).to_have_text("")
    expect(totalsumma).to_contain_text("exklusive rökmaskin")
    expect(totalsumma).not_to_contain_text("exklusive silent disco")
    _ruta(sida, "Silent disco").check()
    expect(totalsumma).to_contain_text("exklusive silent disco")
    expect(totalsumma).to_contain_text("exklusive rökmaskin")
    bevis(sida, "us1_s13")


@pytest.mark.scenario("001", "us1_s8")
def test_us1_s8_baslada_kraver_toppar(sida: Page, bevis: Bevis) -> None:
    toppar, baslada = _ruta(sida, "Toppar"), _ruta(sida, "Baslåda")
    expect(baslada).to_be_disabled()
    expect(sida.get_by_text("Baslådan kräver toppar.")).to_be_visible()
    toppar.check()
    baslada.check()
    toppar.uncheck()
    expect(baslada).not_to_be_checked()
    expect(baslada).to_be_disabled()
    bevis(sida, "us1_s8")


@pytest.mark.scenario("001", "us1_s9")
def test_us1_s9_postnummer_som_inte_finns(sida: Page, bevis: Bevis) -> None:
    resultat = _rakna_ut(sida, Val(postnummer="123 45"))
    expect(sida.locator("#fel-postnummer")).to_have_text(re.compile("Postnumret finns inte"))
    expect(sida.get_by_label("Postnummer")).to_have_attribute("aria-invalid", "true")
    expect(resultat.locator(".dp-calc__amount")).to_have_count(0)
    bevis(sida, "us1_s9")


@pytest.mark.scenario("001", "us1_s10")
def test_us1_s10_passerat_datum(sida: Page, bevis: Bevis) -> None:
    igar = (date.today() - timedelta(days=1)).isoformat()
    resultat = _rakna_ut(sida, Val(datum=igar))
    expect(sida.locator("#fel-datum")).to_have_text(re.compile("Datumet har redan passerat"))
    expect(resultat.locator(".dp-calc__amount")).to_have_count(0)
    bevis(sida, "us1_s10")


@pytest.mark.scenario("001", "us1_s11")
def test_us1_s11_ingen_forvald_eventtyp_med_javascript(sida: Page, bevis: Bevis) -> None:
    eventtyp = sida.get_by_label("Typ av event")
    expect(eventtyp).to_have_value("")
    expect(eventtyp.locator("option").first).to_have_text("")
    resultat = _rakna_ut(sida, Val(eventtyp=""))
    expect(sida.locator("#fel-eventtyp")).to_have_text("Välj typ av event.")
    expect(eventtyp).to_have_attribute("aria-invalid", "true")
    expect(resultat.locator(".dp-calc__amount")).to_have_count(0)
    bevis(sida, "us1_s11")


@pytest.mark.scenario("001", "us1_s12")
def test_us1_s12_tillvalen_visar_text(sida: Page, bevis: Bevis) -> None:
    toppar = sida.locator("label.dp-option").filter(has=_ruta(sida, "Toppar"))
    expect(toppar).to_contain_text("Toppar, högtalarna som ger ljudet i lokalen.")
    expect(toppar.locator("img")).to_have_count(0)
    rokmaskin = sida.locator("label.dp-option").filter(has=_ruta(sida, "Rökmaskin"))
    expect(rokmaskin).to_contain_text("Rökmaskin. Den hyrs in och bekräftas i DJ Piggvars svar.")
    expect(rokmaskin.locator("img")).to_have_count(0)
    bevis(sida, "us1_s12")


# --- Klubb utan tillval (US1-14, US1-15, FR-059) ---------------------------------------------

# Texterna ordagrant ur specen (US1-15) och data-model §1 (prisrader.grundpaket_klubb).
GRUNDPAKET_KLUBB = "Grundpaket: DJ och 3 timmar"
TILLVAL_INGAR_INTE_KLUBB = "Tillval ingår inte för klubb, eftersom klubben har egen utrustning."
KLUBB_I_NORRKOPING = Val(eventtyp="klubb", timmar=4, postnummer="602 22")


def _tillvalen(sida: Page) -> Locator:
    return sida.get_by_role("group", name="Tillval", exact=True)


def _klubbens_prisforslag(resultat: Locator) -> None:
    """Raderna och summan för klubb i Norrköping i 4 timmar (US1-14)."""
    expect(resultat.locator(".dp-calc__row")).to_have_text(
        [
            re.compile(f"^{GRUNDPAKET_KLUBB}.*4 000 kr"),
            re.compile("^1 extra.*1 000 kr"),
            re.compile("^Resa inom Östergötland.*1 250 kr"),
        ]
    )
    expect(resultat.locator(".dp-calc__amount")).to_have_text("6 250 kr")
    expect(resultat).not_to_contain_text("DJ-bänk")


@pytest.mark.scenario("001", "us1_s14")
def test_us1_s14_klubb_visar_inga_tillval(sida: Page, bevis: Bevis) -> None:
    expect(_tillvalen(sida)).to_be_visible()
    resultat = _rakna_ut(sida, KLUBB_I_NORRKOPING)
    _klubbens_prisforslag(resultat)
    expect(_tillvalen(sida)).to_be_hidden()
    expect(_ruta(sida, "Toppar")).to_be_hidden()
    bevis(sida, "us1_s14")


@pytest.mark.scenario("001", "us1_s14")
def test_us1_s14_annan_eventtyp_efter_klubb_visar_tillvalen_igen(sida: Page) -> None:
    _rakna_ut(sida, KLUBB_I_NORRKOPING)
    expect(_tillvalen(sida)).to_be_hidden()
    sida.get_by_label("Typ av event").select_option("privatfest")
    expect(_tillvalen(sida)).to_be_visible()
    expect(_ruta(sida, "Toppar")).to_be_visible()


def test_byte_till_klubb_tar_bort_valda_tillval_och_tillbaka_ar_de_omarkerade(sida: Page) -> None:
    """Kantfallet i revision 11: ingen gammal markering följer med utan att besökaren ser den."""
    resultat = _rakna_ut(sida, Val(postnummer="411 05", tillval=("Toppar",)))
    expect(_rad(resultat, "Toppar")).to_have_count(1)
    sida.get_by_label("Typ av event").select_option("klubb")
    expect(_tillvalen(sida)).to_be_hidden()
    expect(resultat.locator(".dp-calc__amount")).to_have_text("4 000 kr")
    expect(_rad(resultat, "Toppar")).to_have_count(0)
    expect(_rad(resultat, "Frakt av utrustning")).to_have_count(0)
    sida.get_by_label("Typ av event").select_option("privatfest")
    expect(_ruta(sida, "Toppar")).not_to_be_checked()
    expect(_rad(resultat, "Toppar")).to_have_count(0)
    expect(resultat.locator(".dp-calc__amount")).to_have_text("4 000 kr")


@pytest.mark.scenario("001", "us1_s15")
def test_us1_s15_lank_med_tillval_for_klubb_raknar_utan_tillval(
    page: Page, bas_url: str, bevis: Bevis
) -> None:
    page.goto(
        f"{bas_url}/pris-och-boka/?eventtyp=klubb&datum={DATUM}&timmar=3"
        "&postnummer=41105&tillval=toppar"
    )
    resultat = page.locator("[data-resultat]")
    expect(resultat.locator(".dp-calc__amount")).to_have_text("4 000 kr")
    expect(_tillvalen(page)).to_be_hidden()
    expect(_rad(resultat, "Toppar")).to_have_count(0)
    expect(_belopp(resultat, "Resa till Göteborgsregionen")).to_have_text("0 kr")
    bevis(page, "us1_s15_lank")


# --- Utan JavaScript (US3-1, constitution IV) --------------------------------------------------


@pytest.mark.scenario("001", "us1_s1")
def test_us1_s1_utan_javascript(utan_js: Page, bevis: Bevis) -> None:
    resultat = _rakna_ut(utan_js, Val(), med_knapp=True)
    expect(resultat.locator(".dp-calc__amount")).to_have_text("4 000 kr")
    expect(utan_js.get_by_label("Postnummer")).to_have_value("582 22")
    bevis(utan_js, "us1_s1_utan_js")


@pytest.mark.scenario("001", "us1_s11")
def test_us1_s11_ingen_forvald_eventtyp_utan_javascript(utan_js: Page, bevis: Bevis) -> None:
    expect(utan_js.get_by_label("Typ av event")).to_have_value("")
    resultat = _rakna_ut(utan_js, Val(eventtyp=""), med_knapp=True)
    expect(utan_js.locator("#fel-eventtyp")).to_have_text("Välj typ av event.")
    expect(resultat.locator(".dp-calc__amount")).to_have_count(0)
    bevis(utan_js, "us1_s11_utan_js")


@pytest.mark.scenario("001", "us1_s12")
def test_us1_s12_tillvalen_visar_text_utan_javascript(utan_js: Page, bevis: Bevis) -> None:
    toppar = utan_js.locator("label.dp-option").filter(has=_ruta(utan_js, "Toppar"))
    expect(toppar).to_contain_text("Toppar, högtalarna som ger ljudet i lokalen.")
    expect(toppar.locator("img")).to_have_count(0)
    bevis(utan_js, "us1_s12_utan_js")


@pytest.mark.scenario("001", "us1_s9")
def test_us1_s9_utan_javascript(utan_js: Page, bevis: Bevis) -> None:
    resultat = _rakna_ut(utan_js, Val(postnummer="123 45"), med_knapp=True)
    expect(utan_js.locator("#fel-postnummer")).to_have_text(re.compile("Postnumret finns inte"))
    expect(resultat.locator(".dp-calc__amount")).to_have_count(0)
    bevis(utan_js, "us1_s9_utan_js")


@pytest.mark.scenario("001", "us1_s14")
def test_us1_s14_klubb_utan_javascript(utan_js: Page, bevis: Bevis) -> None:
    resultat = _rakna_ut(utan_js, KLUBB_I_NORRKOPING, med_knapp=True)
    _klubbens_prisforslag(resultat)
    expect(_ruta(utan_js, "Toppar")).to_be_hidden()
    bevis(utan_js, "us1_s14_utan_js")


@pytest.mark.scenario("001", "us1_s15")
def test_us1_s15_tillval_for_klubb_ignoreras_utan_javascript(utan_js: Page, bevis: Bevis) -> None:
    val = Val(eventtyp="klubb", timmar=3, postnummer="411 05", tillval=("Toppar",))
    resultat = _rakna_ut(utan_js, val, med_knapp=True)
    expect(resultat.locator(".dp-calc__row")).to_have_text(
        [
            re.compile(f"^{GRUNDPAKET_KLUBB}.*4 000 kr"),
            re.compile("^Resa till Göteborgsregionen.*0 kr"),
        ]
    )
    expect(resultat.locator(".dp-calc__amount")).to_have_text("4 000 kr")
    expect(utan_js.get_by_text(TILLVAL_INGAR_INTE_KLUBB)).to_be_visible()
    bevis(utan_js, "us1_s15")


# --- Svarstid (SC-001) -----------------------------------------------------------------------


def test_sc001_priset_uppdateras_inom_en_sekund_utan_knapp(sida: Page) -> None:
    _fyll_i(sida, Val())
    belopp = sida.locator("[data-resultat] .dp-calc__amount")
    expect(belopp).to_have_text("4 000 kr", timeout=1000)
    _ruta(sida, "Toppar").check()
    expect(belopp).to_have_text("5 250 kr", timeout=1000)


def test_gammalt_prisforslag_forsvinner_nar_valen_inte_racker(sida: Page) -> None:
    """FR-010: ett belopp för val som inte längre gäller får inte stå kvar."""
    _fyll_i(sida, Val())
    belopp = sida.locator("[data-resultat] .dp-calc__amount")
    expect(belopp).to_have_text("4 000 kr")
    sida.get_by_label("Postnummer").press("End")
    sida.get_by_label("Postnummer").press("Backspace")
    sida.get_by_label("Speltid (timmar)").fill("6")
    expect(belopp).to_have_count(0)
    expect(sida.locator("[data-resultat]")).to_contain_text("Fyll i uppgifterna")


def test_inga_fel_medan_besokaren_skriver_speltiden(sida: Page) -> None:
    """ "1" på väg till "12" timmar ska inte ge felet om gränserna."""
    _fyll_i(sida, Val())
    timmar = sida.get_by_label("Speltid (timmar)")
    timmar.fill("")
    timmar.press_sequentially("1")
    sida.wait_for_timeout(600)  # längre än fördröjningen på 250 ms
    expect(sida.locator("#fel-timmar")).to_have_count(0)
    timmar.press_sequentially("2")
    expect(sida.locator("[data-resultat] .dp-calc__amount")).to_have_text("13 000 kr")
    expect(sida.locator("#fel-timmar")).to_have_count(0)


LANGSAMT_API = """
const vanlig = window.fetch.bind(window);
window.fetch = async (...argument) => {
  const svar = await vanlig(...argument);
  await new Promise((klar) => setTimeout(klar, 200));
  return svar;
};
"""


def test_svar_for_gamla_val_ritas_inte_ut(page: Page, bas_url: str) -> None:
    """FR-010: en ny ändring avbryter anropet för de förra valen, även inom fördröjningen."""
    page.add_init_script(LANGSAMT_API)
    page.goto(f"{bas_url}/pris-och-boka/")
    _fyll_i(page, Val())
    belopp = page.locator("[data-resultat] .dp-calc__amount")
    expect(belopp).to_have_text("4 000 kr")
    # Tidslinje: anropet för "bara toppar" går vid 250 ms och svaret kommer vid ungefär 450 ms.
    # Baslådan kryssas vid ungefär 300 ms, så nästa anrop går först vid 550 ms. Däremellan får
    # svaret för "bara toppar" (5 250 kr) inte ritas ut.
    _ruta(page, "Toppar").check()
    page.wait_for_timeout(300)
    _ruta(page, "Baslåda").check()
    page.wait_for_timeout(250)
    expect(belopp).not_to_have_text("5 250 kr", timeout=1)
    expect(belopp).to_have_text("5 875 kr")


@pytest.mark.scenario("001", "us3_s4")
def test_us3_s4_kalkylatorn_forvaljer_eventtypen(page: Page, bas_url: str, bevis: Bevis) -> None:
    """Kalkylatorns del av US3-4. Länken från eventtypsidorna testas i T082."""
    page.goto(f"{bas_url}/pris-och-boka/?eventtyp=brollop")
    expect(page.get_by_label("Typ av event")).to_have_value("brollop")
    bevis(page, "us3_s4_forval")


def test_t185_med_javascript_finns_ingen_knapp_rakna_ut_pris(sida: Page) -> None:
    expect(sida.get_by_role("button", name="Räkna ut pris")).to_have_count(0)
    sida.get_by_label("Typ av event").select_option("privatfest")
    sida.get_by_label("Datum").fill((date.today() + timedelta(days=60)).isoformat())
    sida.get_by_label("Postnummer").fill("582 22")
    sida.get_by_label("Eventets adress").fill("Storgatan 1, Linköping")
    sida.get_by_role("button", name="Fortsätt").click()
    sida.get_by_label("Namn", exact=True).fill("Testa Testsson")
    sida.get_by_label("E-post", exact=True).fill("testa@example.com")
    sida.get_by_label("Telefon").fill("070-123 45 67")
    sida.get_by_role("button", name="Fortsätt").click()
    expect(sida.get_by_role("button", name="Skicka bokningsförfrågan")).to_be_visible()
    expect(sida.get_by_role("button", name="Räkna ut pris")).to_have_count(0)


def test_t185_utan_javascript_finns_bada_knapparna(utan_js: Page) -> None:
    expect(utan_js.get_by_role("button", name="Räkna ut pris")).to_have_attribute(
        "formaction", "/api/prisforslag"
    )
    expect(utan_js.get_by_role("button", name="Skicka bokningsförfrågan")).to_be_visible()
