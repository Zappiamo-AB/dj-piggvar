"""Textstorlekarna på de byggda sidorna: större brödtext, oförändrad övrig text (T462, R65).

Testerna läser storleken och radavståndet som webbläsaren har räknat fram, så att också det som
en text ärver från `.dp` prövas. Storlekarna beror inte på webbläsaren, så Chromium räcker. Att
inget hamnar utanför skärmen från 320 px prövas på alla sidor i `test_mobil.py` (FR-054).
"""

import pytest
from playwright.sync_api import Page

pytestmark = [pytest.mark.e2e, pytest.mark.only_browser("chromium")]

# Storlek och radavstånd för det första elementet som selektorn träffar, som "16px / 1.5".
# Radavståndet räknas om från px till ett tal, som i designsystemet. Textfält har "normal".
STORLEK_OCH_RADAVSTAND = """element => {
    const stil = getComputedStyle(element);
    const rad = parseFloat(stil.lineHeight) / parseFloat(stil.fontSize);
    return `${stil.fontSize} / ${Number.isNaN(rad) ? stil.lineHeight : Number(rad.toFixed(2))}`;
}"""

BRODTEXT = "18px / 1.6"
INGRESS = "20px / 1.55"
KORTTEXT = "16px / 1.5"

STORRE_TEXT = {
    "/": {
        ".sajt-sektion > p": BRODTEXT,
        ".sajt-sektion li > p": BRODTEXT,
        ".sajt-sektion li > a": BRODTEXT,
        ".dp-hero__lead": INGRESS,
    },
    "/pris-och-boka/": {
        ".sajt-sidrubrik .lead": INGRESS,
        ".sajt-sektion > ul > li": BRODTEXT,
        "[data-kvitto-besked]": BRODTEXT,
        "[data-kvitto-over-taket]": BRODTEXT,
        "[data-dubblett-fraga]": BRODTEXT,
        "[data-dubblett-fraga] + p": BRODTEXT,
    },
    "/kontakt/": {"#foretagsuppgifter ~ p": BRODTEXT, ".sajt-uppgifter dd": BRODTEXT},
    "/dj/stig/": {".dp-profile__lead": INGRESS},
    "/vanliga-fragor/": {".dp-faq__a p": BRODTEXT},
    "/om-oss/": {".dp-dj__bio": KORTTEXT},
    "/utrustning/": {".dp-equip__desc": KORTTEXT},
}
"""Sida, selektor och det nya värdet i R65, i tabellen och under Löptext som följer med."""

OFORANDRAD_TEXT = {
    "/": {
        "a[href='#innehall']": "16px / 1.5",
        ".sajt-sektion .h2": "28px / 1.2",
        ".sajt-sektion .h3": "20px / 1.3",
        ".dp-hero .dp-btn": "16px / 1",
        ".dp-header .dp-btn--primary": "14px / 1",
        ".dp-nav a": "15px / 1.5",
        ".dp-footer li a": "14px / 1.5",
        ".dp-footer__title": "12px / 1.5",
        ".dp-footer__legal": "14px / 1.6",
        ".dp-footer__bottom > span": "13px / 1.5",
    },
    "/pris-och-boka/": {
        ".dp-input": "16px / normal",
        ".dp-select": "16px / normal",
        ".dp-textarea": "16px / normal",
        ".dp-label": "12px / 1.5",
        ".dp-steps li": "13px / 1.5",
        ".sajt-kalkylator__tillval .dp-option__text": "16px / 1.5",
        ".dp-option__note": "13px / 1.5",
        ".dp-option__price": "13px / 1.5",
        "[data-steg='3'] .dp-option__text": "16px / 1.5",
        "[data-steg='3'] a[href='/bokningsvillkor/']": "16px / 1.5",
        ".dp-form__required": "14px / 1.5",
        ".dp-hint": "14px / 1.5",
        ".dp-error": "14px / 1.5",
    },
    "/dj-goteborg/": {
        ".dp-calc__row": "14px / 1.5",
        ".dp-calc__amount": "48px / 1",
        ".dp-calc__total .dp-hint": "14px / 1.5",
        ".dp-faq__q": "18px / 1.35",
    },
    "/utrustning/": {".dp-equip__name": "18px / 1.5", ".dp-equip__price": "13px / 1.5"},
    "/om-oss/": {".dp-dj__name": "20px / 1.3"},
}
"""Sida, selektor och värdet före T462, för det som R65 räknar upp under Oförändrat.

Hopplänken och länken till bokningsvillkoren i formuläret står under Löptext som följer med.
"""


def _uppmatt(page: Page, adress: str, selektorer: list[str]) -> dict[str, str]:
    """Det uppmätta värdet per selektor. Dolda element har också sina storlekar."""
    page.goto(adress)
    return {
        selektor: page.locator(selektor).first.evaluate(STORLEK_OCH_RADAVSTAND)
        for selektor in selektorer
    }


@pytest.mark.parametrize("sida", STORRE_TEXT)
def test_t462_brodtext_ingress_och_korttext_ar_storre(page: Page, bas_url: str, sida: str) -> None:
    vantat = STORRE_TEXT[sida]
    assert _uppmatt(page, f"{bas_url}{sida}", list(vantat)) == vantat


@pytest.mark.parametrize("sida", OFORANDRAD_TEXT)
def test_t462_ovrig_text_har_samma_storlek_som_forut(page: Page, bas_url: str, sida: str) -> None:
    vantat = OFORANDRAD_TEXT[sida]
    assert _uppmatt(page, f"{bas_url}{sida}", list(vantat)) == vantat
