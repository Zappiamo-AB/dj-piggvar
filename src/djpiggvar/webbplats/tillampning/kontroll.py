"""Byggkontroller över flera källor (data-model.md avsnitt 7). Bygget stoppas hellre än
publicerar en sida utan innehåll, eftersom skrivningar via API:t inte valideras i Studio (R31)."""

from collections.abc import Mapping

from djpiggvar.innehall import AMNEN, OVRIGT, Eventtyp, FelIInnehall, Fraga
from djpiggvar.webbplats.tillampning.eventtypssidor import ADRESSER

AMNEN_I_FR047 = tuple(amne for amne in AMNEN if amne != OVRIGT)


def eventtyper_med_innehall(
    eventtyper_i_prisreglerna: tuple[str, ...], innehall: Mapping[str, Eventtyp]
) -> list[Eventtyp]:
    """Innehållet för varje eventtyp i prisreglerna, i prisreglernas ordning. Saknas
    innehållet eller adressen stoppas bygget. Längden på `kort_text` kontrolleras redan när
    dokumentet läses."""
    for eventtyp_id in eventtyper_i_prisreglerna:
        _kontrollera_innehall(eventtyp_id, innehall)
        _kontrollera_adress(eventtyp_id)
    return [innehall[eventtyp_id] for eventtyp_id in eventtyper_i_prisreglerna]


def _kontrollera_innehall(eventtyp_id: str, innehall: Mapping[str, Eventtyp]) -> None:
    if eventtyp_id not in innehall:
        raise FelIInnehall(f"Eventtypen '{eventtyp_id}' saknar innehåll (dokumenttypen eventtyp).")


def _kontrollera_adress(eventtyp_id: str) -> None:
    if eventtyp_id not in ADRESSER:
        raise FelIInnehall(f"Eventtypen '{eventtyp_id}' saknar adress (contracts/sajt.md).")


def fragor_med_alla_amnen(fragor: tuple[Fraga, ...]) -> tuple[Fraga, ...]:
    """Frågorna, om varje ämne i FR-047 har minst en publicerad fråga. Annars stoppas bygget
    (research R26). Ämnet `ovrigt` behöver ingen fråga."""
    besvarade = {fraga.amne for fraga in fragor}
    for amne in AMNEN_I_FR047:
        if amne not in besvarade:
            raise FelIInnehall(
                f"Ämnet '{amne}' i FR-047 saknar en publicerad fråga (dokumenttypen fraga)."
            )
    return fragor
