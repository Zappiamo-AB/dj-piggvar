"""Trafiken ur CloudFronts mätvärden, och mätvärdena som larmen läser (research R63).

CloudFronts mätvärden finns bara i us-east-1. Vaktens egna skrivs i Lambdans region, där larmen
finns.
"""

from datetime import datetime
from typing import Any

import boto3

from djpiggvar.trafikvakt.doman.nodstopp import Sajt
from djpiggvar.trafikvakt.doman.trafik import Matpunkt, Trafik

CLOUDFRONTS_REGION = "us-east-1"
EN_MINUT = 60
"""Ett dygn i minuter är 1 440 värden, som är det högsta antal CloudWatch ger i ett svar."""


class CloudFrontTrafik:
    def __init__(self) -> None:
        self._klient: Any = boto3.client("cloudwatch", region_name=CLOUDFRONTS_REGION)

    def matpunkter(self, sajt: Sajt, *, fran: datetime, till: datetime) -> list[Matpunkt]:
        """En mätpunkt per minut för anropen och en för datamängden."""
        anrop = self._las("Requests", sajt, fran, till)
        byte = self._las("BytesDownloaded", sajt, fran, till)
        return [
            *(Matpunkt(start, Trafik(anrop=antal)) for start, antal in anrop),
            *(Matpunkt(start, Trafik(byte=antal)) for start, antal in byte),
        ]

    def _las(
        self, matvarde: str, sajt: Sajt, fran: datetime, till: datetime
    ) -> list[tuple[datetime, int]]:
        svar = self._klient.get_metric_statistics(
            Namespace="AWS/CloudFront",
            MetricName=matvarde,
            Dimensions=[
                {"Name": "DistributionId", "Value": sajt.id},
                {"Name": "Region", "Value": "Global"},
            ],
            StartTime=fran,
            EndTime=till,
            Period=EN_MINUT,
            Statistics=["Sum"],
        )
        return [(punkt["Timestamp"], round(punkt["Sum"])) for punkt in svar["Datapoints"]]


class CloudWatchLarmvarden:
    def __init__(self) -> None:
        self._klient: Any = boto3.client("cloudwatch")

    def skriv(self, timme: Trafik) -> None:
        self._klient.put_metric_data(
            Namespace="DjPiggvar/Trafik",
            MetricData=[
                {"MetricName": "AnropPerTimme", "Value": timme.anrop, "Unit": "Count"},
                {"MetricName": "BytesPerTimme", "Value": timme.byte, "Unit": "Bytes"},
            ],
        )
