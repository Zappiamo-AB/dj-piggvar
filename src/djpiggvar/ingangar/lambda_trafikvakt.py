"""Lambda-hanteraren för trafikvakten (T457, kompositionsrot, US7, research R63).

EventBridge startar hanteraren var femte minut. Den kontrollerar trafiken
(`kontrollera_trafiken`) och loggar vad som hände.

Miljövariabler: DJPIGGVAR_DISTRIBUTIONER (distributionernas id med komma emellan) och
DJPIGGVAR_LARMAMNE (larmämnets ARN).
"""

import logging
import os
from datetime import UTC, datetime
from functools import cache

from djpiggvar.gemensamt.adaptrar.loggning import logga
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.ingangar.sokvagar import projektrot
from djpiggvar.trafikvakt import las_trafikgranser
from djpiggvar.trafikvakt.adaptrar.cloudfront_sajter import CloudFrontSajter
from djpiggvar.trafikvakt.adaptrar.cloudwatch import CloudFrontTrafik, CloudWatchLarmvarden
from djpiggvar.trafikvakt.adaptrar.sns_mejl import SnsStoppmejl
from djpiggvar.trafikvakt.doman.nodstopp import Nodstopp
from djpiggvar.trafikvakt.tillampning.kontrollera_trafiken import (
    Vaktberoenden,
    kontrollera_trafiken,
)

DISTRIBUTIONER = "DJPIGGVAR_DISTRIBUTIONER"
LARMAMNE = "DJPIGGVAR_LARMAMNE"


@cache
def starta() -> Vaktberoenden:
    """Läser konfigurationen en gång. Saknas en miljövariabel stoppas hanteraren direkt."""
    rot = projektrot()
    return Vaktberoenden(
        granser=las_trafikgranser(rot / "config" / "trafikvakt.toml"),
        styrning=CloudFrontSajter(tuple(os.environ[DISTRIBUTIONER].split(","))),
        matare=CloudFrontTrafik(),
        larmvarden=CloudWatchLarmvarden(),
        mejl=SnsStoppmejl(os.environ[LARMAMNE], Sprakfil.las(rot / "content" / "sv" / "ui.toml")),
    )


def hantera(handelse: object, kontext: object) -> None:
    """Ingången för schemat i EventBridge."""
    del handelse, kontext
    resultat = kontrollera_trafiken(starta(), datetime.now(UTC))
    logga(
        "trafik_kontrollerad",
        anrop_timme=resultat.timme.anrop,
        byte_timme=resultat.timme.byte,
        anrop_dygn=resultat.dygn.anrop,
        byte_dygn=resultat.dygn.byte,
    )
    if resultat.nodstopp:
        _logga_nodstoppet(resultat.nodstopp)


def _logga_nodstoppet(nodstopp: Nodstopp) -> None:
    logga("nodstopp", logging.WARNING, stangda=[sajt.id for sajt in nodstopp.stangda])
    for misslyckad in nodstopp.misslyckade:
        logga(
            "nodstopp_misslyckat",
            logging.ERROR,
            distribution=misslyckad.sajt.id,
            orsak=misslyckad.orsak,
        )
