"""Byggkontroller över flera källor (data-model.md avsnitt 7). Bygget stoppas hellre än
publicerar en sida utan innehåll, eftersom skrivningar via API:t inte valideras i Studio (R31)."""

from collections.abc import Mapping

from djpiggvar.innehall import Eventtyp, FelIInnehall


def eventtyper_med_innehall(
    eventtyper_i_prisreglerna: tuple[str, ...], innehall: Mapping[str, Eventtyp]
) -> list[Eventtyp]:
    """Innehållet för varje eventtyp i prisreglerna, i prisreglernas ordning. Saknas ett
    stoppas bygget. Längden på `kort_text` kontrolleras redan när dokumentet läses."""
    for eventtyp_id in eventtyper_i_prisreglerna:
        if eventtyp_id not in innehall:
            raise FelIInnehall(
                f"Eventtypen '{eventtyp_id}' saknar innehåll (dokumenttypen eventtyp)."
            )
    return [innehall[eventtyp_id] for eventtyp_id in eventtyper_i_prisreglerna]
