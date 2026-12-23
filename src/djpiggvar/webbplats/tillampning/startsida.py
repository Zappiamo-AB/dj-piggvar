"""Startsidan (contracts/sajt.md), med `WebSite` och utan brödsmulor (research R12). Den har
prisavsnittet (FR-022) och fakta när det finns (FR-051), och länkar till eventtypsidorna och
till områdessidorna."""

from collections.abc import Sequence
from dataclasses import dataclass, replace

from djpiggvar.innehall import Eventtyp, Fakta, Omrade, Sida
from djpiggvar.webbplats.tillampning import eventtypssidor, omradessidor
from djpiggvar.webbplats.tillampning.pris_och_boka import Prismodell
from djpiggvar.webbplats.tillampning.sidram import STARTSIDAN, ByggdSida, Sidbyggare, sidans_ram
from djpiggvar.webbplats.tillampning.strukturerad_data import webbplatsen


@dataclass(frozen=True)
class Startsidansdelar:
    """Det startsidan visar utöver sidans eget innehåll. `fakta` är `None` när avsnittet inte
    ska visas (research R55)."""

    eventtyper: Sequence[Eventtyp]
    omraden: Sequence[Omrade]
    prismodell: Prismodell
    fakta: Fakta | None


def rendera(byggare: Sidbyggare, sida: Sida, delar: Startsidansdelar) -> ByggdSida:
    webbplats = webbplatsen(byggare.sprak.text("webbplats.namn"), byggare.url(STARTSIDAN))
    ram = replace(sidans_ram(sida, STARTSIDAN), objekt=(webbplats,))
    return byggare.rendera(
        "sidor/start.html.j2",
        ram,
        sida=sida,
        prismodell=delar.prismodell,
        fakta=delar.fakta,
        eventtyper=delar.eventtyper,
        adresser=eventtypssidor.ADRESSER,
        omraden=delar.omraden,
        omradenas_adresser={id_: omrade.adress for id_, omrade in omradessidor.OMRADEN.items()},
    )
