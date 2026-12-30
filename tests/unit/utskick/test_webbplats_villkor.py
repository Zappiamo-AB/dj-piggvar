"""Läsningen av `/bokningsvillkor.json` från webbplatsen (T244, contracts/sajt.md)."""

from datetime import date

import pytest

from djpiggvar.ingangar.sokvagar import BAS_URL
from djpiggvar.utskick.adaptrar.webbplats_villkor import WebbplatsVillkor
from djpiggvar.utskick.tillampning.portar import VillkorEjLasbart


class _Hamtare:
    """Ersätter nätverket: svarar med en fast kropp eller ett fel och minns adressen."""

    def __init__(self, kropp: bytes = b"", fel: Exception | None = None) -> None:
        self._kropp = kropp
        self._fel = fel
        self.adresser: list[str] = []

    def __call__(self, adress: str) -> bytes:
        self.adresser.append(adress)
        if self._fel is not None:
            raise self._fel
        return self._kropp


def test_fr_048_datumet_lases_fran_webbplatsens_json() -> None:
    hamtare = _Hamtare(b'{"galler_fran": "2026-11-02"}')

    assert WebbplatsVillkor(BAS_URL, hamtare).galler_fran() == date(2026, 11, 2)
    assert hamtare.adresser == [f"{BAS_URL}/bokningsvillkor.json"]


@pytest.mark.parametrize(
    "hamtare",
    [
        _Hamtare(fel=OSError("ingen kontakt")),
        _Hamtare(b"inte json"),
        _Hamtare(b'{"annat": "2026-11-02"}'),
        _Hamtare(b'{"galler_fran": "i morgon"}'),
        _Hamtare(b"[]"),
    ],
    ids=["nätverksfel", "inte-json", "saknat-fält", "ogiltigt-datum", "fel-form"],
)
def test_fr_048_ett_villkorsdatum_som_inte_gar_att_lasa_ger_villkor_ej_lasbart(
    hamtare: _Hamtare,
) -> None:
    with pytest.raises(VillkorEjLasbart):
        WebbplatsVillkor(BAS_URL, hamtare).galler_fran()
