"""Mejlen för en förfrågan över taket för bekräftelser (T311, FR-059, US2-15, contracts/mejl.md).

En förfrågan som sparades över taket har `mejl_besokare = over_taket` (data-model §5). DJ
Piggvar får sitt mejl med raden i contracts/mejl.md §1 punkt 1a, i HTML-delen och i textdelen.
Bekräftelsen till besökaren skickas inte (§2).
"""

import dataclasses
import email
import email.message
import html
from collections.abc import Iterator
from datetime import UTC, date, datetime, time
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import boto3
import pytest
from moto import mock_aws
from moto.core import DEFAULT_ACCOUNT_ID
from moto.ses import ses_backends

from djpiggvar.foretaget import las_foretagsuppgifter
from djpiggvar.forfragningar import (
    Bokningsforfragan,
    DynamoDbForfragningar,
    Eventuppgifter,
    ForfraganMottagen,
    ForfraganRepository,
    Forfragningsuppgifter,
    Kontaktuppgifter,
    Mejlstatus,
    MinnesForfragningar,
    OmraknatPris,
    Referens,
    Sparad,
)
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.ingangar.sokvagar import BAS_URL
from djpiggvar.prissattning import (
    Kommunkoppling,
    Prisforfragan,
    berakna_prisforslag,
    las_prisregler,
)
from djpiggvar.utskick.adaptrar.jinja_mejl import JinjaMejl, Mejlunderlag
from djpiggvar.utskick.adaptrar.ses import SesMejlSandare
from djpiggvar.utskick.tillampning.skicka_bekraftelser import (
    Utskicksberoenden,
    skicka_bekraftelser,
)

PROJEKTROT = Path(__file__).resolve().parents[2]
REGION = "eu-north-1"
TABELL = "djpiggvar"
DJ_EPOST = "djpiggvar@exempel.se"  # företagets adress i tests/data/foretag.toml
BESOKARE_EPOST = "testa@exempel.se"
SKAPAD = datetime(2027, 3, 1, 12, 30, tzinfo=UTC)
NYCKEL = "DUBBLETT#" + "b" * 64
KOMMUNER = Kommunkoppling({"58222": "0580"}, kommunnamn={"0580": "Linköping"})

# Texterna ordagrant ur specen (US2-15) och contracts/mejl.md §1.
RAD = (
    "Ingen bekräftelse skickades till kunden, eftersom taket för bekräftelsemejl per dygn var nått."
)
RUBRIK = "Förfrågan DP-7K3M9Q som den skickades via"
"""Rubriken (punkt 0). I HTML-delen är adressen en länk, så den lämnas utanför."""
REFERENSNUMMER = "Referensnummer"
"""Etiketten för referensnumret (punkt 2), i HTML-delen och i textdelen."""


class FastVillkor:
    """Bokningsvillkorens datum som ett fast värde, utan nätverk."""

    def galler_fran(self) -> date:
        return date(2026, 12, 12)


def _forfragan(mejl_besokare: Mejlstatus) -> Bokningsforfragan:
    """En mottagen förfrågan med priset räknat av Prissättning, med besökarens mejlstatus."""
    regler = las_prisregler(PROJEKTROT / "config" / "prisregler.toml")
    prisforfragan = Prisforfragan(
        eventtyp="brollop",
        datum=date(2027, 6, 14),
        starttid=time(20, 0),
        timmar=3,
        postnummer="58222",
        tillval=frozenset(),
    )
    uppgifter = Forfragningsuppgifter(
        kontakt=Kontaktuppgifter(
            namn="Testa Testsson", epost=BESOKARE_EPOST, telefon="070-123 45 67", kundtyp="privat"
        ),
        fakturering=None,
        event=Eventuppgifter.fran_prisforfragan(
            prisforfragan, adress="Storgatan 1, Linköping", antal_gaster=80, fritext=None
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
    return dataclasses.replace(forfragan, mejl_besokare=mejl_besokare)


@pytest.fixture
def mejl() -> JinjaMejl:
    underlag = Mejlunderlag(
        sprak=Sprakfil.las(PROJEKTROT / "content" / "sv" / "ui.toml"),
        foretag=las_foretagsuppgifter(PROJEKTROT / "tests" / "data" / "foretag.toml"),
        regler=las_prisregler(PROJEKTROT / "config" / "prisregler.toml"),
        kommuner=KOMMUNER,
        bas_url=BAS_URL,
        villkor=FastVillkor(),
    )
    return JinjaMejl(PROJEKTROT / "templates", underlag)


@pytest.fixture
def aws(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """SES med den verifierade avsändaren och tabellen `djpiggvar`, båda i moto."""
    with mock_aws():
        monkeypatch.setenv("AWS_DEFAULT_REGION", REGION)
        boto3.client("ses").verify_email_identity(EmailAddress=DJ_EPOST)
        klient = boto3.client("dynamodb")
        klient.create_table(
            TableName=TABELL,
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        yield klient


@pytest.fixture(params=["dynamodb", "minne"])
def arkiv(request: pytest.FixtureRequest, aws: Any) -> ForfraganRepository:
    if request.param == "minne":
        return MinnesForfragningar()
    return DynamoDbForfragningar(TABELL, aws)


@pytest.fixture
def over_taket(arkiv: ForfraganRepository) -> Bokningsforfragan:
    """En förfrågan som sparades över taket, som när strömmen startar utskicket."""
    forfragan = _forfragan("over_taket")
    assert arkiv.spara(forfragan, NYCKEL, None) == Sparad()
    return forfragan


def _text(meddelande: EmailMessage) -> str:
    del_ = meddelande.get_body(("plain",))
    assert del_ is not None
    return " ".join(str(del_.get_content()).split())


def _html(meddelande: EmailMessage) -> str:
    del_ = meddelande.get_body(("html",))
    assert del_ is not None
    return " ".join(html.unescape(str(del_.get_content())).split())


def _skickade_till(adress: str) -> list[email.message.Message]:
    """Mejlen till adressen som SES i moto har tagit emot."""
    backend = ses_backends[DEFAULT_ACCOUNT_ID][REGION]
    skickade = [email.message_from_string(m.raw_data) for m in backend.sent_messages]
    return [m for m in skickade if m["To"] and adress in m["To"]]


def _textdel(meddelande: email.message.Message) -> str:
    del_ = meddelande.get_payload(0)
    assert isinstance(del_, email.message.Message)
    innehall = del_.get_payload(decode=True)
    assert isinstance(innehall, bytes)
    return " ".join(innehall.decode("utf-8").split())


# --- Mejlet till DJ Piggvar (contracts/mejl.md §1 punkt 1a) ----------------------------------


@pytest.mark.scenario("001", "us2_s15")
@pytest.mark.parametrize("del_", [_text, _html], ids=["text", "html"])
def test_us2_s15_mejlet_till_dj_har_raden_om_taket(mejl: JinjaMejl, del_: Any) -> None:
    innehall = del_(mejl.till_dj(_forfragan("over_taket")))

    assert RAD in innehall


@pytest.mark.scenario("001", "us2_s15")
@pytest.mark.parametrize("del_", [_text, _html], ids=["text", "html"])
def test_us2_s15_raden_star_efter_rubriken_och_fore_referensnumret(
    mejl: JinjaMejl, del_: Any
) -> None:
    innehall = del_(mejl.till_dj(_forfragan("over_taket")))

    assert innehall.index(RUBRIK) < innehall.index(RAD) < innehall.index(REFERENSNUMMER)


@pytest.mark.scenario("001", "us2_s15")
@pytest.mark.parametrize("status", ["vantar", "skickat"])
def test_us2_s15_mejlet_till_dj_har_inte_raden_under_taket(
    mejl: JinjaMejl, status: Mejlstatus
) -> None:
    meddelande = mejl.till_dj(_forfragan(status))

    assert RAD not in _text(meddelande)
    assert RAD not in _html(meddelande)


# --- Utskicket (contracts/mejl.md §2) --------------------------------------------------------


@pytest.mark.scenario("001", "us2_s15")
def test_us2_s15_over_taket_far_dj_sitt_mejl_med_raden_och_besokaren_inget(
    arkiv: ForfraganRepository, over_taket: Bokningsforfragan, mejl: JinjaMejl
) -> None:
    sandare = SesMejlSandare(boto3.client("sesv2"))
    beroenden = Utskicksberoenden(arkiv=arkiv, byggare=mejl, sandare=sandare)
    handelse = ForfraganMottagen(referens=over_taket.referens, tidpunkt=over_taket.skapad)

    skicka_bekraftelser(handelse, beroenden)

    assert _skickade_till(BESOKARE_EPOST) == []
    [till_dj] = _skickade_till(DJ_EPOST)
    assert RAD in _textdel(till_dj)
    sparad = arkiv.hamta(over_taket.referens)
    assert sparad is not None
    assert (sparad.mejl_dj, sparad.mejl_besokare) == ("skickat", "over_taket")
