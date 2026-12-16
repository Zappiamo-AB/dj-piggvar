"""Räknarna för begränsning av anrop i DynamoDB-tabellen `djpiggvar` (data-model §6).

Posten `GRANS#<regel>#<hash>#<fönster>` ökas atomiskt. TTL-attributet `radera_efter` gör att
DynamoDB raderar posten när fönstret är slut. Om DynamoDB inte svarar kastas
RaknarenSvararInte, och anropet stoppas (research R7).
"""

from typing import TYPE_CHECKING

from botocore.exceptions import BotoCoreError, ClientError

from djpiggvar.gemensamt.adaptrar.dynamodb_klient import ny_dynamodb_klient
from djpiggvar.gemensamt.tillampning.begransning import RaknarenSvararInte

if TYPE_CHECKING:
    from mypy_boto3_dynamodb import DynamoDBClient


class DynamoDbBegransning:
    def __init__(self, tabell: str, klient: "DynamoDBClient | None" = None) -> None:
        self._tabell = tabell
        self._klient = klient or ny_dynamodb_klient()

    def oka(self, nyckel: str, radera_efter: int) -> int:
        try:
            svar = self._klient.update_item(
                TableName=self._tabell,
                Key={"pk": {"S": nyckel}},
                UpdateExpression="ADD antal :ett SET radera_efter = :radera_efter",
                ExpressionAttributeValues={
                    ":ett": {"N": "1"},
                    ":radera_efter": {"N": str(radera_efter)},
                },
                ReturnValues="UPDATED_NEW",
            )
        except (BotoCoreError, ClientError) as fel:
            raise RaknarenSvararInte(str(fel)) from fel
        return int(svar["Attributes"]["antal"]["N"])
