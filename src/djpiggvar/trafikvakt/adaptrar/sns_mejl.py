"""Mejlet till ägaren om ett nödstopp, skickat via larmämnet i SNS (US7-6, US7-9, research R63).

Texterna står i `[trafikvakt]` i content/sv/ui.toml. Mejlet är ren text, eftersom SNS inte
skickar HTML.
"""

from typing import Any

import boto3

from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.trafikvakt.doman.nodstopp import Nodstopp, Sajt
from djpiggvar.trafikvakt.doman.trafik import NaddGrans

GIGABYTE = 10**9


class SnsStoppmejl:
    def __init__(self, amne_arn: str, sprak: Sprakfil) -> None:
        self._amne_arn = amne_arn
        self._sprak = sprak
        self._klient: Any = boto3.client("sns")

    def skicka(self, nodstopp: Nodstopp) -> None:
        amnesrad = "amne_oppen" if nodstopp.misslyckade else "amne"
        self._klient.publish(
            TopicArn=self._amne_arn,
            Subject=self._sprak.text(f"trafikvakt.{amnesrad}"),
            Message=self._texten(nodstopp),
        )

    def _texten(self, nodstopp: Nodstopp) -> str:
        oppna = [misslyckad.sajt for misslyckad in nodstopp.misslyckade]
        stycken = [
            self._sprak.text("trafikvakt.inledning"),
            *(self._gransen(nadd) for nadd in nodstopp.nadda_granser),
            *self._sajterna("stangda", list(nodstopp.stangda)),
            *self._sajterna("oppna", oppna),
            self._sprak.text("trafikvakt.oppna_igen"),
        ]
        return "\n\n".join(stycken)

    def _gransen(self, nadd: NaddGrans) -> str:
        return self._sprak.text(
            f"trafikvakt.grans_{nadd.period.value}",
            grans_anrop=_antal(nadd.grans.anrop),
            grans_data=_gigabyte(nadd.grans.byte),
            anrop=_antal(nadd.uppmatt.anrop),
            data=_gigabyte(nadd.uppmatt.byte),
        )

    def _sajterna(self, lage: str, sajter: list[Sajt]) -> list[str]:
        """Ett stycke med en rubrik och en rad per sajt, eller inget stycke utan sajter."""
        if not sajter:
            return []
        rader = [
            self._sprak.text(f"trafikvakt.{lage}_rad", sajt=sajt.adress, id=sajt.id)
            for sajt in sajter
        ]
        return ["\n".join([self._sprak.text(f"trafikvakt.{lage}"), *rader])]


def _antal(antal: int) -> str:
    """Mellanslag mellan tusentalen: 50000 blir "50 000"."""
    return f"{antal:,}".replace(",", " ")


def _gigabyte(byte: int) -> str:
    """Högst en decimal: "20 GB" eller "1,2 GB"."""
    return f"{byte / GIGABYTE:.1f}".removesuffix(".0").replace(".", ",") + " GB"
