"""Sidan Utrustning (US3-13, FR-050, research R55): grundpaketet och varje tillval med text,
foto och pris inklusive moms, i kalkylatorns ordning (designsystemets Equipment).

Sidan har en `Service` med priserna (research R12). Priserna kommer från prisreglerna, så sidan
dateras också med prisreglernas datum (research R26), och med datumen för tillvalstexterna den
visar (FR-052, T355).
"""

from dataclasses import dataclass, replace
from datetime import date

from djpiggvar.gemensamt.adaptrar.mallar import kronor
from djpiggvar.innehall import Sida
from djpiggvar.prissattning import Tillval
from djpiggvar.webbplats.tillampning.pris_och_boka import (
    Foto,
    Sidunderlag,
    grundpaketets_pris,
    kalkylatorns_datum,
    tillvalens_priser,
    tillvalsrad,
    tillvalstexternas_datum,
)
from djpiggvar.webbplats.tillampning.sidram import (
    ByggdSida,
    Sidbyggare,
    senast_andrad,
    sidans_ram,
)
from djpiggvar.webbplats.tillampning.strukturerad_data import Objekt, Tjanst, tjanst

SID_ID = "utrustning"
SOKVAG = f"/{SID_ID}/"
MALL = "sidor/utrustning.html.j2"
GRUNDPAKETET = "grundpaket"
"""Grundpaketets id i tillvalstexterna (contracts/innehallsmodell.md, `tillval_text`)."""


@dataclass(frozen=True)
class Utrustningskort:
    """Ett kort på sidan. `inkl_moms` är falskt när priset lämnas på förfrågan."""

    namn: str
    pris: str
    inkl_moms: bool
    beskrivning: str | None
    foto: Foto | None
    kraver_text: str | None = None


def rendera(
    byggare: Sidbyggare, sida: Sida, underlag: Sidunderlag, prisreglernas_datum: date
) -> ByggdSida:
    ram = replace(
        sidans_ram(sida, SOKVAG),
        uppdaterad=senast_andrad(sida.uppdaterad, prisreglernas_datum, *_texternas_datum(underlag)),
        objekt=(_tjansten(byggare, sida, underlag),),
    )
    return byggare.rendera(MALL, ram, sida=sida, utrustning=utrustningskort(underlag))


def _texternas_datum(underlag: Sidunderlag) -> list[date]:
    """Datumen för grundpaketets text och tillvalstexterna, som sidan visar."""
    return [*tillvalstexternas_datum(underlag, [GRUNDPAKETET]), *kalkylatorns_datum(underlag)]


def utrustningskort(underlag: Sidunderlag) -> list[Utrustningskort]:
    """Grundpaketet först och sedan tillvalen i prisreglernas ordning, som i kalkylatorn."""
    return [_grundpaketet(underlag), *(_tillvalet(t, underlag) for t in underlag.regler.tillval)]


def _grundpaketet(underlag: Sidunderlag) -> Utrustningskort:
    regler, text = underlag.regler, underlag.tillvalstexter[GRUNDPAKETET]
    return Utrustningskort(
        namn=underlag.sprak.text("utrustning.grundpaket"),
        pris=kronor(regler.inkl_moms(regler.grundpaket.pris)),
        inkl_moms=True,
        beskrivning=text.text,
        foto=text.foto,
    )


def _tillvalet(tillval: Tillval, underlag: Sidunderlag) -> Utrustningskort:
    text = underlag.tillvalstexter.get(tillval.id)
    rad = tillvalsrad(tillval, underlag.regler, underlag.sprak, text)
    return Utrustningskort(
        namn=rad.text,
        pris=rad.pris,
        inkl_moms=tillval.pris is not None,
        beskrivning=rad.beskrivning,
        foto=rad.foto,
        kraver_text=rad.kraver_text,
    )


def _tjansten(byggare: Sidbyggare, sida: Sida, underlag: Sidunderlag) -> Objekt:
    """`Service` med grundpaketet och tillvalen med pris, inklusive moms. Ett tillval utan
    pris har inget erbjudande."""
    regler, sprak = underlag.regler, underlag.sprak
    uppgifter = Tjanst(
        namn=sida.rubrik.sv,
        tjanstetyp=sprak.text("strukturerad_data.tjanstetyp"),
        priser=(grundpaketets_pris(regler, sprak), *tillvalens_priser(regler, sprak)),
    )
    return tjanst(uppgifter, byggare.bas_url)
