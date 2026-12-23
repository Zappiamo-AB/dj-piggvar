"""Startsidan (contracts/sajt.md), med `WebSite` och utan brödsmulor (research R12). Den länkar
till eventtypsidorna och till de fyra områdessidorna."""

from collections.abc import Sequence
from dataclasses import replace

from djpiggvar.innehall import Eventtyp, Omrade, Sida
from djpiggvar.webbplats.tillampning import eventtypssidor, omradessidor
from djpiggvar.webbplats.tillampning.sidram import STARTSIDAN, ByggdSida, Sidbyggare, sidans_ram
from djpiggvar.webbplats.tillampning.strukturerad_data import webbplatsen


def rendera(
    byggare: Sidbyggare, sida: Sida, eventtyper: Sequence[Eventtyp], omraden: Sequence[Omrade]
) -> ByggdSida:
    webbplats = webbplatsen(byggare.sprak.text("webbplats.namn"), byggare.url(STARTSIDAN))
    ram = replace(sidans_ram(sida, STARTSIDAN), objekt=(webbplats,))
    return byggare.rendera(
        "sidor/start.html.j2",
        ram,
        sida=sida,
        eventtyper=eventtyper,
        adresser=eventtypssidor.ADRESSER,
        omraden=omraden,
        omradenas_adresser={id_: omrade.adress for id_, omrade in omradessidor.OMRADEN.items()},
    )
