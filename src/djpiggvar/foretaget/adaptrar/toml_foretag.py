"""Läser config/foretag.toml och skapar värdeobjektet Foretagsuppgifter."""

import tomllib
from pathlib import Path
from typing import Any

from djpiggvar.foretaget.doman.foretagsuppgifter import (
    Adress,
    FelIForetagsuppgifter,
    Foretagsuppgifter,
    Personuppgiftsbitrade,
)
from djpiggvar.gemensamt.doman.organisationsnummer import (
    OgiltigtOrganisationsnummer,
    Organisationsnummer,
)

OBLIGATORISKA = (
    "bolagsnamn",
    "varumarke",
    "organisationsnummer",
    "momsregistreringsnummer",
    "f_skatt",
    "postadress",
    "epost",
    "telefon",
    "faktura_epost",
    "personuppgiftsbitraden",
)


def _adress(data: dict[str, Any], namn: str) -> Adress:
    try:
        return Adress(gata=data["gata"], postnummer=data["postnummer"], ort=data["ort"])
    except KeyError as fel:
        raise FelIForetagsuppgifter(f"{namn} saknar {fel.args[0]}.") from fel


def las_foretagsuppgifter(fil: Path) -> Foretagsuppgifter:
    """Läser och validerar företagsuppgifterna. Kastar FelIForetagsuppgifter vid fel."""
    data = tomllib.loads(fil.read_text(encoding="utf-8"))
    saknas = [falt for falt in OBLIGATORISKA if falt not in data]
    if saknas:
        raise FelIForetagsuppgifter(f"Företagsuppgifterna saknar: {', '.join(saknas)}.")
    try:
        organisationsnummer = Organisationsnummer.fran_text(str(data["organisationsnummer"]))
    except OgiltigtOrganisationsnummer as fel:
        raise FelIForetagsuppgifter(f"organisationsnummer: {fel}") from fel
    faktura = data.get("fakturaadress")
    return Foretagsuppgifter(
        bolagsnamn=data["bolagsnamn"],
        varumarke=data["varumarke"],
        organisationsnummer=organisationsnummer,
        momsregistreringsnummer=data["momsregistreringsnummer"],
        f_skatt=bool(data["f_skatt"]),
        postadress=_adress(data["postadress"], "postadress"),
        fakturaadress=_adress(faktura, "fakturaadress") if faktura else None,
        epost=data["epost"],
        telefon=data["telefon"],
        faktura_epost=data["faktura_epost"],
        personuppgiftsbitraden=tuple(
            Personuppgiftsbitrade(namn=b["namn"], syfte=b["syfte"], land=b["land"])
            for b in data["personuppgiftsbitraden"]
        ),
    )
