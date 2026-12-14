"""Mejlens mallar och rendering (T063, contracts/mejl.md): innehåll, ämnesrad och märkning.

Testerna kontrollerar de två mejl som skapas för en förfrågan: till DJ Piggvar och
bekräftelsen till besökaren. Utskicket via SES (T075) och Lambda-hanteraren (T076) har egna
tester i en senare session: omförsök utan dubbletter och `test_us2_s6_mejlfel_larmar`.
"""

import dataclasses
import re
import tomllib
from datetime import UTC, date, datetime, time
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.foretaget import Foretagsuppgifter, las_foretagsuppgifter
from djpiggvar.forfragningar import (
    Bokningsforfragan,
    Eventuppgifter,
    Faktureringsuppgifter,
    Forfragningsuppgifter,
    Kontaktuppgifter,
    OmraknatPris,
    Referens,
)
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.gemensamt.doman.organisationsnummer import Organisationsnummer
from djpiggvar.prissattning import (
    Kommunkoppling,
    Prisforfragan,
    Prisregler,
    berakna_prisforslag,
    las_prisregler,
)
from djpiggvar.utskick.adaptrar.jinja_mejl import JinjaMejl

PROJEKTROT = Path(__file__).resolve().parents[2]
BAS_URL = "https://djpiggvar.zappiamo.se"
VILLKOR_FRAN = date(2026, 12, 12)
SKAPAD = datetime(2027, 3, 1, 12, 30, tzinfo=UTC)
KOMMUNER = Kommunkoppling({"58222": "0580", "60222": "0581", "11122": "0180"})

# Texterna ordagrant ur kontraktet och specen.
MARKNING = "Kräver kompletterande offert"
FORFRAGAN_INTE_BOKNING = "förfrågan och inte en bokning"
SVARSTID = "48 timmar"


@pytest.fixture(scope="module")
def regler() -> Prisregler:
    return las_prisregler(PROJEKTROT / "config" / "prisregler.toml")


@pytest.fixture(scope="module")
def foretag() -> Foretagsuppgifter:
    return las_foretagsuppgifter(PROJEKTROT / "tests" / "data" / "foretag.toml")


@pytest.fixture
def mejl(regler: Prisregler, foretag: Foretagsuppgifter) -> JinjaMejl:
    sprak = Sprakfil.las(PROJEKTROT / "content" / "sv" / "ui.toml")
    return JinjaMejl(
        mallar=PROJEKTROT / "templates",
        sprak=sprak,
        foretag=foretag,
        regler=regler,
        bas_url=BAS_URL,
        villkor_galler_fran=VILLKOR_FRAN,
    )


def _forfragan(
    regler: Prisregler,
    *,
    kundtyp: str = "privat",
    postnummer: str = "58222",
    tillval: frozenset[str] = frozenset(),
    fritext: str | None = "Vi vill ha mycket 80-tal.",
    starttid: time = time(20, 0),
    timmar: int = 3,
) -> Bokningsforfragan:
    """En mottagen förfrågan med priset räknat av Prissättning, som när den sparas (FR-014)."""
    prisforfragan = Prisforfragan(
        eventtyp="brollop",
        datum=date(2027, 6, 14),
        starttid=starttid,
        timmar=timmar,
        postnummer=postnummer,
        tillval=tillval,
    )
    foretag = kundtyp == "foretag"
    uppgifter = Forfragningsuppgifter(
        kontakt=Kontaktuppgifter(
            namn="Testa Testsson",
            epost="testa@exempel.se",
            telefon="070-123 45 67",
            kundtyp="foretag" if foretag else "privat",
        ),
        fakturering=_fakturering() if foretag else None,
        event=Eventuppgifter.fran_prisforfragan(
            prisforfragan, adress="Storgatan 1, Linköping", antal_gaster=80, fritext=fritext
        ),
        samtycke=True,
    )
    forslag = berakna_prisforslag(regler, KOMMUNER, prisforfragan)
    pris = OmraknatPris(
        prisforfragan=prisforfragan, prisforslag=forslag, gallande_prisversion=forslag.prisversion
    )
    forfragan, _ = Bokningsforfragan.ta_emot(
        referens=Referens("DP-7K3M9Q"), skapad=SKAPAD, uppgifter=uppgifter, pris=pris
    )
    return forfragan


def _fakturering() -> Faktureringsuppgifter:
    return Faktureringsuppgifter(
        foretagsnamn="Testbolaget AB",
        organisationsnummer=Organisationsnummer("556677-8899"),
        fakturaadress="Box 1, 581 01 Linköping",
        fakturareferens="Projekt 42",
        faktura_epost="faktura@exempel.se",
    )


def _text(meddelande: EmailMessage) -> str:
    del_ = meddelande.get_body(("plain",))
    assert del_ is not None
    return str(del_.get_content())


def _html(meddelande: EmailMessage) -> str:
    del_ = meddelande.get_body(("html",))
    assert del_ is not None
    return str(del_.get_content())


def _belopp(text: str) -> set[str]:
    """Alla belopp i texten, som "4 000 kr". Mellanslagen kan vara hårda."""
    return {re.sub(r"\s", " ", belopp) for belopp in re.findall(r"\d[\d\s ]* kr", text)}


# --- US2-1: innehåll och Reply-To i båda mejlen ------------------------------------------------


def test_us2_s1_mejl_till_dj_har_ratt_huvud(mejl: JinjaMejl, regler: Prisregler) -> None:
    meddelande = mejl.till_dj(_forfragan(regler))

    assert meddelande["From"] == "DJ Piggvar webbplats <djpiggvar@exempel.se>"
    assert meddelande["To"] == "djpiggvar@exempel.se"
    assert meddelande["Reply-To"] == "Testa Testsson <testa@exempel.se>"
    assert meddelande["Subject"] == "Förfrågan DP-7K3M9Q – Bröllop mån 14 jun 2027, 58222"


def test_us2_s1_mejl_till_dj_har_innehallet_i_ordning(mejl: JinjaMejl, regler: Prisregler) -> None:
    text = _text(mejl.till_dj(_forfragan(regler)))

    ordning = [
        "DP-7K3M9Q",
        "Testa Testsson",
        "testa@exempel.se",
        "070-123 45 67",
        "Bröllop",
        "mån 14 jun 2027",
        "20:00–23:00",
        "3 timmar",
        "Storgatan 1, Linköping",
        "58222",
        "0580",
        "80 gäster",
        "Grundpaket",
        "Vi vill ha mycket 80-tal.",
        regler.prisversion,
    ]
    lagen = [text.index(del_) for del_ in ordning]
    assert lagen == sorted(lagen)


def test_us2_s1_sluttid_over_midnatt(mejl: JinjaMejl, regler: Prisregler) -> None:
    text = _text(mejl.till_dj(_forfragan(regler, starttid=time(20, 0), timmar=5)))

    assert "20:00–01:00" in text


def test_us2_s1_mejlen_ar_multipart_med_text_och_enkel_html(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    forfragan = _forfragan(regler)

    for meddelande in (mejl.till_dj(forfragan), mejl.till_besokare(forfragan)):
        assert meddelande.get_content_type() == "multipart/alternative"
        html = _html(meddelande)
        assert "<img" not in html
        assert re.search(r"(src|href)=\"https?://(?!djpiggvar\.zappiamo\.se|www\.)", html) is None
        assert 'style="' in html
        assert "<link" not in html


def test_us2_s1_html_escapar_besokarens_text(mejl: JinjaMejl, regler: Prisregler) -> None:
    forfragan = _forfragan(regler, fritext="<script>alert(1)</script>")

    assert "<script>" not in _html(mejl.till_dj(forfragan))


def test_us2_s1_bekraftelse_har_ratt_huvud(mejl: JinjaMejl, regler: Prisregler) -> None:
    meddelande = mejl.till_besokare(_forfragan(regler))

    assert meddelande["From"] == "DJ Piggvar <djpiggvar@exempel.se>"
    assert meddelande["To"] == "testa@exempel.se"
    assert meddelande["Reply-To"] == "djpiggvar@exempel.se"
    assert meddelande["Subject"] == "Vi har tagit emot din förfrågan (DP-7K3M9Q)"


# --- US2-2: samma belopp som den sparade posten ------------------------------------------------


def test_us2_s2_beloppen_i_bada_mejlen_ar_den_sparade_posten(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    forfragan = _forfragan(regler, tillval=frozenset({"toppar", "discoljus"}))
    forslag = forfragan.prisforslag
    sparade = {f"{forslag.summa_inkl_moms:,}".replace(",", " ") + " kr"}
    sparade |= {f"{forslag.moms:,}".replace(",", " ") + " kr"}

    for meddelande in (mejl.till_dj(forfragan), mejl.till_besokare(forfragan)):
        belopp = _belopp(_text(meddelande))
        assert sparade <= belopp
        assert (
            belopp
            <= {
                f"{rad.belopp_inkl_moms:,}".replace(",", " ") + " kr"
                for rad in forslag.rader
                if rad.belopp_inkl_moms is not None
            }
            | sparade
        )


# --- US2-3: bekräftelsen säger att det är en förfrågan -----------------------------------------


def test_us2_s3_bekraftelsen_sager_att_det_ar_en_forfragan(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    meddelande = mejl.till_besokare(_forfragan(regler))

    for innehall in (_text(meddelande), _html(meddelande)):
        assert FORFRAGAN_INTE_BOKNING in innehall
        assert "DP-7K3M9Q" in innehall
        assert "bindande först när DJ Piggvar har bekräftat" in innehall


def test_us2_s3_bekraftelsen_har_sammanfattning_ratt_info_och_integritet(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    text = _text(mejl.till_besokare(_forfragan(regler)))

    assert "mån 14 jun 2027" in text
    assert "Grundpaket" in text
    assert "svara på det här mejlet" in text
    assert f"{BAS_URL}/integritet/" in text
    assert "12 månader efter eventet" in text


# --- US2-4: märkningen Kräver kompletterande offert --------------------------------------------


def test_us2_s4_markning_och_orsak_for_plats_utanfor_prisomradena(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    meddelande = mejl.till_dj(_forfragan(regler, postnummer="11122"))

    assert meddelande["Subject"].startswith(f"[{MARKNING}] Förfrågan DP-7K3M9Q")
    for innehall in (_text(meddelande), _html(meddelande)):
        assert MARKNING in innehall
        assert "Plats utanför prisområdena" in innehall
        assert "exklusive resa" in innehall
    text = _text(meddelande)
    assert text.index(MARKNING) < text.index("DP-7K3M9Q", text.index(MARKNING) + 1)


def test_us2_s4_markning_och_orsak_for_silent_disco(mejl: JinjaMejl, regler: Prisregler) -> None:
    meddelande = mejl.till_dj(_forfragan(regler, tillval=frozenset({"silent_disco"})))

    assert meddelande["Subject"].startswith(f"[{MARKNING}] ")
    assert "Silent disco" in _text(meddelande).split("Event", 1)[0]
    assert "exklusive silent disco" in _text(meddelande)


def test_us2_s4_ingen_markning_nar_priset_ar_komplett(mejl: JinjaMejl, regler: Prisregler) -> None:
    meddelande = mejl.till_dj(_forfragan(regler))

    assert MARKNING not in meddelande["Subject"]
    assert MARKNING not in _text(meddelande)
    assert "exklusive" not in _text(meddelande)


def test_us2_s4_bekraftelsen_har_markningarna_exklusive(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    forfragan = _forfragan(regler, postnummer="11122", tillval=frozenset({"silent_disco"}))

    text = _text(mejl.till_besokare(forfragan))

    assert "exklusive resa" in text
    assert "exklusive silent disco" in text
    assert MARKNING not in text


# --- US2-8: fakturering för företag ------------------------------------------------------------


def test_us2_s8_mejl_till_dj_har_faktureringen_for_foretag(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    text = _text(mejl.till_dj(_forfragan(regler, kundtyp="foretag")))

    for uppgift in (
        "Testbolaget AB",
        "556677-8899",
        "Box 1, 581 01 Linköping",
        "Projekt 42",
        "faktura@exempel.se",
    ):
        assert uppgift in text


def test_us2_s8_mejl_till_dj_har_ingen_fakturering_for_privatperson(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    meddelande = mejl.till_dj(_forfragan(regler))

    for innehall in (_text(meddelande), _html(meddelande)):
        assert "Fakturering" not in innehall
        assert "Organisationsnummer" not in innehall


def test_us2_s8_valfria_faktureringsfalt_utelamnas(mejl: JinjaMejl, regler: Prisregler) -> None:
    forfragan = _forfragan(regler, kundtyp="foretag")
    utan_valfria = dataclasses.replace(
        forfragan,
        fakturering=dataclasses.replace(_fakturering(), fakturareferens=None, faktura_epost=None),
    )

    text = _text(mejl.till_dj(utan_valfria))

    assert "Fakturareferens" not in text
    assert "Fakturamejl" not in text


# --- FR-048, FR-049: svarstid och bokningsvillkor ----------------------------------------------


def test_fr_049_bekraftelsen_har_svarstiden_48_timmar(mejl: JinjaMejl, regler: Prisregler) -> None:
    meddelande = mejl.till_besokare(_forfragan(regler))

    assert SVARSTID in _text(meddelande)
    assert SVARSTID in _html(meddelande)


def test_fr_048_bekraftelsen_lankar_till_bokningsvillkoren_med_datum(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    meddelande = mejl.till_besokare(_forfragan(regler))

    assert f"{BAS_URL}/bokningsvillkor/" in _text(meddelande)
    assert f'href="{BAS_URL}/bokningsvillkor/"' in _html(meddelande)
    assert "lör 12 dec 2026" in _text(meddelande)


# --- Sidfoten med företagsuppgifter ------------------------------------------------------------


def test_bekraftelsens_sidfot_har_foretagsuppgifterna(
    mejl: JinjaMejl, regler: Prisregler, foretag: Foretagsuppgifter
) -> None:
    meddelande = mejl.till_besokare(_forfragan(regler))

    for innehall in (_text(meddelande), _html(meddelande)):
        assert "DJ Piggvar är ett varumärke hos Exempelbolaget AB" in innehall
        assert "556677-8899" in innehall
        assert foretag.momsregistreringsnummer in innehall
        assert "Exempelgatan 1" in innehall
        assert "582 22 Linköping" in innehall
        assert "djpiggvar@exempel.se" in innehall
        assert "013-00 00 00" in innehall


def test_sidfoten_utelamnar_telefon_nar_den_saknas(
    mejl: JinjaMejl, regler: Prisregler, foretag: Foretagsuppgifter
) -> None:
    utan_telefon = dataclasses.replace(foretag, telefon=None)
    sprak = Sprakfil.las(PROJEKTROT / "content" / "sv" / "ui.toml")
    utan = JinjaMejl(
        mallar=PROJEKTROT / "templates",
        sprak=sprak,
        foretag=utan_telefon,
        regler=regler,
        bas_url=BAS_URL,
        villkor_galler_fran=VILLKOR_FRAN,
    )

    assert "013-00 00 00" not in _text(utan.till_besokare(_forfragan(regler)))


# --- Personuppgifter i mejlet till rätt mottagare ----------------------------------------------


def test_mejl_till_dj_har_inga_obehandlade_mallvariabler(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    forfragan = _forfragan(regler, kundtyp="foretag", tillval=frozenset({"toppar"}))
    texter: list[Any] = [
        _text(mejl.till_dj(forfragan)),
        _html(mejl.till_dj(forfragan)),
        _text(mejl.till_besokare(forfragan)),
        _html(mejl.till_besokare(forfragan)),
    ]

    for text in texter:
        assert "{{" not in text
        assert "{%" not in text
        assert "None" not in text


# --- Tokens i mejlen ---------------------------------------------------------------------------


def _tokens_i(css: str, valjare: str) -> dict[str, str]:
    block = re.search(re.escape(valjare) + r"(.*?)\n\}", css, re.DOTALL)
    assert block is not None
    return dict(re.findall(r"--([\w-]+):\s*([^;]+);", block.group(1)))


def test_mejlens_tokens_ar_samma_som_i_designsystemet() -> None:
    """Mejl kan inte läsa CSS-variabler, så mallarna får värdena från en spegel av tokens."""
    css = (PROJEKTROT / "design-system" / "tokens.css").read_text(encoding="utf-8")
    spegel = tomllib.loads((PROJEKTROT / "templates" / "mejl" / "tokens.toml").read_text("utf-8"))

    assert spegel["dag"].items() <= _tokens_i(css, '[data-theme="dag"] {').items()
    assert spegel["rot"].items() <= _tokens_i(css, ":root {").items()
