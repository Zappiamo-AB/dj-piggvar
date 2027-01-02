"""Mejlens mallar och rendering (T063, contracts/mejl.md): innehåll, ämnesrad och märkning.

Testerna kontrollerar de två mejl som skapas för en förfrågan: till DJ Piggvar och
bekräftelsen till besökaren. Utskicket via SES (T075) och Lambda-hanteraren (T076) har egna
tester i en senare session: omförsök utan dubbletter och `test_us2_s6_mejlfel_larmar`.
"""

import dataclasses
import html
import re
import shutil
import tomllib
from datetime import UTC, date, datetime, time
from email.message import EmailMessage
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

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
from djpiggvar.ingangar.sokvagar import BAS_URL
from djpiggvar.prissattning import (
    Kommunkoppling,
    Prisforfragan,
    Prisregler,
    berakna_prisforslag,
    las_prisregler,
)
from djpiggvar.utskick.adaptrar.jinja_mejl import JinjaMejl, Mejlunderlag

PROJEKTROT = Path(__file__).resolve().parents[2]
VILLKOR_FRAN = date(2026, 12, 12)
SAJTENS_VARD = re.escape(urlsplit(BAS_URL).netloc)
ANDRA_VARDAR = re.compile(rf'(src|href)="https?://(?!{SAJTENS_VARD}|www\.)')
"""En bild eller länk till en annan värd än sajten."""


class FastVillkor:
    """Bokningsvillkorens datum som ett fast värde, utan nätverk."""

    def __init__(self, galler_fran: date) -> None:
        self._galler_fran = galler_fran

    def galler_fran(self) -> date:
        return self._galler_fran


SKAPAD = datetime(2027, 3, 1, 12, 30, tzinfo=UTC)
KOMMUNER = Kommunkoppling(
    {"58222": "0580", "60222": "0581", "11122": "0180", "59010": "okänd"},
    kommunnamn={"0580": "Linköping", "0581": "Norrköping", "0180": "Stockholm"},
)

# Texterna ordagrant ur kontraktet och specen.
MARKNING = "Priset är inte komplett. DJ Piggvar sätter pris på det här i svaret:"
AMNESMARKNING = "[Pris kompletteras i svaret] "
ORSAK_PLATS = "Resa (platsen ligger utanför prisområdena)"
GAMMAL_MARKNING = "Kräver kompletterande offert"
RUBRIK = "Förfrågan DP-7K3M9Q som den skickades via djpiggvar.se"
FORFRAGAN_INTE_BOKNING = "förfrågan och inte en bokning"
SVARSTID = "oftast inom 1–3 dagar"


@pytest.fixture(scope="module")
def regler() -> Prisregler:
    return las_prisregler(PROJEKTROT / "config" / "prisregler.toml")


@pytest.fixture(scope="module")
def foretag() -> Foretagsuppgifter:
    return las_foretagsuppgifter(PROJEKTROT / "tests" / "data" / "foretag.toml")


def _jinja_mejl(regler: Prisregler, foretag: Foretagsuppgifter) -> JinjaMejl:
    underlag = Mejlunderlag(
        sprak=Sprakfil.las(PROJEKTROT / "content" / "sv" / "ui.toml"),
        foretag=foretag,
        regler=regler,
        kommuner=KOMMUNER,
        bas_url=BAS_URL,
        villkor=FastVillkor(VILLKOR_FRAN),
    )
    return JinjaMejl(PROJEKTROT / "templates", underlag)


@pytest.fixture
def mejl(regler: Prisregler, foretag: Foretagsuppgifter) -> JinjaMejl:
    return _jinja_mejl(regler, foretag)


@dataclasses.dataclass(frozen=True)
class Variant:
    """Det som skiljer en testförfrågan från standardförfrågan: ett bröllop i Linköping."""

    eventtyp: str = "brollop"
    kundtyp: str = "privat"
    postnummer: str = "58222"
    tillval: frozenset[str] = frozenset()
    fritext: str | None = "Vi vill ha mycket 80-tal."
    starttid: time = time(20, 0)
    timmar: int = 3


def _forfragan(regler: Prisregler, variant: Variant = Variant()) -> Bokningsforfragan:
    """En mottagen förfrågan med priset räknat av Prissättning, som när den sparas (FR-014)."""
    prisforfragan = Prisforfragan(
        eventtyp=variant.eventtyp,
        datum=date(2027, 6, 14),
        starttid=variant.starttid,
        timmar=variant.timmar,
        postnummer=variant.postnummer,
        tillval=variant.tillval,
    )
    foretag = variant.kundtyp == "foretag"
    uppgifter = Forfragningsuppgifter(
        kontakt=Kontaktuppgifter(
            namn="Testa Testsson",
            epost="testa@exempel.se",
            telefon="070-123 45 67",
            kundtyp=variant.kundtyp,
        ),
        fakturering=_fakturering() if foretag else None,
        event=Eventuppgifter.fran_prisforfragan(
            prisforfragan, adress="Storgatan 1, Linköping", antal_gaster=80, fritext=variant.fritext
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


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_mejl_till_dj_har_ratt_huvud(mejl: JinjaMejl, regler: Prisregler) -> None:
    meddelande = mejl.till_dj(_forfragan(regler))

    assert meddelande["From"] == "DJ Piggvar webbplats <djpiggvar@exempel.se>"
    assert meddelande["To"] == "djpiggvar@exempel.se"
    assert meddelande["Reply-To"] == "Testa Testsson <testa@exempel.se>"
    assert meddelande["Subject"] == "Förfrågan DP-7K3M9Q – Bröllop mån 14 jun 2027, Linköping"


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_mejl_till_dj_har_innehallet_i_ordning(mejl: JinjaMejl, regler: Prisregler) -> None:
    text = _text(mejl.till_dj(_forfragan(regler)))

    ordning = [
        "DP-7K3M9Q",
        "Skickad: mån 1 mar 2027 kl. 13.30",
        "Testa Testsson",
        "Kundtyp: Privatperson",
        "testa@exempel.se",
        "070-123 45 67",
        "Bröllop",
        "mån 14 jun 2027",
        "20:00–23:00",
        "3 timmar",
        "Storgatan 1, Linköping",
        "58222",
        "Kommun: Linköping",
        "80 gäster",
        "Grundpaket",
        "Vi vill ha mycket 80-tal.",
        regler.prisversion,
    ]
    lagen = [text.index(del_) for del_ in ordning]
    assert lagen == sorted(lagen)


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_sluttid_over_midnatt(mejl: JinjaMejl, regler: Prisregler) -> None:
    text = _text(mejl.till_dj(_forfragan(regler, Variant(starttid=time(20, 0), timmar=5))))

    assert "20:00–01:00" in text


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_mejlen_ar_multipart_med_text_och_enkel_html(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    forfragan = _forfragan(regler)

    for meddelande in (mejl.till_dj(forfragan), mejl.till_besokare(forfragan)):
        assert meddelande.get_content_type() == "multipart/alternative"
        html = _html(meddelande)
        assert ANDRA_VARDAR.search(html) is None
        assert 'style="' in html
        assert "<link" not in html


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_mejlet_till_dj_har_ingen_bild(mejl: JinjaMejl, regler: Prisregler) -> None:
    meddelande = mejl.till_dj(_forfragan(regler))

    assert "<img" not in _html(meddelande)
    assert [del_.get_content_type() for del_ in meddelande.walk()] == [
        "multipart/alternative",
        "text/plain",
        "text/html",
    ]


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_html_escapar_besokarens_text(mejl: JinjaMejl, regler: Prisregler) -> None:
    forfragan = _forfragan(regler, Variant(fritext="<script>alert(1)</script>"))

    assert "<script>" not in _html(mejl.till_dj(forfragan))


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_bekraftelse_har_ratt_huvud(mejl: JinjaMejl, regler: Prisregler) -> None:
    meddelande = mejl.till_besokare(_forfragan(regler))

    assert meddelande["From"] == "DJ Piggvar <djpiggvar@exempel.se>"
    assert meddelande["To"] == "testa@exempel.se"
    assert meddelande["Reply-To"] == "djpiggvar@exempel.se"
    assert meddelande["Subject"] == "Vi har tagit emot din förfrågan (DP-7K3M9Q)"


# --- US2-2: samma belopp som den sparade posten ------------------------------------------------


@pytest.mark.scenario("001", "us2_s2")
def test_us2_s2_beloppen_i_bada_mejlen_ar_den_sparade_posten(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    forfragan = _forfragan(regler, Variant(tillval=frozenset({"toppar", "discoljus"})))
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


# --- US2-1: prisraderna på var sin rad i textdelen (T337, issue #170) --------------------------
# Bröllop utanför prisområdena, 5 timmar, toppar, discoljus och silent disco. Beloppen är
# inklusive moms ur config/prisregler.toml, texterna ur content/sv/ui.toml.

PRISRADER_PA_EGNA_RADER = [
    "Grundpaket: DJ, DJ-bänk och 3 timmar: 4 000 kr",
    "2 extra timmar: 2 000 kr",
    "Toppar (högtalare): 1 250 kr",
    "Discoljus: 625 kr",
    "Silent disco – pris lämnas i vårt svar",
    "Resekostnad lämnas i vårt svar",
    "Totalt: 7 875 kr (inkl. moms, varav moms 1 575 kr)",
    "exklusive resa",
    "exklusive silent disco",
]


def _rader(text: str) -> list[str]:
    """Textdelens rader, med hårda mellanslag som vanliga."""
    return [re.sub(r"\s", " ", rad).strip() for rad in text.splitlines()]


@pytest.mark.scenario("001", "us2_s1")
@pytest.mark.parametrize("mottagare", ["till_dj", "till_besokare"])
def test_us2_s1_prisraderna_star_pa_var_sin_rad_i_textdelen(
    mejl: JinjaMejl, regler: Prisregler, mottagare: str
) -> None:
    tillval = frozenset({"toppar", "discoljus", "silent_disco"})
    forfragan = _forfragan(regler, Variant(postnummer="59010", tillval=tillval, timmar=5))

    text = _text(getattr(mejl, mottagare)(forfragan))

    saknas = [rad for rad in PRISRADER_PA_EGNA_RADER if rad not in _rader(text)]
    assert saknas == [], text


# --- US2-16: klubb utan tillval (FR-060, T326) -------------------------------------------------


def _grundpaketets_rad(text: str) -> str:
    """Raden för grundpaketet, från "Grundpaket" till och med beloppet."""
    traff = re.search(r"Grundpaket.*? kr", text)
    assert traff is not None, "mejlet har ingen rad för grundpaketet"
    return traff.group(0)


@pytest.mark.scenario("001", "us2_s16")
def test_us2_s16_bada_mejlen_har_beloppen_for_klubb(mejl: JinjaMejl, regler: Prisregler) -> None:
    """Klubb i Linköping, 4 timmar: grundpaketet 4 000 kr, varav moms 800 kr (US1-14)."""
    forfragan = _forfragan(regler, Variant(eventtyp="klubb", timmar=4))

    for meddelande in (mejl.till_dj(forfragan), mejl.till_besokare(forfragan)):
        text = _text(meddelande)
        assert _belopp(text) == {"4 000 kr", "800 kr"}
        assert "4 timmar" in _grundpaketets_rad(text)
        assert "DJ-bänk" not in _grundpaketets_rad(text)


# --- US2-3: bekräftelsen säger att det är en förfrågan -----------------------------------------


@pytest.mark.scenario("001", "us2_s3")
def test_us2_s3_bekraftelsen_sager_att_det_ar_en_forfragan(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    meddelande = mejl.till_besokare(_forfragan(regler))

    for innehall in (_text(meddelande), _html(meddelande)):
        assert FORFRAGAN_INTE_BOKNING in innehall
        assert "DP-7K3M9Q" in innehall
        assert "bindande först när DJ Piggvar har bekräftat" in innehall
        assert "återkommer" in innehall


@pytest.mark.scenario("001", "us2_s3")
def test_us2_s3_bekraftelsen_har_sammanfattning_ratt_info_och_integritet(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    text = _text(mejl.till_besokare(_forfragan(regler)))

    assert "mån 14 jun 2027" in text
    assert "Grundpaket" in text
    assert "svara på det här mejlet" in text
    assert f"{BAS_URL}/integritet/" in text
    assert "12 månader efter eventet" in text


# --- US2-4: märkningen för pris som saknas, skriven för kunden (revision 9, T269) --------------


def _markningens_rader(innehall: str) -> str:
    """Det som står från märkningen till referensnumret: märkningen och raderna under den."""
    borjan = innehall.index(MARKNING)
    return innehall[borjan : innehall.index("Referensnummer", borjan)]


@pytest.mark.scenario("001", "us2_s4")
def test_us2_s4_markning_och_orsak_for_plats_utanfor_prisomradena(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    meddelande = mejl.till_dj(_forfragan(regler, Variant(postnummer="11122")))

    assert meddelande["Subject"].startswith(f"{AMNESMARKNING}Förfrågan DP-7K3M9Q")
    for innehall in (_text(meddelande), _html(meddelande)):
        assert ORSAK_PLATS in _markningens_rader(innehall)
        assert "exklusive resa" in innehall


@pytest.mark.scenario("001", "us2_s4")
def test_us2_s4_markning_och_orsak_for_silent_disco(mejl: JinjaMejl, regler: Prisregler) -> None:
    meddelande = mejl.till_dj(_forfragan(regler, Variant(tillval=frozenset({"silent_disco"}))))

    assert meddelande["Subject"].startswith(AMNESMARKNING)
    assert "Silent disco" in _markningens_rader(_text(meddelande))
    assert "exklusive silent disco" in _text(meddelande)


@pytest.mark.scenario("001", "us2_s4")
def test_us2_s4_markningen_star_overst_efter_rubriken(mejl: JinjaMejl, regler: Prisregler) -> None:
    meddelande = mejl.till_dj(_forfragan(regler, Variant(postnummer="11122")))

    for innehall in (_text(meddelande), _html(meddelande)):
        assert innehall.index(RUBRIK) < innehall.index(MARKNING) < innehall.index("Referensnummer")


@pytest.mark.scenario("001", "us2_s4")
def test_us2_s4_den_gamla_markningen_finns_inte_kvar(mejl: JinjaMejl, regler: Prisregler) -> None:
    meddelande = mejl.till_dj(_forfragan(regler, Variant(postnummer="11122")))

    for innehall in (meddelande["Subject"], _text(meddelande), _html(meddelande)):
        assert GAMMAL_MARKNING not in innehall
        assert "Plats utanför prisområdena" not in innehall


@pytest.mark.scenario("001", "us2_s4")
def test_us2_s4_ingen_markning_nar_priset_ar_komplett(mejl: JinjaMejl, regler: Prisregler) -> None:
    meddelande = mejl.till_dj(_forfragan(regler))

    assert not meddelande["Subject"].startswith(AMNESMARKNING.strip())
    for innehall in (_text(meddelande), _html(meddelande)):
        assert MARKNING not in innehall
        assert "exklusive" not in innehall


@pytest.mark.scenario("001", "us2_s4")
def test_us2_s4_bekraftelsen_har_markningarna_exklusive(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    forfragan = _forfragan(regler, Variant(postnummer="11122", tillval=frozenset({"silent_disco"})))
    meddelande = mejl.till_besokare(forfragan)

    assert AMNESMARKNING.strip() not in meddelande["Subject"]
    for innehall in (_text(meddelande), _html(meddelande)):
        assert "exklusive resa" in innehall
        assert "exklusive silent disco" in innehall
        assert MARKNING not in innehall
        assert GAMMAL_MARKNING not in innehall


# --- US2-14: DJ-mejlet är ett original att citera (revision 9, T270) ---------------------------


def _etikett_i_html(etikett: str) -> re.Pattern[str]:
    """En etikett eller rubrik som står ensam i ett element, som `<td>Prisområde</td>`."""
    return re.compile(rf">\s*{re.escape(etikett)}\s*<")


@pytest.mark.scenario("001", "us2_s14")
def test_us2_s14_textdelen_borjar_med_rubriken(mejl: JinjaMejl, regler: Prisregler) -> None:
    text = _text(mejl.till_dj(_forfragan(regler)))

    assert text.strip().splitlines()[0] == RUBRIK


@pytest.mark.scenario("001", "us2_s14")
def test_us2_s14_html_delen_borjar_med_rubriken(mejl: JinjaMejl, regler: Prisregler) -> None:
    html_del = _html(mejl.till_dj(_forfragan(regler)))
    innehall = html_del[html_del.index("<body") :]

    assert _etikett_i_html(RUBRIK).search(innehall)
    assert innehall.index(RUBRIK) < innehall.index("Referensnummer")


@pytest.mark.scenario("001", "us2_s14")
def test_us2_s14_resezonen_star_som_prisomrade(mejl: JinjaMejl, regler: Prisregler) -> None:
    meddelande = mejl.till_dj(_forfragan(regler))

    assert "Prisområde: Linköping" in _text(meddelande)
    assert "Zon:" not in _text(meddelande)
    assert _etikett_i_html("Prisområde").search(_html(meddelande))
    assert not _etikett_i_html("Zon").search(_html(meddelande))


@pytest.mark.scenario("001", "us2_s14")
def test_us2_s14_kommunen_har_kvar_sin_etikett(mejl: JinjaMejl, regler: Prisregler) -> None:
    """Ägarens beslut 2026-12-19: bara zonens etikett byts, "Kommun" står kvar."""
    meddelande = mejl.till_dj(_forfragan(regler))

    assert "Kommun: Linköping" in _text(meddelande)
    assert _etikett_i_html("Kommun").search(_html(meddelande))


@pytest.mark.scenario("001", "us2_s14")
def test_us2_s14_besokarens_meddelande_star_under_meddelande(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    meddelande = mejl.till_dj(_forfragan(regler))

    assert "\nMeddelande\nVi vill ha mycket 80-tal." in _text(meddelande)
    assert _etikett_i_html("Meddelande").search(_html(meddelande))
    for innehall in (_text(meddelande), _html(meddelande)):
        assert "Meddelande från besökaren" not in innehall


@pytest.mark.scenario("001", "us2_s14")
def test_us2_s14_prisreglernas_version_star_som_priset_raknat_enligt(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    meddelande = mejl.till_dj(_forfragan(regler))
    version = f"Priset räknat enligt prisreglerna version {regler.prisversion}"

    for innehall in (_text(meddelande), _html(meddelande)):
        assert version in innehall
        assert "Prisregler version" not in innehall


@pytest.mark.scenario("001", "us2_s14")
def test_us2_s14_bekraftelsen_har_inte_rubriken(mejl: JinjaMejl, regler: Prisregler) -> None:
    """Ägarens beslut 2026-12-19: bekräftelsen till besökaren ändras inte (contracts/mejl.md §2)."""
    meddelande = mejl.till_besokare(_forfragan(regler))

    for innehall in (_text(meddelande), _html(meddelande)):
        assert "som den skickades via" not in innehall
        assert "Prisområde" not in innehall


# --- US1-13: rökmaskin, ett tillval utan pris (T263) -------------------------------------------

ROKMASKIN_RAD = "Rökmaskin – pris lämnas i vårt svar"


@pytest.mark.scenario("001", "us1_s13")
def test_us1_s13_mejl_till_dj_med_rokmaskin(mejl: JinjaMejl, regler: Prisregler) -> None:
    meddelande = mejl.till_dj(_forfragan(regler, Variant(tillval=frozenset({"rokmaskin"}))))

    assert meddelande["Subject"].startswith(AMNESMARKNING)
    for innehall in (_text(meddelande), _html(meddelande)):
        assert "Rökmaskin" in _markningens_rader(innehall)
    for innehall in (_text(meddelande), _html(meddelande)):
        assert ROKMASKIN_RAD in innehall
        assert "exklusive rökmaskin" in innehall
        assert "exklusive silent disco" not in innehall


@pytest.mark.scenario("001", "us1_s13")
def test_us1_s13_bekraftelsen_med_rokmaskin_och_silent_disco_har_bada_markningarna(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    tillval = frozenset({"rokmaskin", "silent_disco"})
    meddelande = mejl.till_besokare(_forfragan(regler, Variant(tillval=tillval)))

    for innehall in (_text(meddelande), _html(meddelande)):
        assert ROKMASKIN_RAD in innehall
        assert "exklusive rökmaskin" in innehall
        assert "exklusive silent disco" in innehall


# --- US2-8: fakturering för företag ------------------------------------------------------------


@pytest.mark.scenario("001", "us2_s8")
def test_us2_s8_mejl_till_dj_har_faktureringen_for_foretag(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    text = _text(mejl.till_dj(_forfragan(regler, Variant(kundtyp="foretag"))))

    for uppgift in (
        "Testbolaget AB",
        "556677-8899",
        "Box 1, 581 01 Linköping",
        "Projekt 42",
        "faktura@exempel.se",
    ):
        assert uppgift in text


@pytest.mark.scenario("001", "us2_s8")
def test_us2_s8_mejl_till_dj_har_ingen_fakturering_for_privatperson(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    meddelande = mejl.till_dj(_forfragan(regler))

    for innehall in (_text(meddelande), _html(meddelande)):
        assert "Fakturering" not in innehall
        assert "Organisationsnummer" not in innehall


@pytest.mark.scenario("001", "us2_s8")
def test_us2_s8_valfria_faktureringsfalt_utelamnas(mejl: JinjaMejl, regler: Prisregler) -> None:
    forfragan = _forfragan(regler, Variant(kundtyp="foretag"))
    utan_valfria = dataclasses.replace(
        forfragan,
        fakturering=dataclasses.replace(_fakturering(), fakturareferens=None, faktura_epost=None),
    )

    text = _text(mejl.till_dj(utan_valfria))

    assert "Fakturareferens" not in text
    assert "Fakturamejl" not in text


# --- FR-048, FR-049: svarstid och bokningsvillkor ----------------------------------------------


def test_fr_049_bekraftelsen_har_svarstiden_oftast_inom_1_3_dagar(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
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
    utan = _jinja_mejl(regler, dataclasses.replace(foretag, telefon=None))

    assert "013-00 00 00" not in _text(utan.till_besokare(_forfragan(regler)))


# --- Personuppgifter i mejlet till rätt mottagare ----------------------------------------------


def test_mejl_till_dj_har_inga_obehandlade_mallvariabler(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    forfragan = _forfragan(regler, Variant(kundtyp="foretag", tillval=frozenset({"toppar"})))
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


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_mejlet_till_dj_visar_kommunens_namn_och_inte_koden(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    meddelande = mejl.till_dj(_forfragan(regler, Variant(postnummer="60222")))

    assert meddelande["Subject"].endswith(", Norrköping")
    for innehall in (_text(meddelande), _html(meddelande)):
        assert "Norrköping" in innehall
        assert "0581" not in innehall


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_okand_kommun_visar_postnumret_i_amnet_och_inte_okand(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    meddelande = mejl.till_dj(_forfragan(regler, Variant(postnummer="59010")))

    assert meddelande["Subject"].endswith(", 590 10")
    assert "okänd" not in meddelande["Subject"]


# --- Ämnesraden är titeln i HTML-delen ---------------------------------------------------------


def _titel(html_del: str) -> str:
    traff = re.search(r"<title>(.*?)</title>", html_del, re.DOTALL)
    assert traff is not None
    return html.unescape(traff.group(1))


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_titeln_i_html_ar_amnesraden_i_bada_mejlen(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    forfragan = _forfragan(regler, Variant(postnummer="11122"))

    for meddelande in (mejl.till_dj(forfragan), mejl.till_besokare(forfragan)):
        assert _titel(_html(meddelande)) == meddelande["Subject"]


# --- Text i textdelen ska inte HTML-escapas ----------------------------------------------------


def test_textdelarna_escapar_inte_och_i_texterna(
    regler: Prisregler, foretag: Foretagsuppgifter
) -> None:
    mejl_med_och = _jinja_mejl(regler, dataclasses.replace(foretag, bolagsnamn="Smith & Söner AB"))
    forfragan = _forfragan(regler, Variant(fritext="Rock & Roll"))

    for meddelande in (mejl_med_och.till_besokare(forfragan), mejl_med_och.till_dj(forfragan)):
        text = _text(meddelande)
        assert "&amp;" not in text
        assert "&#" not in text
    assert "Smith & Söner AB" in _text(mejl_med_och.till_besokare(forfragan))
    assert "Smith &amp; Söner AB" in _html(mejl_med_och.till_besokare(forfragan))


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


def test_mejlmallarna_har_inga_hardkodade_varden() -> None:
    """Färger, mått och typsnitt kommer från tokens.toml (CLAUDE.md regel 5)."""
    hardkodat = re.compile(
        r"#[0-9a-fA-F]{3,8}\b|\d\s*(?:px|em|rem|pt)\b|font-weight:\s*\d|[;\"]font:"
    )
    for mall in (PROJEKTROT / "templates" / "mejl").glob("*.html.j2"):
        assert hardkodat.findall(mall.read_text(encoding="utf-8")) == [], mall.name


def _textfont_i(css: str) -> dict[str, tuple[str, str, str]]:
    """`--text-body-strong: 600 16px/1.5 var(…)` blir ("600", "16px", "1.5")."""
    fonter = re.findall(r"--text-([\w-]+):\s*(\d+) ([\d.]+px)/([\d.]+) ", css)
    return {namn: (vikt, storlek, rad) for namn, vikt, storlek, rad in fonter}


def test_mejlens_textstilar_ar_samma_som_i_designsystemet() -> None:
    css = (PROJEKTROT / "design-system" / "tokens.css").read_text(encoding="utf-8")
    spegel = tomllib.loads((PROJEKTROT / "templates" / "mejl" / "tokens.toml").read_text("utf-8"))

    designsystemet = _textfont_i(css)
    assert spegel["text"]
    for namn, stil in spegel["text"].items():
        assert (stil["weight"], stil["size"], stil["line-height"]) == designsystemet[namn]


def test_t462_mejlen_speglar_ui_i_stallet_for_body() -> None:
    """Sajtens brödtext växer, men mejlen behåller 16 px / 1,5 från `ui` (research R65)."""
    spegel = tomllib.loads((PROJEKTROT / "templates" / "mejl" / "tokens.toml").read_text("utf-8"))

    assert "body" not in spegel["text"]
    assert spegel["text"].get("ui") == {"weight": "400", "size": "16px", "line-height": "1.5"}


def test_t462_mejlens_textstorlekar_ar_oforandrade(mejl: JinjaMejl, regler: Prisregler) -> None:
    """Brödtexten och mellanrubrikerna är 16 px och rubriken 20 px, som före T462."""
    forfragan = _forfragan(regler)

    for meddelande in (mejl.till_dj(forfragan), mejl.till_besokare(forfragan)):
        html_del = _html(meddelande)
        assert set(re.findall(r"font-size:([^;\"]+)", html_del)) == {"16px", "20px"}
        assert re.search(r"<body [^>]*font-size:16px;[^>]*line-height:1\.5[;\"]", html_del)


def test_mejlens_css_ar_giltig_utan_font_utan_storlek(mejl: JinjaMejl, regler: Prisregler) -> None:
    forfragan = _forfragan(regler)

    for meddelande in (mejl.till_dj(forfragan), mejl.till_besokare(forfragan)):
        for stil in re.findall(r'style="([^"]*)"', _html(meddelande)):
            assert not re.search(r"(^|;)\s*font:", stil), stil


# --- US2-10: loggan och länken för att ändra förfrågan -----------------------------------------

LANK_TEXT = "Ändra och skicka en ny förfrågan"
LOGGA = PROJEKTROT / "templates" / "mejl" / "logga.png"
LOGGA_MAX_BYTES = 20 * 1024
LOGGA_BREDD_PX = 240
PERSONUPPGIFTER = ("Testa", "testa@exempel.se", "070-123", "Storgatan", "Testbolaget")


def _delar(meddelande: EmailMessage) -> list[str]:
    return [del_.get_content_type() for del_ in meddelande.walk()]


def _bild(meddelande: EmailMessage) -> EmailMessage:
    bilder = [del_ for del_ in meddelande.walk() if del_.get_content_maintype() == "image"]
    assert len(bilder) == 1
    return bilder[0]


def _lank_i_text(text: str) -> str:
    traff = re.search(rf"{LANK_TEXT}: (\S+)", text)
    assert traff is not None
    return traff.group(1)


def _lank_i_html(html_del: str) -> str:
    traff = re.search(rf'<a href="([^"]+)"[^>]*>{LANK_TEXT}</a>', html_del)
    assert traff is not None
    return html.unescape(traff.group(1))


@pytest.mark.scenario("001", "us2_s10")
def test_us2_s10_bekraftelsen_ar_text_och_html_med_inbaddad_logga(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    meddelande = mejl.till_besokare(_forfragan(regler))

    assert _delar(meddelande) == [
        "multipart/alternative",
        "text/plain",
        "multipart/related",
        "text/html",
        "image/png",
    ]


@pytest.mark.scenario("001", "us2_s10")
def test_us2_s10_loggan_ar_inbaddad_med_content_id_och_inte_en_bilaga(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    meddelande = mejl.till_besokare(_forfragan(regler))
    bild = _bild(meddelande)
    content_id = str(bild["Content-ID"]).strip("<>")

    assert content_id
    assert bild.get_content_disposition() == "inline"
    assert f'src="cid:{content_id}"' in _html(meddelande)


def test_loggans_content_id_har_sajtens_adress(mejl: JinjaMejl, regler: Prisregler) -> None:
    """Id:t byts med sajtens adress (ägarens beslut 2026-12-30, T426)."""
    bild = _bild(mejl.till_besokare(_forfragan(regler)))

    assert bild["Content-ID"] == "<logga@djpiggvar.se>"


@pytest.mark.scenario("001", "us2_s10")
def test_us2_s10_loggan_har_alt_text_och_visas_120_px_bred(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    img = re.search(r"<img[^>]*>", _html(mejl.till_besokare(_forfragan(regler))))

    assert img is not None
    assert 'alt="DJ Piggvar"' in img.group(0)
    assert 'width="120"' in img.group(0)


@pytest.mark.scenario("001", "us2_s10")
def test_us2_s10_loggan_ligger_overst_i_html_delen(mejl: JinjaMejl, regler: Prisregler) -> None:
    html_del = _html(mejl.till_besokare(_forfragan(regler)))

    assert html_del.index("<img") < html_del.index("Tack för din förfrågan")


@pytest.mark.scenario("001", "us2_s10")
def test_us2_s10_loggan_ar_240_px_bred_och_hogst_20_kb() -> None:
    bytes_ = LOGGA.read_bytes()
    bredd = int.from_bytes(bytes_[16:20], "big")  # IHDR: bredden i PNG-huvudet

    assert bytes_[:8] == b"\x89PNG\r\n\x1a\n"
    assert bredd == LOGGA_BREDD_PX
    assert len(bytes_) <= LOGGA_MAX_BYTES


@pytest.mark.scenario("001", "us2_s10")
def test_us2_s10_loggan_laser_fran_mallkatalogen_och_inte_fran_designsystemet(
    regler: Prisregler, foretag: Foretagsuppgifter, tmp_path: Path
) -> None:
    """Lambdan har bara `templates/`, inte `design-system/` (scripts/paketera_lambda.sh)."""
    mallar = tmp_path / "templates"
    shutil.copytree(PROJEKTROT / "templates", mallar)
    egen = b"\x89PNG\r\n\x1a\negen logga"
    (mallar / "mejl" / "logga.png").write_bytes(egen)
    underlag = Mejlunderlag(
        sprak=Sprakfil.las(PROJEKTROT / "content" / "sv" / "ui.toml"),
        foretag=foretag,
        regler=regler,
        kommuner=KOMMUNER,
        bas_url=BAS_URL,
        villkor=FastVillkor(VILLKOR_FRAN),
    )

    meddelande = JinjaMejl(mallar, underlag).till_besokare(_forfragan(regler))

    assert _bild(meddelande).get_payload(decode=True) == egen


@pytest.mark.scenario("001", "us2_s10")
def test_us2_s10_loggan_i_mejlet_ar_filen_i_mallkatalogen(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    meddelande = mejl.till_besokare(_forfragan(regler))

    assert _bild(meddelande).get_payload(decode=True) == LOGGA.read_bytes()


@pytest.mark.scenario("001", "us2_s10")
def test_us2_s10_ingenting_hamtas_utifran(mejl: JinjaMejl, regler: Prisregler) -> None:
    html_del = _html(mejl.till_besokare(_forfragan(regler)))

    assert re.search(r'src="(?!cid:)', html_del) is None
    assert "url(" not in html_del


@pytest.mark.scenario("001", "us2_s10")
def test_us2_s10_bada_delarna_har_lanken_till_pris_och_boka_med_eventets_uppgifter(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    forfragan = _forfragan(regler, Variant(tillval=frozenset({"toppar", "discoljus"})))
    meddelande = mejl.till_besokare(forfragan)

    for lank in (_lank_i_text(_text(meddelande)), _lank_i_html(_html(meddelande))):
        delar = urlsplit(lank)
        assert f"{delar.scheme}://{delar.netloc}{delar.path}" == f"{BAS_URL}/pris-och-boka/"
        assert parse_qs(delar.query) == {
            "eventtyp": ["brollop"],
            "datum": ["2027-06-14"],
            "starttid": ["20:00"],
            "timmar": ["3"],
            "postnummer": ["58222"],
            "tillval": ["discoljus", "toppar"],
        }


@pytest.mark.scenario("001", "us2_s11")
def test_us2_s11_lanken_har_postnumret_som_fem_siffror_aven_med_udda_blanksteg(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    forfragan = _forfragan(regler, Variant(postnummer=" 582  22 "))
    meddelande = mejl.till_besokare(forfragan)

    for lank in (_lank_i_text(_text(meddelande)), _lank_i_html(_html(meddelande))):
        assert parse_qs(urlsplit(lank).query)["postnummer"] == ["58222"]


@pytest.mark.scenario("001", "us2_s10")
def test_us2_s10_lanken_utelamnar_tillval_nar_inga_ar_valda(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    meddelande = mejl.till_besokare(_forfragan(regler))

    assert "tillval" not in parse_qs(urlsplit(_lank_i_text(_text(meddelande))).query)
    assert "tillval" not in parse_qs(urlsplit(_lank_i_html(_html(meddelande))).query)


@pytest.mark.scenario("001", "us2_s10")
def test_us2_s10_lanken_har_inga_personuppgifter(mejl: JinjaMejl, regler: Prisregler) -> None:
    forfragan = _forfragan(regler, Variant(kundtyp="foretag", tillval=frozenset({"toppar"})))
    meddelande = mejl.till_besokare(forfragan)

    for lank in (_lank_i_text(_text(meddelande)), _lank_i_html(_html(meddelande))):
        for uppgift in PERSONUPPGIFTER:
            assert uppgift not in lank


@pytest.mark.scenario("001", "us2_s10")
def test_us2_s10_lanken_i_html_ar_en_riktig_lank_med_escapad_et_tecken(
    mejl: JinjaMejl, regler: Prisregler
) -> None:
    html_del = _html(mejl.till_besokare(_forfragan(regler)))

    assert f'href="{BAS_URL}/pris-och-boka/?' in html_del
    assert "&amp;datum=" in html_del


# --- US3-9: länkarna i mejlen har kontrast och är understrukna (FR-058, T253) ------------------

MINSTA_KONTRAST = 4.5  # WCAG 2.1 AA, kriterium 1.4.3 (FR-058)


def _lankar_i(html_del: str) -> list[str]:
    lankar = re.findall(r"<a\b[^>]*>", html_del)
    assert lankar, "mejlet har inga länkar"
    return lankar


def _textfarg(lank: str) -> str:
    """Länkens färg ur stilen. Utan den visar mejlklienten sin förvalda blå färg."""
    farg = re.search(r'style="[^"]*(?<![\w-])color:\s*(#[0-9a-fA-F]{6})', lank)
    assert farg, f"länken har ingen egen färg: {lank}"
    return farg.group(1)


def _mejlets_bakgrund() -> str:
    """Länkarna står i mejlets ruta, som har bakgrunden `surface` i temat Dag (bas.html.j2)."""
    spegel = tomllib.loads((PROJEKTROT / "templates" / "mejl" / "tokens.toml").read_text("utf-8"))
    return str(spegel["dag"]["surface"])


@pytest.mark.scenario("001", "us3_s9")
def test_us3_s9_mejlets_lankar_har_kontrast_mot_bakgrunden(
    mejl: JinjaMejl, regler: Prisregler, kontrast: Any, hex_till_rgb: Any
) -> None:
    bakgrund = hex_till_rgb(_mejlets_bakgrund())
    for lank in _lankar_i(_html(mejl.till_besokare(_forfragan(regler)))):
        varde = kontrast(hex_till_rgb(_textfarg(lank)), bakgrund)
        assert varde >= MINSTA_KONTRAST, f"{varde:.2f}:1 för {lank}"


@pytest.mark.scenario("001", "us3_s9")
def test_us3_s9_mejlets_lankar_ar_understrukna(mejl: JinjaMejl, regler: Prisregler) -> None:
    """Mejlklienterna stryker under länkar, så länge mallen inte tar bort det."""
    for lank in _lankar_i(_html(mejl.till_besokare(_forfragan(regler)))):
        assert not re.search(r"text-decoration(?:-line)?:\s*none", lank), lank
