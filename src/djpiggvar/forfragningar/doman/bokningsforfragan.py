"""Aggregatet Bokningsforfragan (T066, data-model §5 och §5a, research R27).

En förfrågan skapas bara via fabriken `Bokningsforfragan.ta_emot`, som kontrollerar
invarianterna i data-model §5a. Invarianter som alltid gäller, även när en sparad förfrågan
läses tillbaka, kontrolleras också när objektet skapas.
"""

from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from typing import TYPE_CHECKING, Literal
from zoneinfo import ZoneInfo

from djpiggvar.forfragningar.doman.handelser import ForfraganMottagen
from djpiggvar.forfragningar.doman.referens import Referens
from djpiggvar.forfragningar.doman.varden import (
    Eventuppgifter,
    Faktureringsuppgifter,
    Forfragningsuppgifter,
    Kontaktuppgifter,
)

if TYPE_CHECKING:
    # Bara för typkontrollen. Domänen importerar inte Prissättning när koden körs.
    from djpiggvar.prissattning import Prisforfragan, Prisforslag

Mejlstatus = Literal["vantar", "skickat", "misslyckat", "over_taket"]
"""`over_taket`: taket för bekräftelser per dygn var nått, och mejlet skickas aldrig (FR-059)."""

STOCKHOLM = ZoneInfo("Europe/Stockholm")


class OgiltigBokningsforfragan(ValueError):
    """Förfrågan bryter mot en invariant i data-model §5a och går inte att skapa."""


def raderingstid(eventdatum: date) -> int:
    """Eventdatum plus 12 månader, kl. 00:00 i Stockholm, i epoch-sekunder (FR-019).

    Den 29 februari blir den 28 februari året efter.
    """
    if eventdatum.month == 2 and eventdatum.day == 29:
        aret_efter = date(eventdatum.year + 1, 2, 28)
    else:
        aret_efter = eventdatum.replace(year=eventdatum.year + 1)
    return int(datetime.combine(aret_efter, time(0, 0), tzinfo=STOCKHOLM).timestamp())


def _kontrollera(villkor: bool, beskrivning: str) -> None:
    if not villkor:
        raise OgiltigBokningsforfragan(beskrivning)


@dataclass(frozen=True)
class OmraknatPris:
    """Priset som servern räknade om vid inskicket, och förfrågan det räknades för (FR-014)."""

    prisforfragan: "Prisforfragan"
    prisforslag: "Prisforslag"
    gallande_prisversion: str


@dataclass(frozen=True)
class Bokningsforfragan:
    """En förfrågan med kontakt, event, eventuell fakturering och ett omräknat prisförslag."""

    referens: Referens
    skapad: datetime
    kontakt: Kontaktuppgifter
    fakturering: Faktureringsuppgifter | None
    event: Eventuppgifter
    prisforslag: "Prisforslag"
    mejl_dj: Mejlstatus
    mejl_besokare: Mejlstatus
    forsok: int
    radera_efter: int

    def __post_init__(self) -> None:
        _kontrollera(self.skapad.utcoffset() == timedelta(0), "skapad ska vara en tidpunkt i UTC")
        _kontrollera(
            (self.kontakt.kundtyp == "foretag") == (self.fakturering is not None),
            "fakturering ska finnas för företag och bara för företag (invariant 1)",
        )
        _kontrollera(
            self.radera_efter == raderingstid(self.event.datum),
            "radera_efter ska vara eventdatum plus 12 månader (invariant 4)",
        )

    @classmethod
    def ta_emot(
        cls,
        *,
        referens: Referens,
        skapad: datetime,
        uppgifter: Forfragningsuppgifter,
        pris: OmraknatPris,
    ) -> tuple["Bokningsforfragan", ForfraganMottagen]:
        """Tar emot en ny förfrågan. Ger förfrågan och händelsen att den har tagits emot."""
        _kontrollera(uppgifter.samtycke, "samtycke krävs (invariant 3, FR-013)")
        _kontrollera(
            pris.prisforslag.prisversion == pris.gallande_prisversion,
            "prisförslaget ska vara räknat med gällande prisversion (invariant 2)",
        )
        _kontrollera(
            uppgifter.event.galler_samma_event_som(pris.prisforfragan),
            "eventet ska vara det som priset räknades för (invariant 6)",
        )
        forfragan = cls(
            referens=referens,
            skapad=skapad,
            kontakt=uppgifter.kontakt,
            fakturering=uppgifter.fakturering,
            event=uppgifter.event,
            prisforslag=pris.prisforslag,
            mejl_dj="vantar",
            mejl_besokare="vantar",
            forsok=0,
            radera_efter=raderingstid(uppgifter.event.datum),
        )
        return forfragan, ForfraganMottagen(referens=referens, tidpunkt=skapad)

    def utan_bekraftelse(self) -> "Bokningsforfragan":
        """Samma förfrågan, men besökaren får ingen bekräftelse via mejl, eftersom taket för
        bekräftelser per dygn var nått när den togs emot (invariant 5, FR-059)."""
        return replace(self, mejl_besokare="over_taket")
