"""Läser config/trafikvakt.toml och skapar värdeobjektet Trafikgranser."""

import tomllib
from pathlib import Path

from djpiggvar.trafikvakt.doman.trafik import Trafikgrans, Trafikgranser


def las_trafikgranser(fil: Path) -> Trafikgranser:
    data = tomllib.loads(fil.read_text(encoding="utf-8"))

    def gransen(namn: str) -> Trafikgrans:
        return Trafikgrans(anrop=data[namn]["anrop"], byte=data[namn]["byte"])

    return Trafikgranser(
        larm_timme=gransen("larm_timme"),
        stopp_timme=gransen("stopp_timme"),
        stopp_dygn=gransen("stopp_dygn"),
    )
