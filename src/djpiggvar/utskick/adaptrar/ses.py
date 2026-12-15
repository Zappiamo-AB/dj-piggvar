"""Skickar mejl med Amazon SES i eu-north-1 (T075, research R6).

Mejlet skickas som ett färdigbyggt `EmailMessage`. Avsändaren och mottagaren läses ur dess
huvuden, så att SES får samma adresser som mejlet visar.
"""

from email.utils import getaddresses, parseaddr
from typing import TYPE_CHECKING

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from djpiggvar.utskick.tillampning.portar import SandningMisslyckades

if TYPE_CHECKING:
    from email.message import EmailMessage

    from mypy_boto3_ses import SESClient


class SesMejlSandare:
    def __init__(self, klient: "SESClient | None" = None) -> None:
        self._klient = klient or boto3.client("ses")

    def skicka(self, meddelande: "EmailMessage") -> str:
        avsandare = parseaddr(str(meddelande["From"]))[1]
        mottagare = [adress for _, adress in getaddresses([str(meddelande["To"])])]
        try:
            svar = self._klient.send_raw_email(
                Source=avsandare,
                Destinations=mottagare,
                RawMessage={"Data": meddelande.as_bytes()},
            )
        except (ClientError, BotoCoreError) as fel:
            raise SandningMisslyckades(type(fel).__name__) from fel
        return svar["MessageId"]
