"""Formuläret för bokningsförfrågan på Pris och boka (T071, T185, research R38, FR-012, FR-013,
FR-048, FR-049, FR-055). Testet läser den byggda sidan, alltså det besökaren får utan
JavaScript."""

import re
import tomllib
from html import escape, unescape
from pathlib import Path

import pytest

from djpiggvar.forfragningar.doman.varden import TELEFON_MONSTER
from djpiggvar.gemensamt.doman.organisationsnummer import ORGANISATIONSNUMMER_MONSTER

ROT = Path(__file__).resolve().parents[2]
UI = tomllib.loads((ROT / "content" / "sv" / "ui.toml").read_text(encoding="utf-8"))
PRIS_OCH_BOKA = "pris-och-boka/index.html"


@pytest.fixture(scope="module")
def formular(html_sidor: dict[str, str]) -> str:
    traffar = re.findall(r"<form\b.*?</form>", html_sidor[PRIS_OCH_BOKA], re.DOTALL)
    assert len(traffar) == 1, "kalkylatorn och förfrågan är ett och samma formulär (R38 punkt 1)"
    return traffar[0]


def _tagg(formular: str, monster: str) -> str:
    traff = re.search(rf"<(?:input|select|textarea|button)\b[^>]*{monster}[^>]*>", formular)
    assert traff, monster
    return traff.group(0)


def _falt(formular: str, namn: str) -> str:
    return _tagg(formular, rf'name="{namn}"')


def _monster(formular: str, namn: str) -> str:
    """Fältets `pattern`, som webbläsaren jämför med hela värdet."""
    traff = re.search(r'pattern="([^"]*)"', _falt(formular, namn))
    assert traff, f"{namn} saknar pattern"
    return unescape(traff.group(1))


def test_formularet_postar_till_forfragan_utan_webblasarens_validering(formular: str) -> None:
    oppnande = re.match(r"<form\b[^>]*>", formular)
    assert oppnande
    assert 'method="post"' in oppnande.group(0)
    assert 'action="/api/forfragan"' in oppnande.group(0)
    assert "novalidate" in oppnande.group(0)


def test_knappen_heter_skicka_bokningsforfragan_fr055(formular: str) -> None:
    knappar = re.findall(r'<button\b[^>]*type="submit"[^>]*>([^<]*)</button>', formular)
    assert "Skicka bokningsförfrågan" in [k.strip() for k in knappar]


def test_utan_javascript_finns_rakna_ut_pris_med_formaction(formular: str) -> None:
    knapp = _tagg(formular, r'formaction="/api/prisforslag"')
    assert "Räkna ut pris" in formular
    assert "data-bara-utan-js" in knapp


@pytest.mark.parametrize(
    "falt",
    [
        "namn",
        "epost",
        "telefon",
        "kundtyp",
        "foretagsnamn",
        "organisationsnummer",
        "fakturaadress",
        "fakturareferens",
        "faktura_epost",
        "adress",
        "antal_gaster",
        "fritext",
        "samtycke",
        "eventtyp",
        "datum",
        "starttid",
        "timmar",
        "postnummer",
    ],
)
def test_formularet_har_faltet(formular: str, falt: str) -> None:
    assert _falt(formular, falt)


def test_serverns_regler_skrivs_ut_som_attribut_r38_punkt_5(formular: str) -> None:
    assert 'maxlength="100"' in _falt(formular, "namn")
    assert "required" in _falt(formular, "namn")
    assert 'type="email"' in _falt(formular, "epost")
    assert f"^{_monster(formular, 'telefon')}$" == TELEFON_MONSTER
    assert 'maxlength="300"' in _falt(formular, "fakturaadress")
    assert 'maxlength="2000"' in _falt(formular, "fritext")
    assert 'min="1"' in _falt(formular, "antal_gaster")
    assert 'max="2000"' in _falt(formular, "antal_gaster")
    assert _monster(formular, "organisationsnummer") == ORGANISATIONSNUMMER_MONSTER


def test_feltexterna_ligger_vid_falten_for_skriptet(formular: str) -> None:
    assert "Skriv ditt namn, högst 100 tecken." in formular
    # Kontrollsiffran prövas bara av servern (R38 punkt 5), så den texten står inte i sidan.
    assert "Kontrollera organisationsnumret" not in formular


def test_fakturering_visas_alltid_med_hjalptext_fr045(formular: str) -> None:
    texter = UI["forfragan"]
    rubrik = re.escape(escape(texter["fakturering"]))
    assert re.search(rf"<legend[^>]*>\s*{rubrik}\s*</legend>", formular)
    assert escape(texter["fakturering_hjalp"]) in formular


def test_honeypot_ligger_i_dp_hp_med_tabindex_och_aria_hidden(formular: str) -> None:
    assert re.search(r'<div class="dp-hp" aria-hidden="true">', formular)
    falt = _falt(formular, "webbplats")
    assert 'tabindex="-1"' in falt
    assert 'autocomplete="off"' in falt


def test_godkannandet_ar_aldrig_forkryssat_med_lank_till_integritet_fr013(
    formular: str,
) -> None:
    ruta = _falt(formular, "samtycke")
    assert 'type="checkbox"' in ruta
    assert "checked" not in ruta
    assert 'href="/integritet/"' in formular


def test_lank_till_bokningsvillkor_och_svarstiden_fr048_fr049(formular: str) -> None:
    assert 'href="/bokningsvillkor/"' in formular
    assert "Du får svar oftast inom 1–3 dagar." in formular


def test_tre_steg_med_namn(formular: str) -> None:
    steg = re.findall(r"<li[^>]*><span>([^<]*)</span></li>", formular)
    assert steg == ["Event", "Kontakt", "Granska och skicka"]


# --- US2-12: obligatoriska fält är markerade (FR-012, T252) ----------------------------------

FORKLARING = "Fält med * måste fyllas i"
# Obligatoriska i FR-012 och godkännandet i FR-013. Företagsfälten krävs bara av företag.
ALLTID_OBLIGATORISKA = [
    "eventtyp",
    "datum",
    "starttid",
    "timmar",
    "postnummer",
    "adress",
    "namn",
    "epost",
    "telefon",
    "kundtyp",
    "samtycke",
]
FORETAGSFALT = ["foretagsnamn", "organisationsnummer", "fakturaadress"]
VALFRIA = ["antal_gaster", "fakturareferens", "faktura_epost", "fritext"]
STJARNA_DOLD_FOR_SKARMLASARE = re.compile(r'<(\w+)\b[^>]*aria-hidden="true"[^>]*>\s*\*\s*</\1>')


def _etikett(formular: str, namn: str) -> str:
    """Etiketten för fältet: `<label for="namn">` eller en `<label>` som omsluter fältet."""
    for_attribut = re.search(rf'<label\b[^>]*for="{namn}"[^>]*>.*?</label>', formular, re.DOTALL)
    omsluter = re.search(
        rf'<label\b[^>]*>(?:(?!</label>).)*name="{namn}".*?</label>', formular, re.DOTALL
    )
    etikett = for_attribut or omsluter
    assert etikett, f"ingen etikett för {namn}"
    return etikett.group(0)


def _synlig_text(html: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


@pytest.mark.parametrize("falt", ALLTID_OBLIGATORISKA + FORETAGSFALT)
@pytest.mark.scenario("001", "us2_s12")
def test_us2_s12_obligatoriskt_falt_har_stjarna_efter_etiketten(formular: str, falt: str) -> None:
    etikett = _etikett(formular, falt)
    assert STJARNA_DOLD_FOR_SKARMLASARE.search(etikett), etikett
    assert _synlig_text(etikett).endswith("*"), _synlig_text(etikett)


@pytest.mark.parametrize("falt", ALLTID_OBLIGATORISKA)
@pytest.mark.scenario("001", "us2_s12")
def test_us2_s12_obligatoriskt_falt_sager_sjalvt_att_det_kravs(formular: str, falt: str) -> None:
    assert re.search(r"\srequired\b", _falt(formular, falt)), _falt(formular, falt)


@pytest.mark.parametrize("falt", VALFRIA)
@pytest.mark.scenario("001", "us2_s12")
def test_us2_s12_valfritt_falt_har_ingen_markering(formular: str, falt: str) -> None:
    text = _synlig_text(_etikett(formular, falt))
    assert "*" not in text
    assert "(valfritt)" not in text


@pytest.mark.scenario("001", "us2_s12")
def test_us2_s12_tillvalen_har_ingen_markering(formular: str) -> None:
    rubrik = re.search(r"<legend[^>]*>(.*?)</legend>", formular, re.DOTALL)
    assert rubrik
    assert "*" not in rubrik.group(1)


@pytest.mark.scenario("001", "us2_s12")
def test_us2_s12_formularet_saknar_valfritt(formular: str) -> None:
    assert "(valfritt)" not in formular


@pytest.mark.scenario("001", "us2_s12")
def test_us2_s12_forklaringen_star_overst_i_formularet(formular: str) -> None:
    forklaring = formular.find(FORKLARING)
    assert forklaring != -1, f'"{FORKLARING}" saknas'
    assert forklaring < formular.find("<label"), "förklaringen står efter det första fältet"
