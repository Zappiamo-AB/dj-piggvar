"""Bygget läser alla dokumenttyper innan det hämtar bilderna (T413, US4-5, FR-029).

`_prova_innehallet` i `djpiggvar.ingangar.bygg` läser innehållet i förväg, så att ett innehållsfel
når felmejlet också när en bild inte går att hämta. Testet tar läsmetoderna ur porten
`InnehallsKalla`, så att en ny dokumenttyp som inte läses gör testet rött.
"""

from collections.abc import Callable
from typing import cast, get_protocol_members

import pytest

from djpiggvar.ingangar import bygg
from djpiggvar.innehall import InnehallsKalla

LASES_INTE = {"installningar"}
"""Sajten använder inte inställningarna, så ett fel där ska inte stoppa publiceringen (ägarens
beslut 2026-12-30)."""


class AntecknandeKalla:
    """En innehållskälla som bara antecknar vilka av portens metoder som anropas."""

    def __init__(self) -> None:
        self.lasta: set[str] = set()

    def __getattr__(self, metod: str) -> Callable[[], None]:
        return lambda: self.lasta.add(metod)


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_bygget_provar_alla_dokumenttyper_utom_installningarna() -> None:
    kalla = AntecknandeKalla()

    bygg._prova_innehallet(cast(InnehallsKalla, kalla))

    assert kalla.lasta == get_protocol_members(InnehallsKalla) - LASES_INTE


def test_undantaget_finns_i_porten() -> None:
    """Ett undantag för en metod som har tagits bort eller bytt namn ska också tas bort."""
    assert get_protocol_members(InnehallsKalla) >= LASES_INTE
