"""Prisregler som skiljer sig för en eventtyp (data-model §1 *Eventtypsregler*, FR-059, R51).

En eventtyp utan egna regler följer de gemensamma. Priserna är alltid de gemensamma. Klubb har
inga tillval och en egen radtext för grundpaketet, utan DJ-bänk.
"""

from collections.abc import Mapping
from dataclasses import dataclass

Krav = Mapping[str, tuple[str, ...]]
"""Varje tillvals-id i prisreglerna och de tillval som det kräver."""


@dataclass(frozen=True)
class Eventtypsregler:
    """Reglerna för en eventtyp. Ett fält som är `None` följer de gemensamma reglerna."""

    eventtyp: str
    tillval: tuple[str, ...] | None = None
    """Tillvalen som finns för eventtypen. `None` = alla, tom = inga."""
    text_id_grundpaket: str | None = None
    """Radtexten för grundpaketet i stället för den gemensamma."""
    text_id_ignorerade_tillval: str | None = None
    """Meddelandet i prisförslaget när tillval som inte finns för eventtypen har tagits bort."""

    def har_tillval(self, tillvals_id: str) -> bool:
        return self.tillval is None or tillvals_id in self.tillval

    def text_id(self) -> set[str]:
        """De text-id som reglerna använder."""
        texter = (self.text_id_grundpaket, self.text_id_ignorerade_tillval)
        return {text_id for text_id in texter if text_id is not None}


def forsta_felet(regler: Eventtypsregler, eventtyper: tuple[str, ...], krav: Krav) -> str | None:
    """Det första felet i reglerna för en eventtyp, eller `None` om de är giltiga."""
    tillval = regler.tillval or ()
    fel = [
        _okand_eventtyp(regler.eventtyp, eventtyper),
        *(_fel_i_tillval(tillvals_id, tillval, krav) for tillvals_id in tillval),
        _dubblett(tillval),
        _saknat_meddelande(regler, krav),
    ]
    forsta = next((text for text in fel if text is not None), None)
    return None if forsta is None else f"eventtypsregler.{regler.eventtyp}: {forsta}"


def _okand_eventtyp(eventtyp: str, eventtyper: tuple[str, ...]) -> str | None:
    if eventtyp in eventtyper:
        return None
    return f"eventtypen {eventtyp} finns inte i eventtyper."


def _fel_i_tillval(tillvals_id: str, tillval: tuple[str, ...], krav: Krav) -> str | None:
    """Tillvalet finns i prisreglerna, och det som det kräver finns också för eventtypen."""
    if tillvals_id not in krav:
        return f"tillval {tillvals_id} finns inte."
    saknade = [kravt for kravt in krav[tillvals_id] if kravt not in tillval]
    if saknade:
        return f"tillval {tillvals_id} kräver {saknade[0]}, som saknas i listan."
    return None


def _dubblett(tillval: tuple[str, ...]) -> str | None:
    dubbletter = sorted({tillvals_id for tillvals_id in tillval if tillval.count(tillvals_id) > 1})
    if not dubbletter:
        return None
    return f"tillval {dubbletter[0]} finns mer än en gång."


def _saknat_meddelande(regler: Eventtypsregler, krav: Krav) -> str | None:
    """Saknas något tillval för eventtypen krävs meddelandet om ignorerade tillval (US1-15)."""
    if regler.tillval is None or regler.text_id_ignorerade_tillval is not None:
        return None
    if set(regler.tillval) >= krav.keys():
        return None
    return "text_id_ignorerade_tillval krävs när tillval inte har alla tillval."
