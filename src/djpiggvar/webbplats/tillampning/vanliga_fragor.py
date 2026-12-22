"""Sidan Vanliga frågor (US3-7, FR-047, contracts/sajt.md). Svaren får priserna ifyllda från
prisreglerna (FR-032), och sidan har `FAQPage` (research R12)."""

from dataclasses import dataclass

from jinja2 import Environment

from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.innehall import Fraga, Sida
from djpiggvar.prissattning import Prisregler
from djpiggvar.webbplats.tillampning.meta import Meta
from djpiggvar.webbplats.tillampning.platshallare import fyll_i_priser
from djpiggvar.webbplats.tillampning.strukturerad_data import FragaOchSvar, faq_sida, som_skript

SID_ID = "vanliga-fragor"
SOKVAG = f"/{SID_ID}/"


@dataclass(frozen=True)
class Sidunderlag:
    sida: Sida
    fragor: tuple[Fraga, ...]
    regler: Prisregler
    sprak: Sprakfil


def rendera(miljo: Environment, underlag: Sidunderlag, bas_url: str) -> str:
    sida = underlag.sida
    fragor = [_besvarad(fraga, underlag) for fraga in underlag.fragor]
    return miljo.get_template("sidor/vanliga-fragor.html.j2").render(
        meta=Meta(sida.titel.sv, sida.beskrivning.sv, SOKVAG),
        sida=sida,
        fragor=fragor,
        jsonld=som_skript(faq_sida(fragor, bas_url + SOKVAG)),
        senast_uppdaterad=sida.uppdaterad,
    )


def _besvarad(fraga: Fraga, underlag: Sidunderlag) -> FragaOchSvar:
    svar = fyll_i_priser(fraga.svar.sv, underlag.regler, underlag.sprak)
    return FragaOchSvar(fraga.fraga.sv, svar)
