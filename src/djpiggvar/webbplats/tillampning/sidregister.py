"""Sajtens publicerade sidor i den ordning de byggs (contracts/sajt.md).

Varje sida renderas med `Sidbyggare`, som lägger verksamheten (`EntertainmentBusiness`) i varje
sidas JSON-LD (research R12). Sidorna med priser från prisreglerna, Pris och boka, Vanliga
frågor, Utrustning och områdessidorna, dateras också med prisreglernas datum (research R26).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from jinja2 import Environment

from djpiggvar.foretaget import Foretagsuppgifter
from djpiggvar.gemensamt.adaptrar.mallar import kronor
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.innehall import (
    Bild,
    Bokningsvillkor,
    DjProfil,
    Eventtyp,
    Fakta,
    Fraga,
    Omrade,
    Sida,
    Tillvalstext,
)
from djpiggvar.prissattning import Prisregler
from djpiggvar.webbplats.tillampning import (
    bokningsvillkor,
    dj_sidor,
    eventtypssidor,
    integritet,
    kontakt,
    om_oss,
    omradessidor,
    pris_och_boka,
    startsida,
    utrustning,
    vanliga_fragor,
)
from djpiggvar.webbplats.tillampning.bilder import bildkallor
from djpiggvar.webbplats.tillampning.sidram import ByggdSida, Sidbyggare, Sidram, senast_andrad
from djpiggvar.webbplats.tillampning.strukturerad_data import (
    LOGOTYP,
    Serviceomrade,
    Tjanst,
    Verksamhet,
    tjanst,
    verksamheten,
)


@dataclass(frozen=True)
class Sidkallor:
    """Det som sidorna behöver utöver innehållet. I `bildkatalog` ligger bildvarianterna."""

    foretag: Foretagsuppgifter
    prisregler: Prisregler
    prisreglernas_datum: date
    sprak: Sprakfil
    bas_url: str
    bildkatalog: Path


@dataclass(frozen=True)
class IfylltInnehall:
    """Sidorna, eventtyperna, områdena, frågorna, tillvalstexterna och bokningsvillkoren med
    platshållarna ifyllda, så att mallen, meta-taggarna och JSON-LD får samma text
    (contracts/innehallsmodell.md). `fakta` är `None` när avsnittet inte ska visas (FR-051).
    DJ-profilerna har inga platshållare."""

    sidor: Mapping[str, Sida]
    eventtyper: list[Eventtyp]
    omraden: list[Omrade]
    fragor: list[Fraga]
    tillvalstexter: Mapping[str, Tillvalstext]
    bokningsvillkor: Bokningsvillkor
    fakta: Fakta | None
    djar: Sequence[DjProfil]


def alla_sidor(kallor: Sidkallor, innehall: IfylltInnehall, miljo: Environment) -> list[ByggdSida]:
    sidor = innehall.sidor
    byggare = _sidbyggare(kallor, miljo, sidor["start"].bild)
    prisunderlag = omradessidor.Prisunderlag(kallor.prisregler, kallor.prisreglernas_datum)
    fragor = innehall.fragor
    return [
        _startsidan(kallor, innehall, byggare),
        *(eventtypssidor.rendera(byggare, eventtyp) for eventtyp in innehall.eventtyper),
        _pris_och_boka(kallor, innehall, byggare),
        _utrustning(kallor, innehall, byggare),
        om_oss.rendera(byggare, sidor[om_oss.SID_ID], innehall.fakta, innehall.djar),
        vanliga_fragor.rendera(
            byggare, sidor[vanliga_fragor.SID_ID], fragor, kallor.prisreglernas_datum
        ),
        kontakt.rendera(byggare, sidor[kontakt.SID_ID]),
        integritet.rendera(byggare, sidor[integritet.SID_ID]),
        bokningsvillkor.rendera(byggare, innehall.bokningsvillkor),
        *(omradessidor.rendera(byggare, o, prisunderlag, fragor) for o in innehall.omraden),
        *(dj_sidor.rendera(byggare, dj) for dj in innehall.djar),
    ]


def _sidbyggare(kallor: Sidkallor, miljo: Environment, startsidans_bild: Bild | None) -> Sidbyggare:
    """Byggaren med verksamheten, dess bild och dess serviceområde, som är områdessidornas orter
    (research R12)."""
    regler, sprak = kallor.prisregler, kallor.sprak
    verksamhet = Verksamhet(
        foretag=kallor.foretag,
        bas_url=kallor.bas_url,
        omraden=tuple(
            Serviceomrade(omrade.typ, sprak.text(f"omraden.{omrade.ort.nyckel}"))
            for omrade in omradessidor.OMRADEN.values()
        ),
        prisniva=sprak.text(
            "strukturerad_data.prisniva", pris=kronor(regler.inkl_moms(regler.grundpaket.pris))
        ),
        bild=kallor.bas_url + _verksamhetens_bild(kallor.bildkatalog, startsidans_bild),
    )
    return Sidbyggare(miljo, sprak, kallor.bas_url, verksamheten(verksamhet), kallor.bildkatalog)


def _verksamhetens_bild(bildkatalog: Path, startsidans_bild: Bild | None) -> str:
    """Sökvägen till startsidans bakgrundsbild, eller till logotypen när startsidan saknar bild."""
    if startsidans_bild is None:
        return LOGOTYP
    return bildkallor(bildkatalog, startsidans_bild.fil).src


def _startsidan(kallor: Sidkallor, innehall: IfylltInnehall, byggare: Sidbyggare) -> ByggdSida:
    """Startsidan med prisavsnittet, fakta, eventtyperna och områdena (FR-022, FR-051)."""
    delar = startsida.Startsidansdelar(
        eventtyper=innehall.eventtyper,
        omraden=innehall.omraden,
        prismodell=pris_och_boka.prismodell(kallor.prisregler, kallor.sprak),
        fakta=innehall.fakta,
        prisreglernas_datum=kallor.prisreglernas_datum,
    )
    return startsida.rendera(byggare, innehall.sidor["start"], delar)


def _tillvalsunderlag(kallor: Sidkallor, innehall: IfylltInnehall) -> pris_och_boka.Sidunderlag:
    """Underlaget för Pris och boka och Utrustning, med tillvalstexterna som sidans egna värden
    (FR-050, FR-031)."""
    beskrivningar = {
        tillval_id: pris_och_boka.Tillvalsbeskrivning(
            text.beskrivning.sv, text.uppdaterad, _foto(text.foto)
        )
        for tillval_id, text in innehall.tillvalstexter.items()
    }
    return pris_och_boka.Sidunderlag(kallor.prisregler, kallor.sprak, beskrivningar)


def _foto(bild: Bild | None) -> pris_och_boka.Foto | None:
    if bild is None:
        return None
    return pris_och_boka.Foto(bild.fil, bild.alt.sv)


def _utrustning(kallor: Sidkallor, innehall: IfylltInnehall, byggare: Sidbyggare) -> ByggdSida:
    underlag = _tillvalsunderlag(kallor, innehall)
    sida = innehall.sidor[utrustning.SID_ID]
    return utrustning.rendera(byggare, sida, underlag, kallor.prisreglernas_datum)


def _pris_och_boka(kallor: Sidkallor, innehall: IfylltInnehall, byggare: Sidbyggare) -> ByggdSida:
    """Pris och boka med texterna från språkfilen, så att API:ts svar blir likadant, och
    datumet från dokumentet `pris-och-boka`, prisreglerna (research R54 punkt 7) och
    tillvalstexterna i kalkylatorn (FR-052, T355)."""
    regler, sprak = kallor.prisregler, kallor.sprak
    dokument = innehall.sidor[pris_och_boka.SID_ID]
    underlag = _tillvalsunderlag(kallor, innehall)
    tillvalens_datum = pris_och_boka.kalkylatorns_datum(underlag)
    meta = pris_och_boka.meta(sprak)
    rubrik = sprak.text("pris_och_boka.rubrik")
    tjansten = Tjanst(
        namn=rubrik,
        tjanstetyp=sprak.text("strukturerad_data.tjanstetyp"),
        priser=tuple(pris_och_boka.priser(regler, sprak)),
    )
    ram = Sidram(
        sokvag=pris_och_boka.SOKVAG,
        titel=meta.titel,
        beskrivning=meta.beskrivning,
        rubrik=rubrik,
        uppdaterad=senast_andrad(
            dokument.uppdaterad, kallor.prisreglernas_datum, *tillvalens_datum
        ),
        objekt=(tjanst(tjansten, kallor.bas_url),),
    )
    varden = pris_och_boka.sidans_varden(underlag, pris_och_boka.Kalkylatorlage())
    return byggare.rendera(pris_och_boka.MALL, ram, **varden)
