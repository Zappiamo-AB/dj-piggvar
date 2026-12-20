"""Förfrågningsarkivet, porten ForfraganRepository (T068, research R5, data-model §5 och §6).

Samma tester körs mot DynamoDB-adaptern, med moto, och mot minnesvarianten, så att båda
följer villkoren i research R5. Förfrågan och dubblettnyckeln sparas i samma transaktion.
Nyckeln gäller bara om `skapad` är högst 10 minuter gammal, även om den inte är raderad.
"""

from collections.abc import Iterator
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any

import boto3
import pytest
from boto3.dynamodb.types import TypeDeserializer
from botocore.exceptions import ClientError
from moto import mock_aws

from djpiggvar.forfragningar import (
    Bokningsforfragan,
    Eventuppgifter,
    Faktureringsuppgifter,
    Forfragningsuppgifter,
    Kontaktuppgifter,
    OmraknatPris,
    Referens,
)
from djpiggvar.forfragningar.adaptrar.dynamodb_forfragningar import DynamoDbForfragningar
from djpiggvar.forfragningar.adaptrar.minne_forfragningar import MinnesForfragningar
from djpiggvar.forfragningar.tillampning.portar import (
    ForfraganRepository,
    MojligDubblett,
    ReferensenFinns,
    Sparad,
)
from djpiggvar.gemensamt.doman.organisationsnummer import Organisationsnummer
from djpiggvar.prissattning import (
    Kommunkoppling,
    Prisforfragan,
    berakna_prisforslag,
    las_prisregler,
)

PROJEKTROT = Path(__file__).resolve().parents[2]
TABELL = "djpiggvar"
NU = datetime(2027, 3, 1, 12, 0, tzinfo=UTC)
TIO_MINUTER = timedelta(minutes=10)
NYCKEL = "DUBBLETT#" + "a" * 64
ANNAN_NYCKEL = "DUBBLETT#" + "b" * 64
A = Referens("DP-AAAAAA")
B = Referens("DP-BBBBBB")
C = Referens("DP-CCCCCC")

PRISFORFRAGAN = Prisforfragan(
    eventtyp="foretagsfest",
    datum=date(2027, 6, 12),
    starttid=time(20, 0),
    timmar=3,
    postnummer="582 22",
    tillval=frozenset(),
)
PRIVAT = Kontaktuppgifter(
    namn="Testa Testsson", epost="testa@exempel.se", telefon="070-123 45 67", kundtyp="privat"
)
FORETAG = Kontaktuppgifter(
    namn="Testa Testsson", epost="testa@exempel.se", telefon="070-123 45 67", kundtyp="foretag"
)
FAKTURERING = Faktureringsuppgifter(
    foretagsnamn="Testbolaget AB",
    organisationsnummer=Organisationsnummer("556677-8899"),
    fakturaadress="Box 1, 581 01 Linköping",
    fakturareferens="Projekt 42",
    faktura_epost="faktura@exempel.se",
)


def _forfragan(
    referens: Referens, skapad: datetime = NU, foretag: bool = False
) -> Bokningsforfragan:
    """En giltig förfrågan med ett omräknat prisförslag, skapad via aggregatets fabrik."""
    regler = las_prisregler(PROJEKTROT / "config" / "prisregler.toml")
    forslag = berakna_prisforslag(regler, Kommunkoppling({"58222": "0580"}), PRISFORFRAGAN)
    uppgifter = Forfragningsuppgifter(
        kontakt=FORETAG if foretag else PRIVAT,
        fakturering=FAKTURERING if foretag else None,
        event=Eventuppgifter.fran_prisforfragan(
            PRISFORFRAGAN, adress="Storgatan 1, Linköping", antal_gaster=80, fritext="Mycket disco"
        ),
        samtycke=True,
    )
    pris = OmraknatPris(
        prisforfragan=PRISFORFRAGAN, prisforslag=forslag, gallande_prisversion=forslag.prisversion
    )
    forfragan, _ = Bokningsforfragan.ta_emot(
        referens=referens, skapad=skapad, uppgifter=uppgifter, pris=pris
    )
    return forfragan


@pytest.fixture
def dynamodb(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """Tabellen `djpiggvar` som i drift (data-model §6), i moto."""
    with mock_aws():
        monkeypatch.setenv("AWS_DEFAULT_REGION", "eu-north-1")
        klient = boto3.client("dynamodb")
        klient.create_table(
            TableName=TABELL,
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        yield klient


@pytest.fixture(params=["dynamodb", "minne"])
def arkiv(request: pytest.FixtureRequest) -> ForfraganRepository:
    """Förfrågningsarkivet: DynamoDB-adaptern i moto eller minnesvarianten."""
    if request.param == "minne":
        return MinnesForfragningar()
    klient = request.getfixturevalue("dynamodb")
    return DynamoDbForfragningar(TABELL, klient)


def _post(klient: Any, pk: str) -> dict[str, Any] | None:
    """Posten som den ligger i tabellen, med vanliga Python-värden."""
    svar = klient.get_item(TableName=TABELL, Key={"pk": {"S": pk}}, ConsistentRead=True)
    if "Item" not in svar:
        return None
    avkodare = TypeDeserializer()
    return {falt: avkodare.deserialize(varde) for falt, varde in svar["Item"].items()}


# --- Läsa en gällande dubblettnyckel ---


def test_utan_nyckel_finns_ingen_mojlig_dubblett(arkiv: ForfraganRepository) -> None:
    assert arkiv.gallande_dubblett(NYCKEL, NU) is None


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_nyckeln_pekar_pa_den_sparade_forfragan(arkiv: ForfraganRepository) -> None:
    assert arkiv.spara(_forfragan(A), dubblettnyckel=NYCKEL, skicka_igen=None) == Sparad()

    assert arkiv.gallande_dubblett(NYCKEL, NU + timedelta(minutes=3)) == MojligDubblett(
        referens=A, skapad=NU
    )


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_nyckel_som_ar_exakt_10_minuter_gammal_galler(
    arkiv: ForfraganRepository,
) -> None:
    arkiv.spara(_forfragan(A), dubblettnyckel=NYCKEL, skicka_igen=None)

    assert arkiv.gallande_dubblett(NYCKEL, NU + TIO_MINUTER) == MojligDubblett(A, NU)


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_nyckel_aldre_an_10_minuter_som_inte_ar_raderad_galler_inte(
    arkiv: ForfraganRepository,
) -> None:
    arkiv.spara(_forfragan(A), dubblettnyckel=NYCKEL, skicka_igen=None)

    assert arkiv.gallande_dubblett(NYCKEL, NU + TIO_MINUTER + timedelta(seconds=1)) is None


# --- Spara utan skicka_igen ---


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_tva_samtidiga_inskick_ger_bara_en_forfragan(arkiv: ForfraganRepository) -> None:
    forsta = arkiv.spara(_forfragan(A), dubblettnyckel=NYCKEL, skicka_igen=None)
    andra = arkiv.spara(_forfragan(B), dubblettnyckel=NYCKEL, skicka_igen=None)

    assert forsta == Sparad()
    assert andra == MojligDubblett(referens=A, skapad=NU)


def test_dubblettvillkoret_som_slar_fel_sparar_inte_forfragan(
    arkiv: ForfraganRepository,
) -> None:
    arkiv.spara(_forfragan(A), dubblettnyckel=NYCKEL, skicka_igen=None)
    arkiv.spara(_forfragan(B), dubblettnyckel=NYCKEL, skicka_igen=None)

    # Fanns B redan hade det här gett ReferensenFinns.
    assert arkiv.spara(_forfragan(B), dubblettnyckel=ANNAN_NYCKEL, skicka_igen=None) == Sparad()


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_nyckel_aldre_an_10_minuter_som_inte_ar_raderad_skrivs_over(
    arkiv: ForfraganRepository,
) -> None:
    arkiv.spara(_forfragan(A), dubblettnyckel=NYCKEL, skicka_igen=None)
    senare = NU + TIO_MINUTER + timedelta(seconds=1)

    resultat = arkiv.spara(_forfragan(B, skapad=senare), dubblettnyckel=NYCKEL, skicka_igen=None)

    assert resultat == Sparad()
    assert arkiv.gallande_dubblett(NYCKEL, senare) == MojligDubblett(B, senare)


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_nyckel_inom_10_minuter_skrivs_inte_over(arkiv: ForfraganRepository) -> None:
    arkiv.spara(_forfragan(A), dubblettnyckel=NYCKEL, skicka_igen=None)
    senare = NU + TIO_MINUTER

    resultat = arkiv.spara(_forfragan(B, skapad=senare), dubblettnyckel=NYCKEL, skicka_igen=None)

    assert resultat == MojligDubblett(A, NU)
    assert arkiv.gallande_dubblett(NYCKEL, senare) == MojligDubblett(A, NU)


# --- Spara med skicka_igen ---


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_skicka_igen_med_ratt_referens_sparar_och_flyttar_nyckeln(
    arkiv: ForfraganRepository,
) -> None:
    arkiv.spara(_forfragan(A), dubblettnyckel=NYCKEL, skicka_igen=None)
    senare = NU + timedelta(minutes=2)

    resultat = arkiv.spara(_forfragan(B, skapad=senare), dubblettnyckel=NYCKEL, skicka_igen=A)

    assert resultat == Sparad()
    assert arkiv.gallande_dubblett(NYCKEL, senare) == MojligDubblett(B, senare)


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_skicka_igen_med_fel_referens_ger_den_som_nyckeln_pekar_pa(
    arkiv: ForfraganRepository,
) -> None:
    arkiv.spara(_forfragan(A), dubblettnyckel=NYCKEL, skicka_igen=None)
    senare = NU + timedelta(minutes=2)

    resultat = arkiv.spara(_forfragan(B, skapad=senare), dubblettnyckel=NYCKEL, skicka_igen=C)

    assert resultat == MojligDubblett(A, NU)
    assert arkiv.gallande_dubblett(NYCKEL, senare) == MojligDubblett(A, NU)


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_ett_andra_ja_med_samma_referens_ger_den_nya_forfragan(
    arkiv: ForfraganRepository,
) -> None:
    arkiv.spara(_forfragan(A), dubblettnyckel=NYCKEL, skicka_igen=None)
    senare = NU + timedelta(minutes=1)
    arkiv.spara(_forfragan(B, skapad=senare), dubblettnyckel=NYCKEL, skicka_igen=A)

    resultat = arkiv.spara(_forfragan(C, skapad=senare), dubblettnyckel=NYCKEL, skicka_igen=A)

    assert resultat == MojligDubblett(B, senare)


def test_skicka_igen_utan_gallande_nyckel_sparar(arkiv: ForfraganRepository) -> None:
    resultat = arkiv.spara(_forfragan(B), dubblettnyckel=NYCKEL, skicka_igen=A)

    assert resultat == Sparad()
    assert arkiv.gallande_dubblett(NYCKEL, NU) == MojligDubblett(B, NU)


# --- Referenskrock ---


def test_referens_som_redan_finns_ger_referenskrock(arkiv: ForfraganRepository) -> None:
    arkiv.spara(_forfragan(A), dubblettnyckel=NYCKEL, skicka_igen=None)

    resultat = arkiv.spara(_forfragan(A), dubblettnyckel=ANNAN_NYCKEL, skicka_igen=None)

    assert resultat == ReferensenFinns()


def test_referenskrock_sparar_inte_dubblettnyckeln(arkiv: ForfraganRepository) -> None:
    arkiv.spara(_forfragan(A), dubblettnyckel=NYCKEL, skicka_igen=None)

    arkiv.spara(_forfragan(A), dubblettnyckel=ANNAN_NYCKEL, skicka_igen=None)

    assert arkiv.gallande_dubblett(ANNAN_NYCKEL, NU) is None


# --- Posterna i DynamoDB (data-model §5 och §6) ---


def test_forfragan_sparas_med_alla_falt_och_pk(dynamodb: Any) -> None:
    forfragan = _forfragan(A, foretag=True)
    DynamoDbForfragningar(TABELL, dynamodb).spara(
        forfragan, dubblettnyckel=NYCKEL, skicka_igen=None
    )

    post = _post(dynamodb, "FORFRAGAN#DP-AAAAAA")

    assert post is not None
    assert set(post) == {
        "pk",
        "referens",
        "skapad",
        "kontakt",
        "fakturering",
        "event",
        "prisforslag",
        "mejl_dj",
        "mejl_besokare",
        "forsok",
        "radera_efter",
    }
    assert post["referens"] == "DP-AAAAAA"
    assert datetime.fromisoformat(post["skapad"]) == NU
    assert post["kontakt"] == {
        "namn": "Testa Testsson",
        "epost": "testa@exempel.se",
        "telefon": "070-123 45 67",
        "kundtyp": "foretag",
    }
    assert post["fakturering"] == {
        "foretagsnamn": "Testbolaget AB",
        "organisationsnummer": "556677-8899",
        "fakturaadress": "Box 1, 581 01 Linköping",
        "fakturareferens": "Projekt 42",
        "faktura_epost": "faktura@exempel.se",
    }
    assert post["mejl_dj"] == "vantar"
    assert post["mejl_besokare"] == "vantar"
    assert post["forsok"] == 0
    assert post["radera_efter"] == forfragan.radera_efter


def test_eventet_sparas_med_alla_falt(dynamodb: Any) -> None:
    DynamoDbForfragningar(TABELL, dynamodb).spara(
        _forfragan(A), dubblettnyckel=NYCKEL, skicka_igen=None
    )

    post = _post(dynamodb, "FORFRAGAN#DP-AAAAAA")

    assert post is not None
    event = post["event"]
    assert set(event) == {
        "eventtyp",
        "datum",
        "starttid",
        "timmar",
        "postnummer",
        "tillval",
        "adress",
        "antal_gaster",
        "fritext",
    }
    assert event["eventtyp"] == "foretagsfest"
    assert event["datum"] == "2027-06-12"
    assert event["starttid"] == "20:00"
    assert event["timmar"] == 3
    assert event["postnummer"] == "582 22"
    assert list(event["tillval"]) == []
    assert event["adress"] == "Storgatan 1, Linköping"
    assert event["antal_gaster"] == 80
    assert event["fritext"] == "Mycket disco"


@pytest.mark.scenario("001", "us2_s2")
def test_us2_s2_hela_det_omraknade_prisforslaget_sparas(dynamodb: Any) -> None:
    forfragan = _forfragan(A)
    DynamoDbForfragningar(TABELL, dynamodb).spara(
        forfragan, dubblettnyckel=NYCKEL, skicka_igen=None
    )

    post = _post(dynamodb, "FORFRAGAN#DP-AAAAAA")

    assert post is not None
    sparat = post["prisforslag"]
    forslag = forfragan.prisforslag
    assert sparat["summa_exkl_moms"] == forslag.summa_exkl_moms
    assert sparat["moms"] == forslag.moms
    assert sparat["summa_inkl_moms"] == forslag.summa_inkl_moms
    assert sparat["prisversion"] == forslag.prisversion
    assert sparat["zon"] == forslag.zon
    assert sparat["kommunkod"] == forslag.kommunkod
    assert sparat["kraver_kompletterande_offert"] == forslag.kraver_kompletterande_offert
    assert len(sparat["rader"]) == len(forslag.rader)
    assert [rad["id"] for rad in sparat["rader"]] == [rad.id for rad in forslag.rader]
    assert [rad["belopp_inkl_moms"] for rad in sparat["rader"]] == [
        rad.belopp_inkl_moms for rad in forslag.rader
    ]


def _gor_om_till_post_fran_fore_revision_8(klient: Any, pk: str, silent_disco: bool) -> None:
    """Före revision 8 sparades flaggan `exklusive_silent_disco` i stället för listan
    `exklusive_tillval` (data-model §2)."""
    klient.update_item(
        TableName=TABELL,
        Key={"pk": {"S": pk}},
        UpdateExpression=(
            "REMOVE prisforslag.exklusive_tillval SET prisforslag.exklusive_silent_disco = :flagga"
        ),
        ExpressionAttributeValues={":flagga": {"BOOL": silent_disco}},
    )


@pytest.mark.parametrize(
    ("silent_disco", "exklusive_tillval"),
    [(True, ("silent_disco",)), (False, ())],
)
def test_forfragan_sparad_fore_revision_8_gar_att_lasa(
    dynamodb: Any, silent_disco: bool, exklusive_tillval: tuple[str, ...]
) -> None:
    arkiv = DynamoDbForfragningar(TABELL, dynamodb)
    arkiv.spara(_forfragan(A), dubblettnyckel=NYCKEL, skicka_igen=None)
    _gor_om_till_post_fran_fore_revision_8(dynamodb, "FORFRAGAN#DP-AAAAAA", silent_disco)

    forfragan = arkiv.hamta(A)

    assert forfragan is not None
    assert forfragan.prisforslag.exklusive_tillval == exklusive_tillval


def test_privatperson_sparas_utan_fakturering(dynamodb: Any) -> None:
    """FR-045: faktureringsuppgifter finns bara för företag."""
    DynamoDbForfragningar(TABELL, dynamodb).spara(
        _forfragan(A), dubblettnyckel=NYCKEL, skicka_igen=None
    )

    post = _post(dynamodb, "FORFRAGAN#DP-AAAAAA")

    assert post is not None
    assert post.get("fakturering") is None


def test_dubblettnyckeln_sparas_med_referens_skapad_och_ttl(dynamodb: Any) -> None:
    DynamoDbForfragningar(TABELL, dynamodb).spara(
        _forfragan(A), dubblettnyckel=NYCKEL, skicka_igen=None
    )

    post = _post(dynamodb, NYCKEL)

    assert post is not None
    assert post["referens"] == "DP-AAAAAA"
    assert datetime.fromisoformat(post["skapad"]) == NU
    assert post["radera_efter"] == int(NU.timestamp()) + 600


def test_dubblettvillkoret_som_slar_fel_lamnar_ingen_forfragan_i_tabellen(dynamodb: Any) -> None:
    arkiv = DynamoDbForfragningar(TABELL, dynamodb)
    arkiv.spara(_forfragan(A), dubblettnyckel=NYCKEL, skicka_igen=None)

    arkiv.spara(_forfragan(B), dubblettnyckel=NYCKEL, skicka_igen=None)

    assert _post(dynamodb, "FORFRAGAN#DP-BBBBBB") is None


def test_referenskrock_skriver_inte_over_den_sparade_forfragan(dynamodb: Any) -> None:
    arkiv = DynamoDbForfragningar(TABELL, dynamodb)
    arkiv.spara(_forfragan(A, foretag=True), dubblettnyckel=NYCKEL, skicka_igen=None)

    arkiv.spara(_forfragan(A), dubblettnyckel=ANNAN_NYCKEL, skicka_igen=None)

    post = _post(dynamodb, "FORFRAGAN#DP-AAAAAA")
    assert post is not None
    assert post["kontakt"]["kundtyp"] == "foretag"
    assert _post(dynamodb, ANNAN_NYCKEL) is None


# --- Fel som inte är ett villkor kastas vidare ---


class _AvbrytUtanVillkor:
    """En klient där transaktionen avbryts av något annat än våra villkor, till exempel en
    krock med en annan transaktion. Skälen kommer ett per skrivning, som i DynamoDB."""

    def transact_write_items(self, **_: Any) -> None:
        raise ClientError(
            {
                "Error": {"Code": "TransactionCanceledException", "Message": "Avbruten"},
                "CancellationReasons": [
                    {"Code": "None"},
                    {"Code": "TransactionConflict"},
                ],
            },
            "TransactWriteItems",
        )


def test_fel_fran_dynamodb_som_inte_ar_en_avbruten_transaktion_kastas_vidare(
    dynamodb: Any,
) -> None:
    """Saknas tabellen finns inga skäl till avbrott, så felet ska inte bli ett utfall."""
    dynamodb.delete_table(TableName=TABELL)
    arkiv = DynamoDbForfragningar(TABELL, dynamodb)

    with pytest.raises(ClientError) as fel:
        arkiv.spara(_forfragan(A), dubblettnyckel=NYCKEL, skicka_igen=None)

    assert fel.value.response["Error"]["Code"] == "ResourceNotFoundException"


def test_avbruten_transaktion_dar_inget_av_villkoren_slog_fel_kastas_vidare() -> None:
    arkiv = DynamoDbForfragningar(TABELL, _AvbrytUtanVillkor())  # type: ignore[arg-type]

    with pytest.raises(ClientError) as fel:
        arkiv.spara(_forfragan(A), dubblettnyckel=NYCKEL, skicka_igen=None)

    assert fel.value.response["Error"]["Code"] == "TransactionCanceledException"
