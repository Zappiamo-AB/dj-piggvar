"""Startsidan (contracts/sajt.md), med `WebSite` och utan brödsmulor (research R12). Den visar
fakta när det finns (FR-051), och länkar till eventtypsidorna och till områdessidorna. Sidan
dateras efter sitt dokument, och efter faktan när den visas (FR-052, T355, research R64)."""

from collections.abc import Sequence
from dataclasses import dataclass, replace

from djpiggvar.innehall import Eventtyp, Fakta, Omrade, Sida
from djpiggvar.webbplats.tillampning import eventtypssidor, omradessidor
from djpiggvar.webbplats.tillampning.sidram import (
    STARTSIDAN,
    ByggdSida,
    Sidbyggare,
    faktans_datum,
    senast_andrad,
    sidans_ram,
)
from djpiggvar.webbplats.tillampning.strukturerad_data import webbplatsen


@dataclass(frozen=True)
class Startsidansdelar:
    """Det startsidan visar utöver sidans eget innehåll. `fakta` är `None` när avsnittet inte
    ska visas (research R55)."""

    eventtyper: Sequence[Eventtyp]
    omraden: Sequence[Omrade]
    fakta: Fakta | None


def rendera(byggare: Sidbyggare, sida: Sida, delar: Startsidansdelar) -> ByggdSida:
    webbplats = webbplatsen(byggare.sprak.text("webbplats.namn"), byggare.url(STARTSIDAN))
    ram = replace(
        sidans_ram(sida, STARTSIDAN),
        uppdaterad=senast_andrad(sida.uppdaterad, *faktans_datum(delar.fakta)),
        objekt=(webbplats,),
    )
    return byggare.rendera(
        "sidor/start.html.j2",
        ram,
        sida=sida,
        fakta=delar.fakta,
        eventtyper=delar.eventtyper,
        adresser=eventtypssidor.ADRESSER,
        omraden=delar.omraden,
        omradenas_adresser={id_: omrade.adress for id_, omrade in omradessidor.OMRADEN.items()},
    )
