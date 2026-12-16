"""DynamoDB-klienten som adaptrarna använder när ingen klient skickas in (T186, research R1).

Klienten skapas med botocore direkt i stället för med boto3. Att importera boto3 tar cirka
140 ms vid kall start i Lambdan (boto3.compat och s3transfer), och adaptrarna behöver bara
klienten, som botocore ger.
"""

from typing import TYPE_CHECKING, cast

import botocore.session

if TYPE_CHECKING:
    from mypy_boto3_dynamodb import DynamoDBClient


def ny_dynamodb_klient() -> "DynamoDBClient":
    """En DynamoDB-klient med region och nycklar från miljön, som `boto3.client("dynamodb")`."""
    klient = botocore.session.get_session().create_client("dynamodb")
    return cast("DynamoDBClient", klient)
