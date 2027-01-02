"""Det som varje publicerad sida har: adress, titel, datum och strukturerad data.

`Sidbyggare` renderar en sida i sin ram, så att "Senast uppdaterad", `dateModified` i JSON-LD
och `<lastmod>` i sitemap får samma datum (FR-052), och ramen används sedan för sitemap och
`llms.txt`.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from jinja2 import Environment

from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.innehall import Bild, Fakta, Sida
from djpiggvar.webbplats.tillampning.bilder import bildkallor
from djpiggvar.webbplats.tillampning.meta import Meta
from djpiggvar.webbplats.tillampning.strukturerad_data import (
    Brodsmula,
    Objekt,
    Webbsida,
    graf,
    som_skript,
    webbsida,
)

STARTSIDAN = "/"


def senast_andrad(innehallets: date, *andra: date) -> date:
    """Datumet för en sida som också visar något utanför sidans dokument: det senaste av
    innehållets datum och de andra datumen. Det kan vara prisreglernas senaste ändring
    (research R26, R54 punkt 5) och datumen för tillvalstexterna och faktan som sidan visar
    (FR-052, T355)."""
    return max((innehallets, *andra))


def faktans_datum(fakta: Fakta | None) -> tuple[date, ...]:
    """Faktans datum när sidan visar faktan, annars inget (FR-052, T355). `fakta` är `None`
    när avsnittet inte visas (research R55)."""
    if fakta is None:
        return ()
    return (fakta.uppdaterad,)


@dataclass(frozen=True)
class Sidram:
    """En publicerad sida. `sidtyp` är schema.org-typen för sidan, `sidans_falt` typens egna
    egenskaper och `objekt` sidans egna objekt i JSON-LD, som `Service`."""

    sokvag: str
    titel: str
    beskrivning: str
    rubrik: str
    uppdaterad: date
    sidtyp: str = "WebPage"
    sidans_falt: Mapping[str, Any] = field(default_factory=dict)
    objekt: tuple[Objekt, ...] = ()

    @property
    def meta(self) -> Meta:
        return Meta(self.titel, self.beskrivning, self.sokvag)


def sidans_ram(sida: Sida, sokvag: str) -> Sidram:
    """Ramen för en sida, en eventtyp eller ett område, med texterna och datumet från
    dokumentet. Typen och objekten läggs till med `dataclasses.replace`."""
    return Sidram(
        sokvag=sokvag,
        titel=sida.titel.sv,
        beskrivning=sida.beskrivning.sv,
        rubrik=sida.rubrik.sv,
        uppdaterad=sida.uppdaterad,
    )


@dataclass(frozen=True)
class ByggdSida:
    ram: Sidram
    html: str


@dataclass(frozen=True)
class Sidbyggare:
    """Renderar sidorna med verksamheten i varje sidas JSON-LD. `bildkatalog` är katalogen med
    bildvarianterna, samma som mallarnas `bildkallor` läser."""

    miljo: Environment
    sprak: Sprakfil
    bas_url: str
    verksamheten: Objekt
    bildkatalog: Path

    def rendera(self, mall: str, ram: Sidram, **varden: object) -> ByggdSida:
        html = self.miljo.get_template(mall).render(
            meta=ram.meta,
            senast_uppdaterad=ram.uppdaterad,
            jsonld=som_skript(self._jsonld(ram)),
            **varden,
        )
        return ByggdSida(ram, html)

    def url(self, sokvag: str) -> str:
        return self.bas_url + sokvag

    def bildens_url(self, bild: Bild) -> str:
        """Hela adressen till bildens reservformat, samma fil som sidan visar i `<img>`."""
        return self.url(bildkallor(self.bildkatalog, bild.fil).src)

    def _jsonld(self, ram: Sidram) -> Objekt:
        sidan = Webbsida(
            typ=ram.sidtyp,
            namn=ram.rubrik,
            beskrivning=ram.beskrivning,
            url=self.url(ram.sokvag),
            andrad=ram.uppdaterad,
            brodsmulor=self._brodsmulor(ram),
            falt=ram.sidans_falt,
        )
        return graf([self.verksamheten, webbsida(sidan), *ram.objekt])

    def _brodsmulor(self, ram: Sidram) -> tuple[Brodsmula, ...]:
        """Start och sidan själv. Startsidan har inga brödsmulor (contracts/sajt.md)."""
        if ram.sokvag == STARTSIDAN:
            return ()
        start = Brodsmula(self.sprak.text("webbplats.namn"), self.url(STARTSIDAN))
        return (start, Brodsmula(ram.rubrik, self.url(ram.sokvag)))
