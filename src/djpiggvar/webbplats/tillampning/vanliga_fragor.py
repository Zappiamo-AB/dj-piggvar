"""Sidan Vanliga frågor (US3-7, FR-047, contracts/sajt.md). Frågorna kommer med
platshållarna redan ifyllda (FR-032, `platshallare.py`), och sidan har `FAQPage` (research R12)."""

from collections.abc import Sequence

from jinja2 import Environment

from djpiggvar.innehall import Fraga, Sida
from djpiggvar.webbplats.tillampning.meta import Meta
from djpiggvar.webbplats.tillampning.strukturerad_data import FragaOchSvar, faq_sida, som_skript

SID_ID = "vanliga-fragor"
SOKVAG = f"/{SID_ID}/"


def rendera(miljo: Environment, sida: Sida, fragor: Sequence[Fraga], bas_url: str) -> str:
    besvarade = [FragaOchSvar(fraga.fraga.sv, fraga.svar.sv) for fraga in fragor]
    return miljo.get_template("sidor/vanliga-fragor.html.j2").render(
        meta=Meta(sida.titel.sv, sida.beskrivning.sv, SOKVAG),
        sida=sida,
        fragor=besvarade,
        jsonld=som_skript(faq_sida(besvarade, bas_url + SOKVAG)),
        senast_uppdaterad=sida.uppdaterad,
    )
