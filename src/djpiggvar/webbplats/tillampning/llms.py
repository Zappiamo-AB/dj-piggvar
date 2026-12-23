"""`llms.txt` för AI-assistenter (US3-3, constitution V, contracts/sajt.md).

Filen byggs vid varje bygge från samma språkfil och prisregler som sidorna, i formatet från
llmstxt.org: rubrik, sammanfattning, priserna inklusive moms, serviceområdet med resorna och en
länk till varje sida i sitemap. Meningarna om priserna är prismodellens på Pris och boka, så att
de står på ett ställe. DJ:arna kommer med US4.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from djpiggvar.gemensamt.adaptrar.mallar import kronor
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.prissattning import Prisregler, Tillval
from djpiggvar.webbplats.tillampning.pris_och_boka import Prismodell, prismodell
from djpiggvar.webbplats.tillampning.sidram import Sidram


@dataclass(frozen=True)
class Llmsunderlag:
    regler: Prisregler
    sprak: Sprakfil
    bas_url: str
    sidor: Sequence[Sidram]


def llms_txt(underlag: Llmsunderlag) -> str:
    text = underlag.sprak.text
    modell = prismodell(underlag.regler, underlag.sprak)
    prisrubrik = text("llms.priser", procent=underlag.regler.momssats_procent)
    sidor = [_lank(underlag.bas_url, sida) for sida in underlag.sidor]
    avsnitt = [
        f"# {text('webbplats.namn')}",
        f"> {text('llms.sammanfattning')}",
        _avsnitt(prisrubrik, _priser(underlag, modell)),
        _avsnitt(text("llms.serviceomrade"), _serviceomradet(modell)),
        _avsnitt(text("llms.sidor"), sidor),
    ]
    return "\n\n".join(avsnitt) + "\n"


def _avsnitt(rubrik: str, rader: Sequence[str]) -> str:
    return "\n".join([f"## {rubrik}", *(f"- {rad}" for rad in rader)])


def _priser(underlag: Llmsunderlag, modell: Prismodell) -> list[str]:
    tillval = [_tillvalet(tillval, underlag) for tillval in underlag.regler.tillval]
    egna = [villkor.grundpaket for villkor in modell.eventtyper]
    return [modell.grundpaket, modell.extra_timme, *tillval, *egna]


def _tillvalet(tillval: Tillval, underlag: Llmsunderlag) -> str:
    """Tillvalets namn och pris inklusive moms, eller "Pris på förfrågan"."""
    regler, sprak = underlag.regler, underlag.sprak
    if tillval.pris is None:
        pris = sprak.text("pris.pa_forfragan")
    else:
        pris = kronor(regler.inkl_moms(tillval.pris))
    return sprak.text("llms.tillval", namn=sprak.text(f"tillvalsnamn.{tillval.id}"), pris=pris)


def _serviceomradet(modell: Prismodell) -> list[str]:
    egna = [" ".join([villkor.omraden, *villkor.zoner]) for villkor in modell.eventtyper]
    return [*modell.omraden, *egna]


def _lank(bas_url: str, sida: Sidram) -> str:
    return f"[{sida.titel}]({bas_url}{sida.sokvag}): {sida.beskrivning}"
