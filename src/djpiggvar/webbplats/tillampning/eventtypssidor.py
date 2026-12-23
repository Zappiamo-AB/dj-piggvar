"""Eventtypsidorna (US3-4, contracts/sajt.md), med en `Service` för eventtypen (research R12).
Id:t kommer från prisreglerna men adressen är fast i koden: studentfest har id:t `student`."""

from dataclasses import replace

from djpiggvar.innehall import Eventtyp
from djpiggvar.webbplats.tillampning.sidram import ByggdSida, Sidbyggare, sidans_ram
from djpiggvar.webbplats.tillampning.strukturerad_data import Tjanst, tjanst

ADRESSER = {
    "brollop": "/brollop/",
    "foretagsfest": "/foretagsfest/",
    "fodelsedag": "/fodelsedag/",
    "student": "/studentfest/",
    "klubb": "/klubb/",
    "privatfest": "/privatfest/",
}
KALKYLATORN = "/pris-och-boka/"


def rendera(byggare: Sidbyggare, eventtyp: Eventtyp) -> ByggdSida:
    adress = ADRESSER[eventtyp.id]
    uppgifter = Tjanst(eventtyp.rubrik.sv, byggare.sprak.text(f"eventtyper.{eventtyp.id}"))
    ram = replace(sidans_ram(eventtyp, adress), objekt=(tjanst(uppgifter, byggare.bas_url),))
    return byggare.rendera(
        "sidor/eventtyp.html.j2",
        ram,
        sida=eventtyp,
        kalkylator_lank=f"{KALKYLATORN}?eventtyp={eventtyp.id}",
    )
