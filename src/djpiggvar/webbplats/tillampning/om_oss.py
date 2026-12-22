"""Sidan Om oss (contracts/sajt.md). DJ-listan kommer med US4 (T093)."""

from jinja2 import Environment

from djpiggvar.innehall import Sida
from djpiggvar.webbplats.tillampning.meta import Meta
from djpiggvar.webbplats.tillampning.strukturerad_data import om_oss_sida, som_skript

SID_ID = "om-oss"
SOKVAG = f"/{SID_ID}/"


def rendera(miljo: Environment, sida: Sida, bas_url: str) -> str:
    return miljo.get_template("sidor/om-oss.html.j2").render(
        meta=Meta(sida.titel.sv, sida.beskrivning.sv, SOKVAG),
        sida=sida,
        jsonld=som_skript(om_oss_sida(sida, bas_url + SOKVAG)),
        senast_uppdaterad=sida.uppdaterad,
    )
