"""Översätter poster från DynamoDB Streams till händelsen `ForfraganMottagen` (T076, research R27).

Strömmen skickar bara en `INSERT` av en förfrågan, eftersom filtret i infrastrukturen (T077)
säger det. Adaptern kontrollerar det också, så att en annan post aldrig startar ett utskick.
Posten har typade värden (`{"S": "…"}`) och innehåller personuppgifter, men händelsen får bara
referensen och tidpunkten (data-model §5b).
"""

from datetime import datetime
from typing import Any

from djpiggvar.forfragningar import ForfraganMottagen, Referens

FORFRAGAN_PREFIX = "FORFRAGAN#"


def handelser_fran_strom(strom: dict[str, Any]) -> list[ForfraganMottagen]:
    """En händelse för varje `INSERT` av en förfrågan, i den ordning posterna kom."""
    return [
        _handelse(post["dynamodb"]["NewImage"])
        for post in strom["Records"]
        if _ar_ny_forfragan(post)
    ]


def _ar_ny_forfragan(post: dict[str, Any]) -> bool:
    nyckel: str = post["dynamodb"]["Keys"]["pk"]["S"]
    return post["eventName"] == "INSERT" and nyckel.startswith(FORFRAGAN_PREFIX)


def _handelse(ny_post: dict[str, Any]) -> ForfraganMottagen:
    referens = ny_post["pk"]["S"].removeprefix(FORFRAGAN_PREFIX)
    return ForfraganMottagen(
        referens=Referens(referens), tidpunkt=datetime.fromisoformat(ny_post["skapad"]["S"])
    )
