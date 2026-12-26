"""Startsidan (contracts/sajt.md), med `WebSite` och utan brödsmulor (research R12). Den har
prisavsnittet (FR-022) och fakta när det finns (FR-051), och länkar till eventtypsidorna och
till områdessidorna. Prisavsnittet kommer från prisreglerna, så sidan dateras också med
prisreglernas datum (research R26, FR-052), och med faktans datum när sidan visar faktan (T355)."""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date

from djpiggvar.innehall import Eventtyp, Fakta, Omrade, Sida
from djpiggvar.webbplats.tillampning import eventtypssidor, omradessidor
from djpiggvar.webbplats.tillampning.pris_och_boka import Prismodell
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
    ska visas (research R55). `prisreglernas_datum` daterar sidan tillsammans med dokumentet."""

    eventtyper: Sequence[Eventtyp]
    omraden: Sequence[Omrade]
    prismodell: Prismodell
    fakta: Fakta | None
    prisreglernas_datum: date


def rendera(byggare: Sidbyggare, sida: Sida, delar: Startsidansdelar) -> ByggdSida:
    webbplats = webbplatsen(byggare.sprak.text("webbplats.namn"), byggare.url(STARTSIDAN))
    ram = replace(
        sidans_ram(sida, STARTSIDAN),
        uppdaterad=senast_andrad(
            sida.uppdaterad, delar.prisreglernas_datum, *faktans_datum(delar.fakta)
        ),
        objekt=(webbplats,),
    )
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
