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

Platshållarna får stå i frågor, svar och i textfälten i sidor och eventtyper. En okänd
platshållare, eller ett tillval som inte finns i prisreglerna, stoppar bygget. Det gör också
något som liknar en platshållare och står kvar efter ifyllningen, till exempel utan avslutande
klammer, med versaler, med mellanslag eller med punkt i stället för kolon, så att det inte
publiceras som rå text.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, replace

from djpiggvar.foretaget import Foretagsuppgifter
from djpiggvar.gemensamt.adaptrar.mallar import kronor
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.innehall import Eventtyp, FelIInnehall, Fraga, Sektion, Sida, Text
from djpiggvar.prissattning import Prisregler

PLATSHALLARE = re.compile(r"\{(pris|kontakt|foretag):([^{}]*)\}")
FEL_FORM = re.compile(r"\{\s*(?:pris|kontakt|foretag)\s*[:.][^}\s]*", re.IGNORECASE)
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


@dataclass(frozen=True)
class Ifyllning:
    """Fyller i platshållarna i hela dokument, så att mallen, meta-taggarna och JSON-LD får
    samma text."""

    kallor: Kallor

    def sida[S: Sida](self, sida: S) -> S:
        """Sidan (eller eventtypen) med platshållarna ifyllda i sidans textfält."""
        return replace(
            sida,
            titel=self._text(sida.titel),
            beskrivning=self._text(sida.beskrivning),
            rubrik=self._text(sida.rubrik),
            ingress=None if sida.ingress is None else self._text(sida.ingress),
            sektioner=tuple(self._sektion(sektion) for sektion in sida.sektioner),
        )

    def eventtyp(self, eventtyp: Eventtyp) -> Eventtyp:
        """Eventtypen med platshållarna ifyllda i sidans textfält och i `kort_text`."""
        return replace(self.sida(eventtyp), kort_text=self._text(eventtyp.kort_text))

    def fraga(self, fraga: Fraga) -> Fraga:
        """Frågan med platshållarna ifyllda i frågan och i svaret."""
        return replace(fraga, fraga=self._text(fraga.fraga), svar=self._text(fraga.svar))

    def _sektion(self, sektion: Sektion) -> Sektion:
        stycken = tuple(self._text(stycke) for stycke in sektion.stycken)
        return Sektion(self._text(sektion.rubrik), stycken)

    def _text(self, text: Text) -> Text:
        engelska = None if text.en is None else _fyll_i(text.en, self.kallor)
        return Text(_fyll_i(text.sv, self.kallor), engelska)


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
