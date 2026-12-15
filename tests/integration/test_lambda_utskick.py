"""Mejl-Lambdan: strömmen i, mejlen ut och larmet vid ett mejl som inte går att skicka.

T063 och T076, `contracts/mejl.md` (Leverans) och data-model §5b och §6. SES, DynamoDB och SQS
är moto. En ström-händelse byggs för hand ur den sparade posten. Så gör också DynamoDB
Streams: `NEW_IMAGE` med typade värden.
"""

import email
import email.message
import json
import logging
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

PROJEKTROT = Path(__file__).resolve().parents[2]
REGION = "eu-north-1"
TABELL = "djpiggvar"
DJ_EPOST = "djpiggvar@exempel.se"  # företagets adress i tests/data/foretag.toml
BESOKARE_EPOST = "testa@exempel.se"
REFERENS = Referens("DP-7K3M9Q")
NYCKEL = "DUBBLETT#" + "a" * 64
VILLKOR_FRAN = date(2026, 11, 2)  # en måndag
SKAPAD = datetime(2027, 3, 1, 12, 30, tzinfo=UTC)


@pytest.fixture
def aws(monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, Any]]:
    """Tabellen, kön för misslyckade utskick och SES, med miljön som Lambdan läser."""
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
        sqs = boto3.client("sqs")
        ko = sqs.create_queue(QueueName="misslyckade-utskick")["QueueUrl"]
        monkeypatch.setenv(lambda_utskick.TABELL, TABELL)
        monkeypatch.setenv(lambda_utskick.MISSLYCKADE_KO, ko)
        monkeypatch.setenv(lambda_utskick.VILLKOR_FRAN, VILLKOR_FRAN.isoformat())
        monkeypatch.setenv("DJPIGGVAR_FORETAG", str(PROJEKTROT / "tests" / "data" / "foretag.toml"))
        yield {"dynamodb": dynamodb, "sqs": sqs, "ko": ko}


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


def _kon(aws: dict[str, Any]) -> list[dict[str, Any]]:
    svar = aws["sqs"].receive_message(QueueUrl=aws["ko"], MaxNumberOfMessages=10)
    return [json.loads(m["Body"]) for m in svar.get("Messages", [])]


def _gor_nasta_forsok_till_det_sista(arkiv: DynamoDbForfragningar) -> None:
    """Gör nästa försök till det sista."""
    for _ in range(MAX_FORSOK - 1):
        arkiv.oka_forsok(REFERENS)


def _utan_verifierad_avsandare() -> None:
    """SES i moto nekar mejl från en adress som inte är verifierad."""
    boto3.client("ses").delete_identity(Identity=DJ_EPOST)


def test_us2_s6_stromposten_skickar_bada_mejlen(
    aws: dict[str, Any], arkiv: DynamoDbForfragningar
) -> None:
    _sparad_forfragan(arkiv)

    lambda_utskick.hantera(_strom(aws), None)

    adresser = {str(m["To"]) for m in _skickade()}
    assert adresser == {DJ_EPOST, BESOKARE_EPOST}
    assert _kon(aws) == []


def test_us2_s6_en_strompost_som_inte_ar_en_insert_skickar_inget(
    aws: dict[str, Any], arkiv: DynamoDbForfragningar
) -> None:
    _sparad_forfragan(arkiv)
    handelse = _strom(aws)
    handelse["Records"][0]["eventName"] = "MODIFY"

    lambda_utskick.hantera(handelse, None)

    assert _skickade() == []


def test_us2_s6_bekraftelsen_visar_datumet_bokningsvillkoren_galler_fran(
    aws: dict[str, Any], arkiv: DynamoDbForfragningar
) -> None:
    _sparad_forfragan(arkiv)

    lambda_utskick.hantera(_strom(aws), None)

    till_besokare = next(m for m in _skickade() if BESOKARE_EPOST in str(m["To"]))
    assert "mån 2 nov 2026" in _text(till_besokare)


def test_us2_s6_utan_datum_for_villkoren_stoppar_hanteraren_innan_nagot_skickas(
    aws: dict[str, Any], arkiv: DynamoDbForfragningar, monkeypatch: pytest.MonkeyPatch
) -> None:
    _sparad_forfragan(arkiv)
    monkeypatch.delenv(lambda_utskick.VILLKOR_FRAN)

    with pytest.raises(KeyError):
        lambda_utskick.hantera(_strom(aws), None)

    assert _skickade() == []


def test_us2_s6_ett_mejlfel_som_far_ett_nytt_forsok_gor_att_hanteraren_misslyckas(
    aws: dict[str, Any], arkiv: DynamoDbForfragningar
) -> None:
    """Lambda säger ifrån, så att strömmen gör om anropet (research R6). Inget larm än."""
    _sparad_forfragan(arkiv)
    _utan_verifierad_avsandare()

    with pytest.raises(lambda_utskick.UtskickKvarstar):
        lambda_utskick.hantera(_strom(aws), None)

    assert _kon(aws) == []


def test_us2_s6_mejlfel_larmar(aws: dict[str, Any], arkiv: DynamoDbForfragningar) -> None:
    """Vid sista försöket hamnar referensen i kön för misslyckade, och larmet på kön (T077)."""
    _sparad_forfragan(arkiv)
    _gor_nasta_forsok_till_det_sista(arkiv)
    _utan_verifierad_avsandare()

    lambda_utskick.hantera(_strom(aws), None)

    meddelanden = _kon(aws)
    assert sorted(m["mottagare"] for m in meddelanden) == ["besokare", "dj"]
    assert {m["referens"] for m in meddelanden} == {REFERENS.varde}
    for meddelande in meddelanden:
        assert BESOKARE_EPOST not in json.dumps(meddelande)


def test_us2_s6_loggen_har_referens_och_ses_id_men_inga_personuppgifter(
    aws: dict[str, Any], arkiv: DynamoDbForfragningar, caplog: pytest.LogCaptureFixture
) -> None:
    _sparad_forfragan(arkiv)

    with caplog.at_level(logging.INFO, logger="djpiggvar"):
        lambda_utskick.hantera(_strom(aws), None)

    loggat = " ".join(f"{rad.getMessage()} {getattr(rad, 'falt', {})}" for rad in caplog.records)
    assert REFERENS.varde in loggat
    assert "ses_id" in loggat
    for personuppgift in (BESOKARE_EPOST, "Testa", "070-123", "Storgatan"):
        assert personuppgift not in loggat


def test_us2_s6_ett_omforsok_skickar_inte_om_det_som_redan_gick(
    aws: dict[str, Any], arkiv: DynamoDbForfragningar
) -> None:
    _sparad_forfragan(arkiv)
    lambda_utskick.hantera(_strom(aws), None)

    lambda_utskick.hantera(_strom(aws), None)

    assert len(_skickade()) == 2
