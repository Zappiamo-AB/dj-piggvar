"""Eventtypsidorna (US3-4, contracts/sajt.md). Id:t kommer från prisreglerna men adressen är
fast i koden: studentfest har id:t `student`."""

from jinja2 import Environment

from djpiggvar.innehall import Eventtyp
from djpiggvar.webbplats.tillampning.meta import Meta

ADRESSER = {
    "brollop": "/brollop/",
    "foretagsfest": "/foretagsfest/",
    "fodelsedag": "/fodelsedag/",
    "student": "/studentfest/",
    "klubb": "/klubb/",
    "privatfest": "/privatfest/",
}
KALKYLATORN = "/pris-och-boka/"


def rendera(miljo: Environment, eventtyp: Eventtyp) -> str:
    adress = ADRESSER[eventtyp.id]
    return miljo.get_template("sidor/eventtyp.html.j2").render(
        meta=Meta(eventtyp.titel.sv, eventtyp.beskrivning.sv, adress),
        sida=eventtyp,
        kalkylator_lank=f"{KALKYLATORN}?eventtyp={eventtyp.id}",
        senast_uppdaterad=eventtyp.uppdaterad,
    )
