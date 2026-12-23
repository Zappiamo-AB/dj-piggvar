"""Sidan Bokningsvillkor (FR-048, contracts/sajt.md): texten från CMS:et och datumet villkoren
gäller från. Rubriken och meta-texterna är systemtexter, eftersom dokumentet bara har texten."""

from djpiggvar.innehall import Bokningsvillkor
from djpiggvar.webbplats.tillampning.sidram import ByggdSida, Sidbyggare, Sidram

SOKVAG = "/bokningsvillkor/"


def rendera(byggare: Sidbyggare, villkor: Bokningsvillkor) -> ByggdSida:
    text = byggare.sprak.text
    ram = Sidram(
        sokvag=SOKVAG,
        titel=text("bokningsvillkor.titel"),
        beskrivning=text("bokningsvillkor.beskrivning"),
        rubrik=text("bokningsvillkor.rubrik"),
        uppdaterad=villkor.uppdaterad,
    )
    return byggare.rendera("sidor/bokningsvillkor.html.j2", ram, villkor=villkor)
