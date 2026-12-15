"""Kön för mejl som inte gick att skicka (T076, research R6, data-model §6).

Ett meddelande betyder att ett mejl fick status `misslyckat` vid det sista försöket. Larmet
på kön (T077) skickar e-post till ägaren. Meddelandet har referensen och vem mejlet gick till
(`dj` eller `besokare`), aldrig en personuppgift.
"""

import json
from typing import Any

import boto3

from djpiggvar.forfragningar import Mejlmottagare, Referens


class SqsMisslyckade:
    def __init__(self, ko_url: str, klient: Any | None = None) -> None:
        self._ko_url = ko_url
        self._klient = klient or boto3.client("sqs")

    def rapportera(self, referens: Referens, mottagare: Mejlmottagare) -> None:
        meddelande = {"referens": referens.varde, "mottagare": mottagare}
        self._klient.send_message(QueueUrl=self._ko_url, MessageBody=json.dumps(meddelande))
