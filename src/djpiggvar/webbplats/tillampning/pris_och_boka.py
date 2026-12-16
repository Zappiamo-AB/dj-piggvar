"""Sidan Pris och boka (contracts/sajt.md, FR-022). Samma mall för bygget och API:ts HTML-svar.

Bygget renderar sidan tom. API:t renderar den med besökarens val och prisförslaget eller felen,
när formuläret skickas utan JavaScript.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from djpiggvar.gemensamt.adaptrar.mallar import kronor
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.prissattning import Prisregler, Tillval
from djpiggvar.webbplats.tillampning.meta import Meta
from djpiggvar.webbplats.tillampning.prisvisning import Prisvisning

if TYPE_CHECKING:
    # Bara typen. Jinja2 importeras först när miljön skapas (T186, research R1).
    from jinja2 import Environment

SOKVAG = "/pris-och-boka/"
MALL = "sidor/pris-och-boka.html.j2"
KALKYLATORNS_FALT = frozenset({"eventtyp", "datum", "starttid", "timmar", "postnummer", "tillval"})
"""Fälten som har en plats i kalkylatorn och visar sina fel där."""
ALLMANT = "_"
"""Nyckeln för ett fel som inte hör till ett fält (contracts/api.openapi.yaml, Valideringsfel)."""


@dataclass(frozen=True)
class Kalkylatorlage:
    """Det besökaren har valt och svaret. Tomt när sidan byggs."""

    varden: Mapping[str, object] = field(default_factory=dict)
    forslag: Prisvisning | None = None
    fel: Mapping[str, str] = field(default_factory=dict)

    @property
    def allmant_fel(self) -> str | None:
        """Felet som inte hör till ett fält, under nyckeln `ALLMANT`. Saknas det: `None`."""
        return self.fel.get(ALLMANT)

    @property
    def ovriga_fel(self) -> tuple[str, ...]:
        """Fel i förfrågans fält, som kalkylatorn saknar. De visas i sammanfattningen tills
        formuläret för förfrågan finns (T071)."""
        har_egen_plats = KALKYLATORNS_FALT | {ALLMANT}
        return tuple(text for falt, text in self.fel.items() if falt not in har_egen_plats)


@dataclass(frozen=True)
class Tillvalsrad:
    id: str
    text: str
    pris: str
    kraver: str
    kraver_text: str | None


def text_id_for_sidan(regler: Prisregler) -> frozenset[str]:
    """Text-id som sidan behöver utöver de fasta, för valideringen (T047)."""
    zoner = {f"prismodell.zon_{zon.id}" for zon in regler.zoner}
    return frozenset(zoner | {_namn_id(tillval) for tillval in regler.tillval})


def _namn_id(tillval: Tillval) -> str:
    return f"tillvalsnamn.{tillval.id}"


def rendera(miljo: "Environment", regler: Prisregler, sprak: Sprakfil, lage: Kalkylatorlage) -> str:
    return miljo.get_template(MALL).render(
        meta=Meta(
            sprak.text("pris_och_boka.titel"), sprak.text("pris_och_boka.beskrivning"), SOKVAG
        ),
        eventtyper=regler.eventtyper,
        timmar=regler.timmar,
        tillval=[_tillvalsrad(tillval, regler, sprak) for tillval in regler.tillval],
        prismodell=_prismodell(regler, sprak),
        lage=lage,
        senast_uppdaterad=None,
    )


def _tillvalsrad(tillval: Tillval, regler: Prisregler, sprak: Sprakfil) -> Tillvalsrad:
    pris = (
        sprak.text("pris.pa_forfragan")
        if tillval.pris is None
        else "+" + kronor(regler.inkl_moms(tillval.pris))
    )
    return Tillvalsrad(
        id=tillval.id,
        text=sprak.text(_namn_id(tillval)),
        pris=pris,
        kraver=" ".join(tillval.kraver),
        kraver_text=sprak.text(tillval.kraver_text_id) if tillval.kraver else None,
    )


def _prismodell(regler: Prisregler, sprak: Sprakfil) -> dict[str, object]:
    """Prismodellen i klartext med beloppen från prisreglerna (FR-022)."""

    def pris(belopp: int | None) -> str:
        return kronor(regler.inkl_moms(belopp or 0))

    return {
        "grundpaket": sprak.text(
            "prismodell.grundpaket",
            pris=pris(regler.grundpaket.pris),
            timmar=regler.grundpaket.ingaende_timmar,
        ),
        "extra_timme": sprak.text(
            "prismodell.extra_timme",
            pris=pris(regler.timmar.pris_per_extra_timme),
            min=regler.timmar.min,
            max=regler.timmar.max,
        ),
        "moms": sprak.text("prismodell.moms", procent=regler.momssats_procent),
        "omraden": [
            sprak.text(
                f"prismodell.zon_{zon.id}", pris=pris(zon.pris), frakt=pris(zon.pris_med_utrustning)
            )
            for zon in regler.zoner
        ],
    }
