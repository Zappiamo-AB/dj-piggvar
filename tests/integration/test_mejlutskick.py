"""Mejlutskicket mot SES i moto (T063, T075, contracts/mejl.md, data-model §5).

Två mejl skickas för varje sparad förfrågan. Varje mejl har en egen status som ändras villkorat,
så att ett omförsök aldrig skickar samma mejl två gånger. Lambda-hanteraren och larmet vid
sista försöket (T076, `test_us2_s6_mejlfel_larmar`) har egna tester i en senare session.
"""

import email
import email.message
import re
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, date, datetime, time
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import boto3
import pytest
from boto3.dynamodb.types import TypeDeserializer
from moto import mock_aws
from moto.core import DEFAULT_ACCOUNT_ID
from moto.ses import ses_backends

from djpiggvar.foretaget import Foretagsuppgifter, las_foretagsuppgifter
from djpiggvar.forfragningar import (
    Bokningsforfragan,
    DynamoDbForfragningar,
    Eventuppgifter,
    Faktureringsuppgifter,
    ForfraganMottagen,
    ForfraganRepository,
    Forfragningsuppgifter,
    Kontaktuppgifter,
    MinnesForfragningar,
    OmraknatPris,
    Referens,
    Sparad,
)
from djpiggvar.gemensamt.adaptrar.mallar import kronor
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.gemensamt.doman.organisationsnummer import Organisationsnummer
from djpiggvar.ingangar.sokvagar import BAS_URL
from djpiggvar.prissattning import (
    Kommunkoppling,
    Prisforfragan,
    berakna_prisforslag,
    las_prisregler,
)
from djpiggvar.utskick.adaptrar.jinja_mejl import JinjaMejl, Mejlunderlag
from djpiggvar.utskick.adaptrar.ses import SesMejlSandare
from djpiggvar.utskick.doman.mejlutskick import MAX_FORSOK
from djpiggvar.utskick.tillampning.portar import SandningMisslyckades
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
NYCKEL = "DUBBLETT#" + "a" * 64
REFERENS = Referens("DP-7K3M9Q")


class FastVillkor:
    """Bokningsvillkorens datum som ett fast värde, utan nätverk."""

    def __init__(self, galler_fran: date) -> None:
        self._galler_fran = galler_fran

    def galler_fran(self) -> date:
        return self._galler_fran


KOMMUNER = Kommunkoppling({"58222": "0580"}, kommunnamn={"0580": "Linköping"})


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


def _ny_forfragan() -> Bokningsforfragan:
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
        referens=REFERENS, skapad=SKAPAD, uppgifter=uppgifter, pris=pris
    )
    return forfragan


@pytest.fixture
def forfragan(arkiv: ForfraganRepository) -> Bokningsforfragan:
    """En sparad förfrågan, som när strömmen startar utskicket."""
    ny = _ny_forfragan()
    assert arkiv.spara(ny, NYCKEL, None) == Sparad()
    return ny


@pytest.fixture
def foretag() -> Foretagsuppgifter:
    return las_foretagsuppgifter(PROJEKTROT / "tests" / "data" / "foretag.toml")


@pytest.fixture
def mejl(foretag: Foretagsuppgifter) -> JinjaMejl:
    underlag = Mejlunderlag(
        sprak=Sprakfil.las(PROJEKTROT / "content" / "sv" / "ui.toml"),
        foretag=foretag,
        regler=las_prisregler(PROJEKTROT / "config" / "prisregler.toml"),
        kommuner=KOMMUNER,
        bas_url=BAS_URL,
        villkor=FastVillkor(date(2026, 12, 12)),
    )
    return JinjaMejl(PROJEKTROT / "templates", underlag)


class SandareSomNekar:
    """SES-adaptern, men sändningar till de angivna adresserna misslyckas."""

    def __init__(self, ses: SesMejlSandare, nekade: set[str]) -> None:
        self._ses = ses
        self._nekade = nekade

    def skicka(self, meddelande: EmailMessage) -> str:
        if str(meddelande["To"]) in self._nekade:
            raise SandningMisslyckades("SES nekade mejlet")
        return self._ses.skicka(meddelande)


def _handelse(forfragan: Bokningsforfragan) -> ForfraganMottagen:
    return ForfraganMottagen(referens=forfragan.referens, tidpunkt=forfragan.skapad)


class ArkivDarSatningenAlltidSlarFel:
    """Arkivet, men mejlstatusen är redan ändrad av ett annat försök när sändaren är klar."""

    def __init__(self, arkiv: ForfraganRepository) -> None:
        self._arkiv = arkiv

    def __getattr__(self, namn: str) -> Any:
        return getattr(self._arkiv, namn)

    def satt_mejlstatus(self, referens: Referens, mottagare: Any, status: Any) -> bool:
        self._arkiv.satt_mejlstatus(referens, mottagare, status)
        return False


def _beroenden(
    arkiv: ForfraganRepository, mejl: JinjaMejl, nekade: set[str] | None = None
) -> Utskicksberoenden:
    ses = SesMejlSandare(boto3.client("sesv2"))
    sandare = SandareSomNekar(ses, nekade) if nekade else ses
    return Utskicksberoenden(arkiv=arkiv, byggare=mejl, sandare=sandare)


def _skickade() -> list[email.message.Message]:
    """Mejlen som SES i moto har tagit emot, med huvudena som SES fick dem."""
    backend = ses_backends[DEFAULT_ACCOUNT_ID][REGION]
    return [email.message_from_string(m.raw_data) for m in backend.sent_messages]


def _till(adress: str) -> list[email.message.Message]:
    return [m for m in _skickade() if m["To"] and adress in m["To"]]


def _belopp(meddelande: email.message.Message) -> set[str]:
    text = meddelande.get_payload(0).get_payload(decode=True).decode("utf-8")  # type: ignore[union-attr]
    return {re.sub(r"\s", " ", belopp) for belopp in re.findall(r"\d[\d\s ]* kr", text)}


# --- US2-1: Reply-To i båda mejlen ---------------------------------------------------------


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_mejlet_till_dj_skickas_med_reply_till_besokaren(
    arkiv: ForfraganRepository, forfragan: Bokningsforfragan, mejl: JinjaMejl
) -> None:
    skicka_bekraftelser(_handelse(forfragan), _beroenden(arkiv, mejl))

    till_dj = _till(DJ_EPOST)
    assert len(till_dj) == 1
    assert BESOKARE_EPOST in till_dj[0]["Reply-To"]


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_bekraftelsen_skickas_till_besokaren_med_reply_till_dj(
    arkiv: ForfraganRepository, forfragan: Bokningsforfragan, mejl: JinjaMejl
) -> None:
    skicka_bekraftelser(_handelse(forfragan), _beroenden(arkiv, mejl))

    till_besokare = _till(BESOKARE_EPOST)
    assert len(till_besokare) == 1
    assert DJ_EPOST in till_besokare[0]["Reply-To"]


# --- US2-2: samma belopp som den sparade posten --------------------------------------------


@pytest.mark.scenario("001", "us2_s2")
def test_us2_s2_beloppen_i_de_skickade_mejlen_ar_den_sparade_posten(
    aws: Any, mejl: JinjaMejl
) -> None:
    arkiv = DynamoDbForfragningar(TABELL, aws)
    ny = _ny_forfragan()
    arkiv.spara(ny, NYCKEL, None)

    skicka_bekraftelser(_handelse(ny), _beroenden(arkiv, mejl))

    assert len(_till(DJ_EPOST)) == 1
    assert len(_till(BESOKARE_EPOST)) == 1
    sparat = _post(aws)["prisforslag"]
    for belopp in (sparat["summa_inkl_moms"], sparat["moms"]):
        forvantat = _utan_blanksteg(kronor(int(belopp)))
        for meddelande in _skickade():
            assert forvantat in {_utan_blanksteg(b) for b in _belopp(meddelande)}


def _utan_blanksteg(text: str) -> str:
    return re.sub(r"\s", "", text)


def _post(klient: Any) -> dict[str, Any]:
    svar = klient.get_item(TableName=TABELL, Key={"pk": {"S": f"FORFRAGAN#{REFERENS.varde}"}})
    avkodare = TypeDeserializer()
    return {falt: avkodare.deserialize(varde) for falt, varde in svar["Item"].items()}


# --- US2-6: statusövergångar och omförsök --------------------------------------------------


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_lyckat_utskick_ger_status_skickat_for_bada(
    arkiv: ForfraganRepository, forfragan: Bokningsforfragan, mejl: JinjaMejl
) -> None:
    resultat = skicka_bekraftelser(_handelse(forfragan), _beroenden(arkiv, mejl))

    status = arkiv.utskicksstatus(REFERENS)
    assert status is not None
    assert (status.mejl_dj, status.mejl_besokare, status.forsok) == ("skickat", "skickat", 0)
    assert not resultat.kvarstar


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_mejlfel_till_dj_ger_omforsok_och_bekraftelsen_skickas_anda(
    arkiv: ForfraganRepository, forfragan: Bokningsforfragan, mejl: JinjaMejl
) -> None:
    resultat = skicka_bekraftelser(_handelse(forfragan), _beroenden(arkiv, mejl, nekade={DJ_EPOST}))

    status = arkiv.utskicksstatus(REFERENS)
    assert status is not None
    assert (status.mejl_dj, status.mejl_besokare, status.forsok) == ("vantar", "skickat", 1)
    assert resultat.kvarstar
    assert len(_till(BESOKARE_EPOST)) == 1


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_omforsok_skickar_inte_ett_mejl_som_redan_ar_skickat(
    arkiv: ForfraganRepository, forfragan: Bokningsforfragan, mejl: JinjaMejl
) -> None:
    skicka_bekraftelser(_handelse(forfragan), _beroenden(arkiv, mejl, nekade={DJ_EPOST}))

    omforsok = skicka_bekraftelser(_handelse(forfragan), _beroenden(arkiv, mejl))

    assert not omforsok.kvarstar
    assert len(_till(DJ_EPOST)) == 1
    assert len(_till(BESOKARE_EPOST)) == 1


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_ett_utskick_efter_ett_lyckat_skickar_inget_nytt(
    arkiv: ForfraganRepository, forfragan: Bokningsforfragan, mejl: JinjaMejl
) -> None:
    skicka_bekraftelser(_handelse(forfragan), _beroenden(arkiv, mejl))

    skicka_bekraftelser(_handelse(forfragan), _beroenden(arkiv, mejl))

    assert len(_skickade()) == 2


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_sista_forsoket_ger_status_misslyckat(
    arkiv: ForfraganRepository, forfragan: Bokningsforfragan, mejl: JinjaMejl
) -> None:
    beroenden = _beroenden(arkiv, mejl, nekade={DJ_EPOST})
    for _ in range(MAX_FORSOK - 1):
        assert skicka_bekraftelser(_handelse(forfragan), beroenden).kvarstar

    sista = skicka_bekraftelser(_handelse(forfragan), beroenden)

    status = arkiv.utskicksstatus(REFERENS)
    assert status is not None
    assert (status.mejl_dj, status.mejl_besokare, status.forsok) == (
        "misslyckat",
        "skickat",
        MAX_FORSOK,
    )
    assert not sista.kvarstar
    assert sista.misslyckade == ("dj",)


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_ett_senare_utskick_rapporterar_ett_mejl_som_redan_ar_misslyckat(
    arkiv: ForfraganRepository, forfragan: Bokningsforfragan, mejl: JinjaMejl
) -> None:
    beroenden = _beroenden(arkiv, mejl, nekade={DJ_EPOST})
    for _ in range(MAX_FORSOK):
        skicka_bekraftelser(_handelse(forfragan), beroenden)

    senare = skicka_bekraftelser(_handelse(forfragan), _beroenden(arkiv, mejl))

    assert senare.misslyckade == ("dj",)
    assert not senare.kvarstar
    assert len(_till(DJ_EPOST)) == 0


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_ses_nekar_en_overifierad_avsandare(
    aws: Any, mejl: JinjaMejl, foretag: Foretagsuppgifter
) -> None:
    del aws
    meddelande = EmailMessage()
    meddelande["From"] = "Någon <annan@exempel.se>"
    meddelande["To"] = BESOKARE_EPOST
    meddelande.set_content("hej")

    with pytest.raises(SandningMisslyckades):
        SesMejlSandare(boto3.client("sesv2")).skicka(meddelande)


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_en_forfragan_som_saknas_ger_fel(
    arkiv: ForfraganRepository, forfragan: Bokningsforfragan, mejl: JinjaMejl
) -> None:
    saknas = Referens("DP-AAAAAA")
    annan = Bokningsforfragan(**{**forfragan.__dict__, "referens": saknas})

    with pytest.raises(LookupError):
        skicka_bekraftelser(_handelse(annan), _beroenden(arkiv, mejl))


# --- Förfrågningsarkivet: villkorade statusändringar ---------------------------------------


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_statusen_andras_bara_fran_vantar(
    arkiv: ForfraganRepository, forfragan: Bokningsforfragan
) -> None:
    del forfragan

    forsta = arkiv.satt_mejlstatus(REFERENS, "dj", "skickat")
    andra = arkiv.satt_mejlstatus(REFERENS, "dj", "misslyckat")

    status = arkiv.utskicksstatus(REFERENS)
    assert status is not None
    assert (forsta, andra, status.mejl_dj, status.mejl_besokare) == (
        True,
        False,
        "skickat",
        "vantar",
    )


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_forsoken_raknas_upp_en_i_taget(
    arkiv: ForfraganRepository, forfragan: Bokningsforfragan
) -> None:
    del forfragan

    assert [arkiv.oka_forsok(REFERENS), arkiv.oka_forsok(REFERENS)] == [1, 2]


def test_utan_forfragan_finns_ingen_utskicksstatus(arkiv: ForfraganRepository) -> None:
    assert arkiv.utskicksstatus(Referens("DP-AAAAAA")) is None


def test_utan_forfragan_ger_hamta_ingenting(arkiv: ForfraganRepository) -> None:
    assert arkiv.hamta(Referens("DP-AAAAAA")) is None


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_hamta_ger_den_sparade_forfragan_oforandrad(
    arkiv: ForfraganRepository, forfragan: Bokningsforfragan
) -> None:
    assert arkiv.hamta(REFERENS) == forfragan


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_hamta_ger_ocksa_en_forfragan_fran_ett_foretag(
    arkiv: ForfraganRepository,
) -> None:
    ny = _ny_forfragan()
    foretag = replace(
        ny,
        kontakt=replace(ny.kontakt, kundtyp="foretag"),
        fakturering=Faktureringsuppgifter(
            foretagsnamn="Testbolaget AB",
            organisationsnummer=Organisationsnummer("556016-0680"),
            fakturaadress="Box 1, 582 22 Linköping",
            fakturareferens=None,
            faktura_epost="faktura@exempel.se",
        ),
    )
    arkiv.spara(foretag, NYCKEL, None)

    assert arkiv.hamta(REFERENS) == foretag


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_status_och_forsok_for_en_forfragan_som_saknas_ger_samma_svar_i_bada_arkiven(
    arkiv: ForfraganRepository,
) -> None:
    saknas = Referens("DP-AAAAAA")

    assert arkiv.satt_mejlstatus(saknas, "dj", "skickat") is False
    with pytest.raises(LookupError):
        arkiv.oka_forsok(saknas)
    assert arkiv.hamta(saknas) is None


# --- Resultatet: det som Lambda-hanteraren loggar --------------------------------------------


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_resultatet_nar_de_skickade_mejlen_och_felen(
    arkiv: ForfraganRepository, forfragan: Bokningsforfragan, mejl: JinjaMejl
) -> None:
    resultat = skicka_bekraftelser(_handelse(forfragan), _beroenden(arkiv, mejl, nekade={DJ_EPOST}))

    assert [(s.mottagare, bool(s.ses_id)) for s in resultat.skickade] == [("besokare", True)]
    assert [(f.mottagare, f.orsak) for f in resultat.sandningsfel] == [("dj", "SES nekade mejlet")]
    assert resultat.dubbelutskick == ()


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_ett_dubbelutskick_nar_statusen_redan_var_andrad_syns_i_resultatet(
    arkiv: ForfraganRepository, forfragan: Bokningsforfragan, mejl: JinjaMejl
) -> None:
    beroenden = replace(
        _beroenden(arkiv, mejl),
        arkiv=ArkivDarSatningenAlltidSlarFel(arkiv),  # type: ignore[arg-type]
    )

    resultat = skicka_bekraftelser(_handelse(forfragan), beroenden)

    assert resultat.dubbelutskick == ("dj", "besokare")
