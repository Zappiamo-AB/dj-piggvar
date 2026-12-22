"""Förfrågningsarkivet i DynamoDB-tabellen `djpiggvar` (T068, research R5, data-model §5 och §6).

Förfrågan sparas som `FORFRAGAN#<referens>` och dubblettnyckeln som `DUBBLETT#<sha256>`, i
samma transaktion (`TransactWriteItems`). Förfrågan skrivs bara om referensen är ny. Nyckeln
skrivs bara om den saknas, är äldre än 10 minuter eller pekar på förfrågan i `skicka_igen`.
Slår ett villkor fel sparas ingenting.
"""

from collections.abc import Mapping
from dataclasses import asdict
from datetime import UTC, date, datetime, time
from typing import TYPE_CHECKING, Any

import boto3
from boto3.dynamodb.types import TypeDeserializer, TypeSerializer
from botocore.exceptions import ClientError

from djpiggvar.forfragningar.doman.bokningsforfragan import Bokningsforfragan, Mejlstatus
from djpiggvar.forfragningar.doman.dubblett import (
    DUBBLETT_GILTIGHET,
    dubblett_radera_efter,
)
from djpiggvar.forfragningar.doman.referens import Referens
from djpiggvar.forfragningar.doman.varden import (
    Eventuppgifter,
    Faktureringsuppgifter,
    Kontaktuppgifter,
)
from djpiggvar.forfragningar.tillampning.portar import (
    Mejlmottagare,
    MojligDubblett,
    ReferensenFinns,
    Sparad,
    Sparresultat,
    Utskicksstatus,
)
from djpiggvar.gemensamt.doman.organisationsnummer import Organisationsnummer
from djpiggvar.prissattning import Prisforslag, Prisrad

if TYPE_CHECKING:
    from mypy_boto3_dynamodb import DynamoDBClient
    from mypy_boto3_dynamodb.type_defs import TransactWriteItemTypeDef

FORFRAGAN_PREFIX = "FORFRAGAN#"
VILLKOR_NY_POST = "attribute_not_exists(pk)"
VILLKOR_NYCKEL = "attribute_not_exists(pk) OR skapad < :aldsta_gallande"
VILLKOR_NYCKEL_SKICKA_IGEN = VILLKOR_NYCKEL + " OR referens = :skicka_igen"
VILLKORET_SLOG_FEL = "ConditionalCheckFailed"
UPPDATERINGENS_VILLKOR_SLOG_FEL = "ConditionalCheckFailedException"
STATUSFALT = {"dj": "mejl_dj", "besokare": "mejl_besokare"}
GAMMAL_FLAGGA = "exklusive_silent_disco"
"""Prisförslagets flagga före revision 8, ersatt av listan `exklusive_tillval`."""

_TILL_DYNAMODB = TypeSerializer()
_FRAN_DYNAMODB = TypeDeserializer()


class DynamoDbForfragningar:
    def __init__(self, tabell: str, klient: "DynamoDBClient | None" = None) -> None:
        self._tabell = tabell
        self._klient = klient or boto3.client("dynamodb")

    def gallande_dubblett(self, dubblettnyckel: str, nu: datetime) -> MojligDubblett | None:
        svar = self._klient.get_item(
            TableName=self._tabell, Key={"pk": {"S": dubblettnyckel}}, ConsistentRead=True
        )
        if "Item" not in svar:
            return None
        nyckel = _mojlig_dubblett(svar["Item"])
        if nyckel.galler_vid(nu):
            return nyckel
        return None

    def spara(
        self,
        forfragan: Bokningsforfragan,
        dubblettnyckel: str,
        skicka_igen: Referens | None,
    ) -> Sparresultat:
        try:
            self._klient.transact_write_items(
                TransactItems=[
                    self._skriv_forfragan(forfragan),
                    self._skriv_nyckel(forfragan, dubblettnyckel, skicka_igen),
                ]
            )
        except ClientError as fel:
            return _villkoret_som_slog_fel(fel)
        return Sparad()

    def hamta(self, referens: Referens) -> Bokningsforfragan | None:
        post = self._las_post(referens)
        return None if post is None else _forfragan_fran_post(post)

    def utskicksstatus(self, referens: Referens) -> Utskicksstatus | None:
        post = self._las_post(referens)
        if post is None:
            return None
        return Utskicksstatus(post["mejl_dj"], post["mejl_besokare"], int(post["forsok"]))

    def _las_post(self, referens: Referens) -> dict[str, Any] | None:
        svar = self._klient.get_item(
            TableName=self._tabell, Key=_forfragans_nyckel(referens), ConsistentRead=True
        )
        if "Item" not in svar:
            return None
        return {namn: _FRAN_DYNAMODB.deserialize(varde) for namn, varde in svar["Item"].items()}

    def satt_mejlstatus(
        self, referens: Referens, mottagare: Mejlmottagare, status: Mejlstatus
    ) -> bool:
        """Villkorad uppdatering: bara om statusen fortfarande är `vantar` (data-model §5)."""
        try:
            self._klient.update_item(
                TableName=self._tabell,
                Key=_forfragans_nyckel(referens),
                UpdateExpression="SET #falt = :ny",
                ConditionExpression="#falt = :vantar",
                ExpressionAttributeNames={"#falt": STATUSFALT[mottagare]},
                ExpressionAttributeValues=_till_dynamodb({":ny": status, ":vantar": "vantar"}),
            )
        except ClientError as fel:
            if fel.response["Error"]["Code"] == UPPDATERINGENS_VILLKOR_SLOG_FEL:
                return False
            raise
        return True

    def oka_forsok(self, referens: Referens) -> int:
        try:
            svar = self._klient.update_item(
                TableName=self._tabell,
                Key=_forfragans_nyckel(referens),
                UpdateExpression="ADD forsok :ett",
                ConditionExpression="attribute_exists(pk)",
                ExpressionAttributeValues=_till_dynamodb({":ett": 1}),
                ReturnValues="UPDATED_NEW",
            )
        except ClientError as fel:
            if fel.response["Error"]["Code"] == UPPDATERINGENS_VILLKOR_SLOG_FEL:
                raise LookupError(f"Förfrågan {referens.varde} finns inte.") from fel
            raise
        return int(_FRAN_DYNAMODB.deserialize(svar["Attributes"]["forsok"]))

    def _skriv_forfragan(self, forfragan: Bokningsforfragan) -> "TransactWriteItemTypeDef":
        return {
            "Put": {
                "TableName": self._tabell,
                "Item": _till_dynamodb(_forfragan_post(forfragan)),
                "ConditionExpression": VILLKOR_NY_POST,
            }
        }

    def _skriv_nyckel(
        self, forfragan: Bokningsforfragan, dubblettnyckel: str, skicka_igen: Referens | None
    ) -> "TransactWriteItemTypeDef":
        varden = {":aldsta_gallande": _tid(forfragan.skapad - DUBBLETT_GILTIGHET)}
        villkor = VILLKOR_NYCKEL
        if skicka_igen is not None:
            varden[":skicka_igen"] = skicka_igen.varde
            villkor = VILLKOR_NYCKEL_SKICKA_IGEN
        return {
            "Put": {
                "TableName": self._tabell,
                "Item": _till_dynamodb(_nyckel_post(forfragan, dubblettnyckel)),
                "ConditionExpression": villkor,
                "ExpressionAttributeValues": _till_dynamodb(varden),
                "ReturnValuesOnConditionCheckFailure": "ALL_OLD",
            }
        }


def _forfragans_nyckel(referens: Referens) -> dict[str, Any]:
    return _till_dynamodb({"pk": FORFRAGAN_PREFIX + referens.varde})


def _villkoret_som_slog_fel(fel: ClientError) -> Sparresultat:
    """Utfallet när transaktionen avbröts. Andra fel än ett villkor kastas vidare.

    Skälen kommer i samma ordning som skrivningarna: förfrågan först, nyckeln sedan.
    """
    skal = fel.response.get("CancellationReasons", [])
    if len(skal) != 2:
        raise fel
    forfragans, nyckelns = skal
    if nyckelns.get("Code") == VILLKORET_SLOG_FEL:
        return _mojlig_dubblett(nyckelns["Item"])
    if forfragans.get("Code") == VILLKORET_SLOG_FEL:
        return ReferensenFinns()
    raise fel


def _forfragan_post(forfragan: Bokningsforfragan) -> dict[str, Any]:
    """Förfrågan med fälten i data-model §5. Fakturering finns bara för företag."""
    post: dict[str, Any] = {
        "pk": FORFRAGAN_PREFIX + forfragan.referens.varde,
        "referens": forfragan.referens.varde,
        "skapad": _tid(forfragan.skapad),
        "kontakt": asdict(forfragan.kontakt),
        "event": _event(forfragan.event),
        "prisforslag": _prisforslag(forfragan.prisforslag),
        "mejl_dj": forfragan.mejl_dj,
        "mejl_besokare": forfragan.mejl_besokare,
        "forsok": forfragan.forsok,
        "radera_efter": forfragan.radera_efter,
    }
    if forfragan.fakturering is not None:
        post["fakturering"] = _fakturering(forfragan.fakturering)
    return post


def _prisforslag(forslag: Prisforslag) -> dict[str, Any]:
    """Prisförslaget utan de ignorerade tillvalen, som inte sparas (US2-16, FR-060)."""
    post = asdict(forslag)
    del post["ignorerade_tillval"]
    return post


def _forfragan_fran_post(post: Mapping[str, Any]) -> Bokningsforfragan:
    """Bygger förfrågan av posten, med motsatsen till `_forfragan_post`."""
    fakturering = post.get("fakturering")
    return Bokningsforfragan(
        referens=Referens(post["referens"]),
        skapad=datetime.fromisoformat(post["skapad"]),
        kontakt=Kontaktuppgifter(**post["kontakt"]),
        fakturering=None if fakturering is None else _fakturering_fran_post(fakturering),
        event=_event_fran_post(post["event"]),
        prisforslag=_prisforslag_fran_post(post["prisforslag"]),
        mejl_dj=post["mejl_dj"],
        mejl_besokare=post["mejl_besokare"],
        forsok=int(post["forsok"]),
        radera_efter=int(post["radera_efter"]),
    )


def _fakturering_fran_post(post: Mapping[str, Any]) -> Faktureringsuppgifter:
    return Faktureringsuppgifter(
        **{**post, "organisationsnummer": Organisationsnummer(post["organisationsnummer"])}
    )


def _event_fran_post(post: Mapping[str, Any]) -> Eventuppgifter:
    antal_gaster = post["antal_gaster"]
    return Eventuppgifter(
        **{
            **post,
            "datum": date.fromisoformat(post["datum"]),
            "starttid": time.fromisoformat(post["starttid"]),
            "tillval": frozenset(post["tillval"]),
            "antal_gaster": None if antal_gaster is None else int(antal_gaster),
            "timmar": int(post["timmar"]),
        }
    )


def _prisforslag_fran_post(post: Mapping[str, Any]) -> Prisforslag:
    heltal = ("summa_exkl_moms", "moms", "summa_inkl_moms")
    falt = {nyckel: varde for nyckel, varde in post.items() if nyckel != GAMMAL_FLAGGA}
    return Prisforslag(
        **{
            **falt,
            **{namn: int(post[namn]) for namn in heltal},
            "rader": tuple(_prisrad_fran_post(rad) for rad in post["rader"]),
            "exklusive_tillval": _exklusive_tillval_fran_post(post),
            "ignorerade_tillval": (),
        }
    )


def _exklusive_tillval_fran_post(post: Mapping[str, Any]) -> tuple[str, ...]:
    """Listan, eller i en post från före revision 8 flaggan `exklusive_silent_disco`.

    Då var silent disco det enda tillvalet utan pris (data-model §2).
    """
    if "exklusive_tillval" in post:
        return tuple(post["exklusive_tillval"])
    return ("silent_disco",) if post.get(GAMMAL_FLAGGA) else ()


def _prisrad_fran_post(post: Mapping[str, Any]) -> Prisrad:
    belopp = ("belopp_exkl_moms", "belopp_inkl_moms")
    return Prisrad(
        **{
            **post,
            "antal": int(post["antal"]),
            **{falt: None if post[falt] is None else int(post[falt]) for falt in belopp},
        }
    )


def _event(event: Eventuppgifter) -> dict[str, Any]:
    """Datum och tid som text och tillvalen som en sorterad lista."""
    return {
        **asdict(event),
        "datum": event.datum.isoformat(),
        "starttid": event.starttid.strftime("%H:%M"),
        "tillval": sorted(event.tillval),
    }


def _fakturering(fakturering: Faktureringsuppgifter) -> dict[str, Any]:
    return {**asdict(fakturering), "organisationsnummer": str(fakturering.organisationsnummer)}


def _nyckel_post(forfragan: Bokningsforfragan, dubblettnyckel: str) -> dict[str, Any]:
    """Dubblettnyckeln med referensen, tiden och TTL 10 minuter (data-model §6)."""
    return {
        "pk": dubblettnyckel,
        "referens": forfragan.referens.varde,
        "skapad": _tid(forfragan.skapad),
        "radera_efter": dubblett_radera_efter(forfragan.skapad),
    }


def _mojlig_dubblett(post: Mapping[str, Any]) -> MojligDubblett:
    return MojligDubblett(
        referens=Referens(_FRAN_DYNAMODB.deserialize(post["referens"])),
        skapad=datetime.fromisoformat(_FRAN_DYNAMODB.deserialize(post["skapad"])),
    )


def _tid(tidpunkt: datetime) -> str:
    """Tidpunkten i UTC med mikrosekunder, så att texterna kan jämföras i villkoren."""
    return tidpunkt.astimezone(UTC).isoformat(timespec="microseconds")


def _till_dynamodb(varden: dict[str, Any]) -> dict[str, Any]:
    return {namn: _TILL_DYNAMODB.serialize(varde) for namn, varde in varden.items()}
