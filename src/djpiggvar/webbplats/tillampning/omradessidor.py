"""Områdessidorna (FR-046, research R26, contracts/sajt.md).

Varje område har en fast adress och en kommun i koden. Kommunen avgör zonen i prisreglerna,
så att resekostnaden och prisexemplet räknas som kalkylatorn räknar dem: grundpaketet och
4 timmar, plus resa, med de allmänna reglerna (inte klubbens, research R54 punkt 8). Sidan har en
`Service` med området och prisexemplet (research R12). Priserna kommer från prisreglerna, så
sidan dateras också med prisreglernas datum.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, time

from djpiggvar.innehall import Fraga, Omrade
from djpiggvar.prissattning import (
    Kommunkoppling,
    Prisforfragan,
    Prisforslag,
    Prisregler,
    berakna_prisforslag,
)
from djpiggvar.webbplats.tillampning.pris_och_boka import Kalkylatorlage
from djpiggvar.webbplats.tillampning.prisvisning import prisvisning
from djpiggvar.webbplats.tillampning.sidram import (
    ByggdSida,
    Sidbyggare,
    senast_andrad,
    sidans_ram,
)
from djpiggvar.webbplats.tillampning.strukturerad_data import (
    Objekt,
    Pris,
    Serviceomrade,
    Tjanst,
    tjanst,
)


@dataclass(frozen=True)
class Ort:
    """En ort som resan räknas till: nyckeln till ortens namn under `omraden` i språkfilen och
    en kommun i orten (SCB:s kod). Kommunen avgör zonen i prisreglerna."""

    nyckel: str
    kommunkod: str


@dataclass(frozen=True)
class Omradesadress:
    """Områdets adress, orten som resan och prisexemplet räknas till och schema.org-typen för
    området.

    `undantag` är en ort inom området där resan kostar något annat, som Linköping i
    Östergötland. Resekostnaden och prisexemplet gäller då resten av området ("övriga
    Östergötland"), och sidan säger vad resan till undantaget kostar.
    """

    adress: str
    ort: Ort
    typ: str
    undantag: Ort | None = None


OMRADEN = {
    "linkoping-och-ostergotland": Omradesadress(
        "/dj-linkoping-och-ostergotland/",
        Ort("ostergotland", "0583"),
        "AdministrativeArea",
        undantag=Ort("linkoping", "0580"),
    ),
    "goteborgsregionen": Omradesadress(
        "/dj-goteborg/", Ort("goteborgsregionen", "1480"), "AdministrativeArea"
    ),
}
"""Områdenas id i CMS:et (contracts/innehallsmodell.md, research R54 punkt 10). Östergötland
räknas med Motala, Linköping med Linköpings kommun och Göteborgsregionen med Göteborg."""
PRISEXEMPLETS_TIMMAR = 4
EXEMPLETS_POSTNUMMER = "00000"
"""Ett påhittat postnummer som bara finns i prisexemplets kommunkoppling."""
EXEMPLETS_DATUM = date(2000, 1, 1)
"""Datumet och starttiden påverkar inte priset (FR-006)."""
EXEMPLETS_STARTTID = time(20, 0)


@dataclass(frozen=True)
class Prisunderlag:
    regler: Prisregler
    prisreglernas_datum: date


@dataclass(frozen=True)
class Resekostnad:
    """Resan till området, och resan med frakt av utrustning när den kostar något annat."""

    resa: int
    med_utrustning: int | None


@dataclass(frozen=True)
class Undantag:
    """En ort inom området där resan kostar något annat, med sitt namn och sin resa."""

    ort: str
    resekostnad: Resekostnad


def prisexempel(regler: Prisregler, ort: Ort, tillval: frozenset[str] = frozenset()) -> Prisforslag:
    """Prisförslaget för grundpaketet och 4 timmar i orten, som kalkylatorn räknar det."""
    kommuner = Kommunkoppling({EXEMPLETS_POSTNUMMER: ort.kommunkod})
    forfragan = Prisforfragan(
        eventtyp=_eventtyp_med_allmanna_regler(regler),
        datum=EXEMPLETS_DATUM,
        starttid=EXEMPLETS_STARTTID,
        timmar=PRISEXEMPLETS_TIMMAR,
        postnummer=EXEMPLETS_POSTNUMMER,
        tillval=tillval,
    )
    return berakna_prisforslag(regler, kommuner, forfragan)


def resekostnad(regler: Prisregler, ort: Ort) -> Resekostnad:
    resa = _resans_belopp(prisexempel(regler, ort))
    med_utrustning = _resans_belopp(prisexempel(regler, ort, _fraktande_tillval(regler)))
    return Resekostnad(resa, None if med_utrustning == resa else med_utrustning)


def rendera(
    byggare: Sidbyggare, omrade: Omrade, underlag: Prisunderlag, fragor: Sequence[Fraga]
) -> ByggdSida:
    adress = OMRADEN[omrade.id]
    resans_ort = _resans_ort(byggare, adress)
    forslag = prisexempel(underlag.regler, adress.ort)
    ram = replace(
        sidans_ram(omrade, adress.adress),
        uppdaterad=senast_andrad(omrade.uppdaterad, underlag.prisreglernas_datum),
        objekt=(_tjansten(byggare, omrade, resans_ort, forslag),),
    )
    return byggare.rendera(
        "sidor/omrade.html.j2",
        ram,
        sida=omrade,
        ort=ortens_namn(byggare, adress.ort),
        resans_ort=resans_ort,
        timmar=PRISEXEMPLETS_TIMMAR,
        resekostnad=resekostnad(underlag.regler, adress.ort),
        undantag=_undantaget(byggare, underlag.regler, adress.undantag),
        lage=Kalkylatorlage(forslag=prisvisning(forslag, underlag.regler, byggare.sprak)),
        fragor=[fraga for fraga in fragor if omrade.id in fraga.omraden],
    )


def ortens_namn(byggare: Sidbyggare, ort: Ort) -> str:
    return byggare.sprak.text(f"omraden.{ort.nyckel}")


def _resans_ort(byggare: Sidbyggare, adress: Omradesadress) -> str:
    """Orten som resekostnaden och prisexemplet gäller: områdets ort, eller "övriga" orten när
    ett undantag inom den har en annan resa."""
    ort = ortens_namn(byggare, adress.ort)
    if adress.undantag is None:
        return ort
    return byggare.sprak.text("omrade.ovriga", ort=ort)


def _undantaget(byggare: Sidbyggare, regler: Prisregler, undantag: Ort | None) -> Undantag | None:
    if undantag is None:
        return None
    return Undantag(ortens_namn(byggare, undantag), resekostnad(regler, undantag))


def _tjansten(byggare: Sidbyggare, omrade: Omrade, resans_ort: str, forslag: Prisforslag) -> Objekt:
    """`Service` med området och prisexemplet inklusive moms (research R26, T095). Priset
    gäller orten som resan räknas till."""
    text = byggare.sprak.text
    adress = OMRADEN[omrade.id]
    namn = text("omrade.prisexempel_namn", timmar=PRISEXEMPLETS_TIMMAR, ort=resans_ort)
    uppgifter = Tjanst(
        namn=omrade.rubrik.sv,
        tjanstetyp=text("strukturerad_data.tjanstetyp"),
        priser=(Pris(namn, forslag.summa_inkl_moms),),
        omrade=Serviceomrade(adress.typ, ortens_namn(byggare, adress.ort)),
    )
    return tjanst(uppgifter, byggare.bas_url)


def _eventtyp_med_allmanna_regler(regler: Prisregler) -> str:
    egna = {egna.eventtyp for egna in regler.eventtypregler}
    return next(eventtyp for eventtyp in regler.eventtyper if eventtyp not in egna)


def _fraktande_tillval(regler: Prisregler) -> frozenset[str]:
    """Ett tillval med pris som utlöser frakt, så att resan med utrustning kan räknas."""
    fraktande = (t.id for t in regler.tillval if t.utloser_frakt and t.pris is not None)
    return frozenset(list(fraktande)[:1])


def _resans_belopp(forslag: Prisforslag) -> int:
    """Resans belopp inklusive moms. Utan resarad (Linköping) kostar resan inget."""
    return sum(rad.belopp_inkl_moms or 0 for rad in forslag.rader if rad.typ == "resa")
