"""Platshållarna i redaktionell text (FR-032, FR-049, research R26, contracts/innehallsmodell.md).

Innehållet skriver aldrig belopp, timmar, svarstiden eller F-skatten som fri text, utan
platshållare som fylls i när sidan byggs:

- `{pris:grundpaket}`: grundpaketets pris inklusive moms
- `{pris:extra_timme}`: priset för en extra timme inklusive moms
- `{pris:timmar}`: timmarna som ingår i grundpaketet
- `{pris:tillval.<id>}`: tillvalets pris inklusive moms, eller texten `pris.pa_forfragan_i_text` när
  tillvalet saknar pris
- `{kontakt:svarstid}`: svarstiden, `kontakt.svarstid` i språkfilen
- `{foretag:f_skatt}`: meningen `foretag.f_skatt` i språkfilen med varumärket och bolagsnamnet.
  Är företaget inte godkänt för F-skatt stoppas bygget

Platshållarna får stå i frågor, svar, textfälten i sidor, eventtyper och områden och i
tillvalstexternas beskrivning. Bokningsvillkorens text fylls också i, så att ingen
platshållare publiceras som rå text. Längdgränserna gäller texten efter ifyllningen. En okänd
platshållare, också en med en okänd sort som `{pirs:grundpaket}`, eller ett tillval som inte
finns i prisreglerna, stoppar bygget. Det gör också något som liknar en platshållare och står
kvar efter ifyllningen, till exempel utan avslutande klammer, med versaler, med mellanslag eller
med punkt i stället för kolon, också med en okänd sort som `{Pirs:x}`, så att det inte
publiceras som rå text.
"""

import re
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from typing import TypedDict

from djpiggvar.foretaget import Foretagsuppgifter
from djpiggvar.gemensamt.adaptrar.mallar import kronor
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.innehall import (
    Bokningsvillkor,
    Eventtyp,
    FelIInnehall,
    Fraga,
    Omrade,
    Sektion,
    Sida,
    Text,
    Tillvalstext,
)
from djpiggvar.prissattning import Prisregler

PLATSHALLARE = re.compile(r"\{([a-z_]+):([^{}]*)\}")
"""Allt med formen `{<sort>:<namn>}`, så att en okänd sort också ger fel i stället för att stå
kvar som rå text (contracts/innehallsmodell.md)."""
FEL_FORM = re.compile(r"\{\s*(?:[a-z_]+\s*:|(?:pris|kontakt|foretag)\s*\.)[^}\s]*", re.IGNORECASE)
"""Det som liknar en platshållare och står kvar efter ifyllningen: en sort med versaler eller
mellanslag, också en okänd sort som `{Pirs:x}`, och en känd sort med punkt i stället för kolon
(T340, T342)."""
TILLVAL = "tillval."
PA_FORFRAGAN_TEXT_ID = "pris.pa_forfragan_i_text"
SVARSTID_TEXT_ID = "kontakt.svarstid"
F_SKATT_TEXT_ID = "foretag.f_skatt"
PLATSHALLARNAS_TEXTER = frozenset({PA_FORFRAGAN_TEXT_ID, SVARSTID_TEXT_ID, F_SKATT_TEXT_ID})
"""Text-id:n som platshållarna fylls i med, och som måste finnas i språkfilen."""


@dataclass(frozen=True)
class Kallor:
    """Det som platshållarna fylls i från."""

    regler: Prisregler
    sprak: Sprakfil
    foretag: Foretagsuppgifter


def fyll_i_platshallare(
    text: str, regler: Prisregler, sprak: Sprakfil, foretag: Foretagsuppgifter
) -> str:
    """Texten med varje platshållare ersatt av sitt värde."""
    return _fyll_i(text, Kallor(regler, sprak, foretag))


class Sidfalt(TypedDict):
    """Sidans textfält, som `Ifyllning` fyller i."""

    titel: Text
    beskrivning: Text
    rubrik: Text
    ingress: Text | None
    sektioner: tuple[Sektion, ...]


@dataclass(frozen=True)
class Ifyllning:
    """Fyller i platshållarna i hela dokument, så att mallen, meta-taggarna och JSON-LD får
    samma text. Längdgränserna prövas på den ifyllda texten, och blir den för lång nämner
    felet platshållarna (contracts/innehallsmodell.md)."""

    kallor: Kallor

    def sida[S: Sida](self, sida: S) -> S:
        """Sidan (eller eventtypen) med platshållarna ifyllda i sidans textfält."""
        falt = self._sidans_falt(sida)
        with _langden_efter_ifyllningen(_sidans_begransade_texter(sida)):
            return replace(sida, **falt)

    def eventtyp(self, eventtyp: Eventtyp) -> Eventtyp:
        """Eventtypen med platshållarna ifyllda i sidans textfält och i `kort_text`."""
        falt = self._sidans_falt(eventtyp)
        kort_text = self._text(eventtyp.kort_text)
        texter = (*_sidans_begransade_texter(eventtyp), eventtyp.kort_text)
        with _langden_efter_ifyllningen(texter):
            return replace(eventtyp, **falt, kort_text=kort_text)

    def omrade(self, omrade: Omrade) -> Omrade:
        """Området med platshållarna ifyllda i sidans textfält och i `lokalt`."""
        falt = self._sidans_falt(omrade)
        lokalt = None if omrade.lokalt is None else self._text(omrade.lokalt)
        with _langden_efter_ifyllningen(_sidans_begransade_texter(omrade)):
            return replace(omrade, **falt, lokalt=lokalt)

    def bokningsvillkor(self, villkor: Bokningsvillkor) -> Bokningsvillkor:
        """Bokningsvillkoren med platshållarna ifyllda i texten."""
        return replace(villkor, text=self._text(villkor.text))

    def fraga(self, fraga: Fraga) -> Fraga:
        """Frågan med platshållarna ifyllda i frågan och i svaret."""
        ifylld_fraga, svar = self._text(fraga.fraga), self._text(fraga.svar)
        with _langden_efter_ifyllningen((fraga.fraga,)):
            return replace(fraga, fraga=ifylld_fraga, svar=svar)

    def tillvalstext(self, text: Tillvalstext) -> Tillvalstext:
        """Tillvalstexten med platshållarna ifyllda i beskrivningen."""
        beskrivning = self._text(text.beskrivning)
        with _langden_efter_ifyllningen((text.beskrivning,)):
            return replace(text, beskrivning=beskrivning)

    def _sidans_falt(self, sida: Sida) -> Sidfalt:
        return {
            "titel": self._text(sida.titel),
            "beskrivning": self._text(sida.beskrivning),
            "rubrik": self._text(sida.rubrik),
            "ingress": None if sida.ingress is None else self._text(sida.ingress),
            "sektioner": tuple(self._sektion(sektion) for sektion in sida.sektioner),
        }

    def _sektion(self, sektion: Sektion) -> Sektion:
        stycken = tuple(self._text(stycke) for stycke in sektion.stycken)
        return replace(sektion, rubrik=self._text(sektion.rubrik), stycken=stycken)

    def _text(self, text: Text) -> Text:
        engelska = None if text.en is None else _fyll_i(text.en, self.kallor)
        return Text(_fyll_i(text.sv, self.kallor), engelska)


def _sidans_begransade_texter(sida: Sida) -> tuple[Text, ...]:
    """Sidans textfält som har en längdgräns."""
    ingress = () if sida.ingress is None else (sida.ingress,)
    return (sida.titel, sida.beskrivning, sida.rubrik, *ingress)


@contextmanager
def _langden_efter_ifyllningen(texter: Iterable[Text]) -> Iterator[None]:
    """Lägger platshållarna i `texter` till felet när en ifylld text bryter en längdgräns."""
    try:
        yield
    except FelIInnehall as fel:
        platshallare = ", ".join(_platshallarna_i(texter))
        raise FelIInnehall(
            f"{fel} Gränsen gäller texten efter ifyllningen av platshållarna {platshallare}."
        ) from fel


def _platshallarna_i(texter: Iterable[Text]) -> list[str]:
    return [traff.group(0) for text in texter for traff in PLATSHALLARE.finditer(text.sv)]


def _fyll_i(text: str, kallor: Kallor) -> str:
    ifylld = PLATSHALLARE.sub(lambda traff: _varde(traff.group(1), traff.group(2), kallor), text)
    _kontrollera_att_ingen_fel_form_finns_kvar(ifylld)
    return ifylld


def _kontrollera_att_ingen_fel_form_finns_kvar(ifylld: str) -> None:
    traff = FEL_FORM.search(ifylld)
    if traff is not None:
        raise FelIInnehall(
            f"Platshållaren {traff.group(0)} har fel form. "
            "Skriv den som {<sort>:<namn>}, till exempel {pris:grundpaket}."
        )


def _varde(sort: str, namn: str, kallor: Kallor) -> str:
    varden: dict[str, Callable[[str, Kallor], str]] = {
        "pris": _pris,
        "kontakt": _kontakt,
        "foretag": _foretag,
    }
    if sort not in varden:
        raise _okand(sort, namn)
    return varden[sort](namn, kallor)


def _okand(sort: str, namn: str) -> FelIInnehall:
    return FelIInnehall(f"Okänd platshållare {{{sort}:{namn}}}.")


def _pris(namn: str, kallor: Kallor) -> str:
    regler = kallor.regler
    if namn.startswith(TILLVAL):
        return _tillvalets_pris(namn.removeprefix(TILLVAL), regler, kallor.sprak)
    fasta = {
        "grundpaket": kronor(regler.inkl_moms(regler.grundpaket.pris)),
        "extra_timme": kronor(regler.inkl_moms(regler.timmar.pris_per_extra_timme)),
        "timmar": str(regler.grundpaket.ingaende_timmar),
    }
    if namn not in fasta:
        raise _okand("pris", namn)
    return fasta[namn]


def _tillvalets_pris(tillvals_id: str, regler: Prisregler, sprak: Sprakfil) -> str:
    tillval = regler.tillval_med_id(tillvals_id)
    if tillval is None:
        raise FelIInnehall(
            f"Prisplatshållaren {{pris:{TILLVAL}{tillvals_id}}} pekar på ett tillval "
            "som inte finns i prisreglerna."
        )
    if tillval.pris is None:
        return sprak.text(PA_FORFRAGAN_TEXT_ID)
    return kronor(regler.inkl_moms(tillval.pris))


def _kontakt(namn: str, kallor: Kallor) -> str:
    if namn != "svarstid":
        raise _okand("kontakt", namn)
    return kallor.sprak.text(SVARSTID_TEXT_ID)


def _foretag(namn: str, kallor: Kallor) -> str:
    if namn != "f_skatt":
        raise _okand("foretag", namn)
    if not kallor.foretag.f_skatt:
        raise FelIInnehall(
            "Platshållaren {foretag:f_skatt} används, men företaget är inte godkänt för "
            "F-skatt (f_skatt i företagsuppgifterna)."
        )
    foretag = kallor.foretag
    return kallor.sprak.text(
        F_SKATT_TEXT_ID, varumarke=foretag.varumarke, bolagsnamn=foretag.bolagsnamn
    )
