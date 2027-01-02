"""Läser och stänger sajternas distributioner i CloudFront (research R63, *Så fungerar vakten*)."""

from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from djpiggvar.trafikvakt.doman.nodstopp import Sajt
from djpiggvar.trafikvakt.tillampning.portar import StangningMisslyckades


class CloudFrontSajter:
    def __init__(self, distributioner: tuple[str, ...]) -> None:
        self._distributioner = distributioner
        self._klient: Any = boto3.client("cloudfront")

    def sajter(self) -> tuple[Sajt, ...]:
        return tuple(self._las(distribution) for distribution in self._distributioner)

    def _las(self, distribution: str) -> Sajt:
        svar = self._klient.get_distribution(Id=distribution)["Distribution"]
        konfiguration = svar["DistributionConfig"]
        adresser = konfiguration.get("Aliases", {}).get("Items", [])
        return Sajt(
            id=distribution,
            adress=adresser[0] if adresser else svar["DomainName"],
            ar_oppen=konfiguration["Enabled"],
            senast_andrad=svar["LastModifiedTime"],
        )

    def stang(self, sajt: Sajt) -> None:
        """CloudFront kräver hela konfigurationen och versionen som den lästes i (`ETag`)."""
        try:
            svar = self._klient.get_distribution(Id=sajt.id)
            konfiguration = svar["Distribution"]["DistributionConfig"]
            self._klient.update_distribution(
                Id=sajt.id,
                IfMatch=svar["ETag"],
                DistributionConfig={**konfiguration, "Enabled": False},
            )
        except (ClientError, BotoCoreError) as fel:
            raise StangningMisslyckades(str(fel)) from fel
