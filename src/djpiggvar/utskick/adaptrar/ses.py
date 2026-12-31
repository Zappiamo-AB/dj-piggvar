"""Skickar mejl med Amazon SES v2 i eu-north-1 (T075, research R6, R29).

Mejlet skickas som ett färdigbyggt `EmailMessage`. Avsändaren och mottagaren läses ur dess
huvuden, så att SES får samma adresser som mejlet visar. Avsändaren skickas med namnet, eftersom
mottagaren annars bara ser adressen (T435, contracts/mejl.md). `send_email` i SES v2 med ett
färdigbyggt mejl (`Content.Raw`) prövas mot `ses:SendRawEmail`, så Lambdan har både
`ses:SendEmail` och `ses:SendRawEmail` på identiteten (data-model §6, T261).
"""

from email.utils import formataddr, getaddresses, parseaddr
from typing import TYPE_CHECKING

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from djpiggvar.utskick.tillampning.portar import SandningMisslyckades

if TYPE_CHECKING:
    from email.message import EmailMessage

    from mypy_boto3_sesv2 import SESV2Client


class SesMejlSandare:
    def __init__(self, klient: "SESV2Client | None" = None) -> None:
        self._klient = klient or boto3.client("sesv2")

    def skicka(self, meddelande: "EmailMessage") -> str:
        # formataddr kodar å, ä och ö i namnet, eftersom SES bara tar emot ASCII i avsändaren.
        avsandare = formataddr(parseaddr(str(meddelande["From"])))
        mottagare = [adress for _, adress in getaddresses([str(meddelande["To"])])]
        try:
            svar = self._klient.send_email(
                FromEmailAddress=avsandare,
                Destination={"ToAddresses": mottagare},
                Content={"Raw": {"Data": meddelande.as_bytes()}},
            )
        except ClientError as fel:
            raise SandningMisslyckades(_felkoden(fel)) from fel
        except BotoCoreError as fel:
            raise SandningMisslyckades(type(fel).__name__) from fel
        return str(svar["MessageId"])


def _felkoden(fel: ClientError) -> str:
    """AWS felkod, till exempel `AccessDenied` (T257).

    Bara koden, inte felmeddelandet, eftersom SES skriver e-postadresser i meddelandet
    (contracts/mejl.md, Leverans).
    """
    return str(fel.response.get("Error", {}).get("Code", "ClientError"))
