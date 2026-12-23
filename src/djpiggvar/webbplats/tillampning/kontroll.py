"""Byggkontroller över flera källor (data-model.md avsnitt 7). Bygget stoppas hellre än
publicerar en sida utan innehåll, eftersom skrivningar via API:t inte valideras i Studio (R31)."""

import re
from collections.abc import Iterable, Mapping

from djpiggvar.innehall import (
    AMNEN,
    OVRIGT,
    Eventtyp,
    Fakta,
    FelIInnehall,
    Fraga,
    Kund,
    Omrade,
    Text,
    Tillvalstext,
)
from djpiggvar.webbplats.tillampning.eventtypssidor import ADRESSER
from djpiggvar.webbplats.tillampning.omradessidor import OMRADEN
from djpiggvar.webbplats.tillampning.utrustning import GRUNDPAKETET

AMNEN_I_FR047 = tuple(amne for amne in AMNEN if amne != OVRIGT)
MINSTA_ANTAL_ORD = 250
"""Så många ord egen text en områdessida minst har (research R26, contracts/innehallsmodell.md)."""
TAGG = re.compile(r"<[^>]+>")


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


def omraden_med_innehall(innehall: Mapping[str, Omrade]) -> list[Omrade]:
    """Innehållet för varje område med en områdessida, i adressernas ordning. Saknas ett
    område, eller har det under 250 ord egen text, stoppas bygget (FR-046, research R26)."""
    for omrade_id in OMRADEN:
        if omrade_id not in innehall:
            raise FelIInnehall(f"Området '{omrade_id}' saknar innehåll (dokumenttypen omrade).")
        _kontrollera_antal_ord(innehall[omrade_id])
    return [innehall[omrade_id] for omrade_id in OMRADEN]


def _kontrollera_antal_ord(omrade: Omrade) -> None:
    antal = len(" ".join(_omradets_egna_text(omrade)).split())
    if antal < MINSTA_ANTAL_ORD:
        raise FelIInnehall(
            f"Området '{omrade.id}' har {antal} ord egen text. Sidan behöver minst "
            f"{MINSTA_ANTAL_ORD} ord i ingressen, sektionerna och Lokalt."
        )


def _omradets_egna_text(omrade: Omrade) -> list[str]:
    """Ingressen, sektionernas rubriker och stycken och `lokalt` utan taggar."""
    texter: list[Text] = [omrade.ingress] if omrade.ingress else []
    for sektion in omrade.sektioner:
        texter += [sektion.rubrik, *sektion.stycken]
    if omrade.lokalt:
        texter.append(omrade.lokalt)
    return [TAGG.sub(" ", text.sv) for text in texter]


def tillvalstexter_for_alla(
    tillval_i_prisreglerna: Iterable[str], texter: Mapping[str, Tillvalstext]
) -> Mapping[str, Tillvalstext]:
    """Texterna, om grundpaketet och varje tillval i prisreglerna har en. Annars stoppas
    bygget (FR-050). Att beskrivningen finns kontrolleras redan när dokumentet läses."""
    for tillval_id in (GRUNDPAKETET, *tillval_i_prisreglerna):
        if tillval_id not in texter:
            raise FelIInnehall(f"Texten för '{tillval_id}' saknas (dokumenttypen tillval_text).")
    return texter


def fakta_att_visa(fakta: Fakta | None) -> Fakta | None:
    """Fakta med innehåll, om varje kund har gett tillstånd att visas (FR-051). Utan innehåll
    blir det `None`, och avsnittet visas inte (research R55)."""
    if fakta is None or not fakta.har_innehall():
        return None
    for kund in fakta.kunder:
        _kontrollera_tillstandet(kund)
    return fakta


def _kontrollera_tillstandet(kund: Kund) -> None:
    if not kund.tillstand:
        raise FelIInnehall(
            f"Fakta, kunden '{kund.namn}': Tillstånd måste vara sant "
            "(kunden har godkänt att logotypen visas)."
        )
