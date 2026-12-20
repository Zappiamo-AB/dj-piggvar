"""Mejl-Lambdan: strömmen i, mejlen ut och felet som får strömmen att göra om anropet.

T063, T076 och T244, `contracts/mejl.md` (Leverans) och data-model §5b och §6. SES och DynamoDB
är moto. Kön för misslyckade utskick fylls av strömmens on-failure-mål (research R6 punkt 4),
inte av hanteraren, så testerna prövar att hanteraren kastar ett fel. Datumet för villkoren
läses genom en port som testerna ersätter, så att ingen test behöver nätverk.
En ström-händelse byggs för hand ur den sparade posten. Så gör också DynamoDB
Streams: `NEW_IMAGE` med typade värden.
"""

import email
import email.message
import email.utils
from collections.abc import Iterator
from datetime import UTC, date, datetime, time
from pathlib import Path
from typing import Any

import boto3
import pytest
from moto import mock_aws
from moto.core import DEFAULT_ACCOUNT_ID
from moto.ses import ses_backends

from djpiggvar.forfragningar import (
    Bokningsforfragan,
    DynamoDbForfragningar,
    Eventuppgifter,
    Forfragningsuppgifter,
    Kontaktuppgifter,
    OmraknatPris,
    Referens,
)
from djpiggvar.ingangar import lambda_utskick
from djpiggvar.prissattning import (
    Prisforfragan,
    berakna_prisforslag,
    las_kommunkoppling,
    las_prisregler,
)
from djpiggvar.utskick.doman.mejlutskick import MAX_FORSOK
from djpiggvar.utskick.tillampning.portar import VillkorEjLasbart

PROJEKTROT = Path(__file__).resolve().parents[2]
REGION = "eu-north-1"
TABELL = "djpiggvar"
DJ_EPOST = "djpiggvar@exempel.se"  # företagets adress i tests/data/foretag.toml
BESOKARE_EPOST = "testa@exempel.se"
REFERENS = Referens("DP-7K3M9Q")
NYCKEL = "DUBBLETT#" + "a" * 64
VILLKOR_FRAN = date(2026, 11, 2)  # en måndag
SKAPAD = datetime(2027, 3, 1, 12, 30, tzinfo=UTC)
DJ_MOTTAGARE = "DJPIGGVAR_DJ_MOTTAGARE"
SES_SIMULATORN = "success@simulator.amazonses.com"  # teststegets värde (T268, research R29)


class VillkorKalla:
    """Bokningsvillkorens datum utan nätverk. `fel` gör att läsningen misslyckas."""

    def __init__(self, galler_fran: date, fel: bool = False) -> None:
        self.galler_fran_datum = galler_fran
        self.fel = fel

    def galler_fran(self) -> date:
        if self.fel:
            raise VillkorEjLasbart("Webbplatsen svarade inte.")
        return self.galler_fran_datum


@pytest.fixture
def villkor(monkeypatch: pytest.MonkeyPatch) -> VillkorKalla:
    kalla = VillkorKalla(VILLKOR_FRAN)
    monkeypatch.setattr(lambda_utskick, "_villkorskalla", lambda: kalla)
    return kalla


@pytest.fixture
def aws(monkeypatch: pytest.MonkeyPatch, villkor: VillkorKalla) -> Iterator[dict[str, Any]]:
    """Tabellen och SES, med miljön som Lambdan läser. Lambdan läser konfigurationen en gång."""
    del villkor
    with mock_aws():
        monkeypatch.setenv("AWS_DEFAULT_REGION", REGION)
        boto3.client("ses").verify_email_identity(EmailAddress=DJ_EPOST)
        dynamodb = boto3.client("dynamodb")
        dynamodb.create_table(
            TableName=TABELL,
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        monkeypatch.setenv(lambda_utskick.TABELL, TABELL)
        monkeypatch.setenv("DJPIGGVAR_FORETAG", str(PROJEKTROT / "tests" / "data" / "foretag.toml"))
        lambda_utskick.starta.cache_clear()
        yield {"dynamodb": dynamodb}
        lambda_utskick.starta.cache_clear()


@pytest.fixture
def arkiv(aws: dict[str, Any]) -> DynamoDbForfragningar:
    return DynamoDbForfragningar(TABELL, aws["dynamodb"])


def _sparad_forfragan(arkiv: DynamoDbForfragningar) -> Bokningsforfragan:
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
    kommuner = las_kommunkoppling(PROJEKTROT / "data" / "postnummer.json")
    forslag = berakna_prisforslag(regler, kommuner, prisforfragan)
    pris = OmraknatPris(
        prisforfragan=prisforfragan, prisforslag=forslag, gallande_prisversion=forslag.prisversion
    )
    forfragan, _ = Bokningsforfragan.ta_emot(
        referens=REFERENS, skapad=SKAPAD, uppgifter=uppgifter, pris=pris
    )
    arkiv.spara(forfragan, NYCKEL, None)
    return forfragan


def _strom(aws: dict[str, Any]) -> dict[str, Any]:
    """Händelsen som DynamoDB Streams ger för den sparade förfrågan."""
    post = aws["dynamodb"].get_item(TableName=TABELL, Key={"pk": {"S": f"FORFRAGAN#{REFERENS}"}})
    return {
        "Records": [
            {
                "eventName": "INSERT",
                "dynamodb": {
                    "Keys": {"pk": post["Item"]["pk"]},
                    "NewImage": post["Item"],
                },
            }
        ]
    }


def _skickade() -> list[email.message.Message]:
    """Mejlen som SES i moto har tagit emot, med huvudena som SES fick dem."""
    backend = ses_backends[DEFAULT_ACCOUNT_ID][REGION]
    return [email.message_from_string(m.raw_data) for m in backend.sent_messages]


def _text(meddelande: email.message.Message) -> str:
    del_ = meddelande.get_payload(0)
    return del_.get_payload(decode=True).decode("utf-8")  # type: ignore[union-attr]


def _gor_nasta_forsok_till_det_sista(arkiv: DynamoDbForfragningar) -> None:
    """Gör nästa försök till det sista."""
    for _ in range(MAX_FORSOK - 1):
        arkiv.oka_forsok(REFERENS)


def _utan_verifierad_avsandare() -> None:
    """SES i moto nekar mejl från en adress som inte är verifierad."""
    boto3.client("ses").delete_identity(Identity=DJ_EPOST)


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_stromposten_skickar_bada_mejlen(
    aws: dict[str, Any], arkiv: DynamoDbForfragningar
) -> None:
    _sparad_forfragan(arkiv)

    lambda_utskick.hantera(_strom(aws), None)

    adresser = {str(m["To"]) for m in _skickade()}
    assert adresser == {DJ_EPOST, BESOKARE_EPOST}


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_en_strompost_som_inte_ar_en_insert_skickar_inget(
    aws: dict[str, Any], arkiv: DynamoDbForfragningar
) -> None:
    _sparad_forfragan(arkiv)
    handelse = _strom(aws)
    handelse["Records"][0]["eventName"] = "MODIFY"

    lambda_utskick.hantera(handelse, None)

    assert _skickade() == []


def test_fr_048_bekraftelsen_visar_datumet_bokningsvillkoren_galler_fran(
    aws: dict[str, Any], arkiv: DynamoDbForfragningar
) -> None:
    _sparad_forfragan(arkiv)

    lambda_utskick.hantera(_strom(aws), None)

    till_besokare = next(m for m in _skickade() if BESOKARE_EPOST in str(m["To"]))
    assert "mån 2 nov 2026" in _text(till_besokare)


def test_fr_048_ett_villkorsdatum_som_inte_gar_att_lasa_ger_ett_nytt_forsok(
    aws: dict[str, Any], arkiv: DynamoDbForfragningar, villkor: VillkorKalla
) -> None:
    """Felet når strömmen, som gör om anropet (R6 punkt 5). Utan datum skickas inget mejl."""
    _sparad_forfragan(arkiv)
    villkor.fel = True

    with pytest.raises(VillkorEjLasbart):
        lambda_utskick.hantera(_strom(aws), None)
    assert BESOKARE_EPOST not in {str(m["To"]) for m in _skickade()}

    villkor.fel = False
    lambda_utskick.hantera(_strom(aws), None)
    assert sorted(str(m["To"]) for m in _skickade()) == sorted([DJ_EPOST, BESOKARE_EPOST])


def test_konfigurationen_lases_en_gang_nar_lambdan_startar(
    aws: dict[str, Any], arkiv: DynamoDbForfragningar, monkeypatch: pytest.MonkeyPatch
) -> None:
    _sparad_forfragan(arkiv)
    lambda_utskick.hantera(_strom(aws), None)

    def _inte_igen(*_: object) -> None:
        raise AssertionError("Prisreglerna lästes igen vid nästa anrop.")

    monkeypatch.setattr(lambda_utskick, "las_prisregler", _inte_igen)

    lambda_utskick.hantera(_strom(aws), None)


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_ett_mejlfel_som_far_ett_nytt_forsok_gor_att_hanteraren_misslyckas(
    aws: dict[str, Any], arkiv: DynamoDbForfragningar
) -> None:
    """Lambda säger ifrån, så att strömmen gör om anropet (research R6)."""
    _sparad_forfragan(arkiv)
    _utan_verifierad_avsandare()

    with pytest.raises(lambda_utskick.UtskickKvarstar):
        lambda_utskick.hantera(_strom(aws), None)


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_mejlfel_larmar(aws: dict[str, Any], arkiv: DynamoDbForfragningar) -> None:
    """Också när det sista försöket gav `misslyckat` kastas felet, så att strömmens on-failure-mål
    lägger posten i kön och larmet på kön (T077) mejlar ägaren (research R6 punkt 4)."""
    _sparad_forfragan(arkiv)
    _gor_nasta_forsok_till_det_sista(arkiv)
    _utan_verifierad_avsandare()

    with pytest.raises(lambda_utskick.UtskickKvarstar):
        lambda_utskick.hantera(_strom(aws), None)

    assert arkiv.utskicksstatus(REFERENS).mejl_dj == "misslyckat"  # type: ignore[union-attr]


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_ett_senare_anrop_kastar_fel_for_ett_mejl_som_redan_ar_misslyckat(
    aws: dict[str, Any], arkiv: DynamoDbForfragningar
) -> None:
    """Annars slutar strömmen göra om anropet och posten hamnar aldrig i kön."""
    _sparad_forfragan(arkiv)
    _gor_nasta_forsok_till_det_sista(arkiv)
    _utan_verifierad_avsandare()
    with pytest.raises(lambda_utskick.UtskickKvarstar):
        lambda_utskick.hantera(_strom(aws), None)

    with pytest.raises(lambda_utskick.UtskickKvarstar):
        lambda_utskick.hantera(_strom(aws), None)


def test_leverans_loggen_har_referens_och_ses_id_men_inga_personuppgifter(
    aws: dict[str, Any],
    arkiv: DynamoDbForfragningar,
    djpiggvar_loggposter: pytest.LogCaptureFixture,
) -> None:
    _sparad_forfragan(arkiv)

    lambda_utskick.hantera(_strom(aws), None)

    poster = djpiggvar_loggposter.records
    loggat = " ".join(f"{rad.getMessage()} {getattr(rad, 'falt', {})}" for rad in poster)
    assert REFERENS.varde in loggat
    assert "ses_id" in loggat
    for personuppgift in (BESOKARE_EPOST, "Testa", "070-123", "Storgatan"):
        assert personuppgift not in loggat


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_ett_omforsok_skickar_inte_om_det_som_redan_gick(
    aws: dict[str, Any], arkiv: DynamoDbForfragningar
) -> None:
    _sparad_forfragan(arkiv)
    lambda_utskick.hantera(_strom(aws), None)

    lambda_utskick.hantera(_strom(aws), None)

    assert len(_skickade()) == 2


# T268: testmiljöns DJ-mejl går till SES-simulatorn (research R29, ändrat 2026-12-18).


def _adress(meddelande: email.message.Message, huvud: str) -> str:
    """Bara adressen i ett huvud, utan namnet framför."""
    return email.utils.parseaddr(str(meddelande[huvud]))[1]


def _mejlet_till_dj() -> email.message.Message:
    """Mejlet till DJ Piggvar är det som inte går till besökaren."""
    (mejl,) = [m for m in _skickade() if _adress(m, "To") != BESOKARE_EPOST]
    return mejl


def _bekraftelsen() -> email.message.Message:
    (mejl,) = [m for m in _skickade() if _adress(m, "To") == BESOKARE_EPOST]
    return mejl


@pytest.fixture
def skickat_med_dj_mottagare(
    aws: dict[str, Any], arkiv: DynamoDbForfragningar, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Mejlen för en förfrågan, skickade av en Lambda med teststegets DJ-mottagare."""
    monkeypatch.setenv(DJ_MOTTAGARE, SES_SIMULATORN)
    _sparad_forfragan(arkiv)
    lambda_utskick.hantera(_strom(aws), None)


@pytest.mark.usefixtures("skickat_med_dj_mottagare")
def test_t268_dj_mejlet_gar_till_mottagaren_i_miljovariabeln() -> None:
    assert _adress(_mejlet_till_dj(), "To") == SES_SIMULATORN


@pytest.mark.usefixtures("skickat_med_dj_mottagare")
def test_t268_dj_mejlet_har_foretagets_adress_som_avsandare_med_miljovariabeln() -> None:
    assert _adress(_mejlet_till_dj(), "From") == DJ_EPOST


@pytest.mark.usefixtures("skickat_med_dj_mottagare")
@pytest.mark.parametrize("huvud", ["From", "Reply-To"])
def test_t268_bekraftelsen_har_kvar_foretagets_adress_med_miljovariabeln(huvud: str) -> None:
    assert _adress(_bekraftelsen(), huvud) == DJ_EPOST


def test_t268_utan_miljovariabeln_gar_dj_mejlet_till_foretagets_adress(
    aws: dict[str, Any], arkiv: DynamoDbForfragningar, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(DJ_MOTTAGARE, raising=False)
    _sparad_forfragan(arkiv)

    lambda_utskick.hantera(_strom(aws), None)

    assert _adress(_mejlet_till_dj(), "To") == DJ_EPOST
