"""Förfrågningars värdeobjekt (T064, data-model §5, ordlistan).

Reglerna för varje fält finns här, en gång. HTTP-adaptern använder samma gränser och samma
kontroll av e-post, så att besökaren får fel per fält (US2-5). Ett värdeobjekt som bryter mot
reglerna går inte att skapa (design by contract, research R28).

Eventtyp, datum, starttid, timmar, postnummer och tillval kontrolleras av Prissättning, som
räknar priset för just de uppgifterna.
"""

import re
from dataclasses import dataclass
from datetime import date, time
from typing import TYPE_CHECKING, Literal

from djpiggvar.gemensamt.doman.organisationsnummer import Organisationsnummer

if TYPE_CHECKING:
    # Bara för typkontrollen. Domänen importerar inte Prissättning när koden körs.
    from djpiggvar.prissattning import Prisforfragan

Kundtyp = Literal["privat", "foretag"]
KUNDTYPER: tuple[Kundtyp, ...] = ("privat", "foretag")

NAMN_MAX = 100
EPOST_MAX = 254
TELEFON_MONSTER = r"^[0-9 +\(\)\-]{7,20}$"
FORETAGSNAMN_MAX = 100
FAKTURAADRESS_MAX = 300
FAKTURAREFERENS_MAX = 100
ADRESS_MAX = 200
ANTAL_GASTER_MIN = 1
ANTAL_GASTER_MAX = 2000
FRITEXT_MAX = 2000

_EPOST = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


class OgiltigUppgift(ValueError):
    """Ett fält har ett värde som bryter mot reglerna i data-model §5."""

    def __init__(self, falt: str) -> None:
        super().__init__(f"Fältet {falt} har ett ogiltigt värde.")
        self.falt = falt


def ar_giltig_epost(text: str) -> bool:
    """En adress med ett @, något före och en punkt efter, utan blanksteg och högst 254 tecken."""
    return len(text) <= EPOST_MAX and _EPOST.fullmatch(text) is not None


def normalisera_epost(epost: str) -> str:
    """E-postadressen utan blanksteg runt om och med gemener, så att samma adress räknas lika."""
    return epost.strip().lower()


def _kontrollera_text(falt: str, varde: str, max_langd: int) -> None:
    """Obligatorisk text: inte tom och inte längre än gränsen."""
    if not varde.strip() or len(varde) > max_langd:
        raise OgiltigUppgift(falt)


def _kontrollera_valfri_text(falt: str, varde: str | None, max_langd: int) -> None:
    """Valfri text: saknas (None) eller följer samma regel som obligatorisk text."""
    if varde is not None:
        _kontrollera_text(falt, varde, max_langd)


def _kontrollera(falt: str, villkor: bool) -> None:
    if not villkor:
        raise OgiltigUppgift(falt)


@dataclass(frozen=True)
class Kontaktuppgifter:
    """Namn, e-post, telefon och kundtyp."""

    namn: str
    epost: str
    telefon: str
    kundtyp: Kundtyp

    def __post_init__(self) -> None:
        _kontrollera_text("namn", self.namn, NAMN_MAX)
        _kontrollera("epost", ar_giltig_epost(self.epost))
        _kontrollera("telefon", re.fullmatch(TELEFON_MONSTER, self.telefon) is not None)
        _kontrollera("kundtyp", self.kundtyp in KUNDTYPER)


@dataclass(frozen=True)
class Faktureringsuppgifter:
    """Uppgifterna för fakturan. Finns bara när kundtypen är företag (FR-045)."""

    foretagsnamn: str
    organisationsnummer: Organisationsnummer
    fakturaadress: str
    fakturareferens: str | None
    faktura_epost: str | None

    def __post_init__(self) -> None:
        _kontrollera_text("foretagsnamn", self.foretagsnamn, FORETAGSNAMN_MAX)
        _kontrollera_text("fakturaadress", self.fakturaadress, FAKTURAADRESS_MAX)
        _kontrollera_valfri_text("fakturareferens", self.fakturareferens, FAKTURAREFERENS_MAX)
        if self.faktura_epost is not None:
            _kontrollera("faktura_epost", ar_giltig_epost(self.faktura_epost))


@dataclass(frozen=True)
class Eventuppgifter:
    """Eventet som priset räknades för, och var det är, hur många som kommer och fritexten."""

    eventtyp: str
    datum: date
    starttid: time
    timmar: int
    postnummer: str
    tillval: frozenset[str]
    adress: str
    antal_gaster: int | None
    fritext: str | None

    def __post_init__(self) -> None:
        _kontrollera_text("adress", self.adress, ADRESS_MAX)
        if self.antal_gaster is not None:
            _kontrollera("antal_gaster", ANTAL_GASTER_MIN <= self.antal_gaster <= ANTAL_GASTER_MAX)
        _kontrollera_valfri_text("fritext", self.fritext, FRITEXT_MAX)

    @classmethod
    def fran_prisforfragan(
        cls,
        forfragan: "Prisforfragan",
        *,
        adress: str,
        antal_gaster: int | None,
        fritext: str | None,
    ) -> "Eventuppgifter":
        """Eventuppgifter med samma eventtyp, datum, tid, timmar, postnummer och tillval."""
        return cls(
            eventtyp=forfragan.eventtyp,
            datum=forfragan.datum,
            starttid=forfragan.starttid,
            timmar=forfragan.timmar,
            postnummer=forfragan.postnummer,
            tillval=forfragan.tillval,
            adress=adress,
            antal_gaster=antal_gaster,
            fritext=fritext,
        )

    def galler_samma_event_som(self, forfragan: "Prisforfragan") -> bool:
        """Sant om prisförfrågan har samma uppgifter som eventet (data-model §5a, invariant 6)."""
        return self == Eventuppgifter.fran_prisforfragan(
            forfragan, adress=self.adress, antal_gaster=self.antal_gaster, fritext=self.fritext
        )


@dataclass(frozen=True)
class Forfragningsuppgifter:
    """Det besökaren fyllde i: kontakt, fakturering för företag, eventet och samtycket."""

    kontakt: Kontaktuppgifter
    fakturering: Faktureringsuppgifter | None
    event: Eventuppgifter
    samtycke: bool
