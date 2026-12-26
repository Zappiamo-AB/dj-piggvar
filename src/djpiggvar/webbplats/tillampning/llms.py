"""`llms.txt` för AI-assistenter (US3-3, constitution V, contracts/sajt.md).

Filen byggs vid varje bygge från samma språkfil och prisregler som sidorna, i formatet från
llmstxt.org: rubrik, sammanfattning, priserna inklusive moms, serviceområdet med resorna och en
länk till varje sida i sitemap. Meningarna om priserna är prismodellens på Pris och boka, så att
de står på ett ställe. DJ-sidorna står i ett eget avsnitt med kort presentation och genrer.
Avsnittet utelämnas när ingen DJ är publicerad (T372).
"""

from collections.abc import Sequence
from dataclasses import dataclass

from djpiggvar.gemensamt.adaptrar.mallar import kronor
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.innehall import DjProfil
from djpiggvar.prissattning import Prisregler, Tillval
from djpiggvar.webbplats.tillampning.dj_sidor import sokvag
from djpiggvar.webbplats.tillampning.pris_och_boka import Prismodell, prismodell
from djpiggvar.webbplats.tillampning.sidram import Sidram


@dataclass(frozen=True)
class Llmsunderlag:
    regler: Prisregler
    sprak: Sprakfil
    bas_url: str
    sidor: Sequence[Sidram]
    djar: Sequence[DjProfil] = ()


def llms_txt(underlag: Llmsunderlag) -> str:
    text = underlag.sprak.text
    modell = prismodell(underlag.regler, underlag.sprak)
    prisrubrik = text("llms.priser", procent=underlag.regler.momssats_procent)
    dj_sidorna = {sokvag(dj) for dj in underlag.djar}
    sidor = [_lank(underlag.bas_url, s) for s in underlag.sidor if s.sokvag not in dj_sidorna]
    avsnitt = [
        f"# {text('webbplats.namn')}",
        f"> {text('llms.sammanfattning')}",
        _avsnitt(prisrubrik, _priser(underlag, modell)),
        _avsnitt(text("llms.serviceomrade"), _serviceomradet(modell)),
        _avsnitt(text("llms.sidor"), sidor),
    ]
    if underlag.djar:
        avsnitt.append(_avsnitt(text("llms.djar"), [_djn(underlag, dj) for dj in underlag.djar]))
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


def _djn(underlag: Llmsunderlag, dj: DjProfil) -> str:
    """`[Namn](adress): kort presentation, genrer` (contracts/sajt.md). Utan genrer står
    bara den korta presentationen."""
    beskrivning = dj.kort_presentation.sv
    if dj.genrer:
        genrer = underlag.sprak.text("llms.genrer", genrer=", ".join(dj.genrer))
        beskrivning = f"{beskrivning} {genrer}"
    return f"[{dj.namn}]({underlag.bas_url}{sokvag(dj)}): {beskrivning}"


def _lank(bas_url: str, sida: Sidram) -> str:
    return f"[{sida.titel}]({bas_url}{sida.sokvag}): {sida.beskrivning}"
