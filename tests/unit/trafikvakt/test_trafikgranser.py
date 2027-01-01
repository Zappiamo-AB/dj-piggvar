"""Trafikvaktens gränser (US7-4 till US7-7, research R63 punkt 1).

Nivåerna läses ur `config/trafikvakt.toml`. En gräns är nådd när antalet anrop eller datamängden
är lika med eller över den, och 1 GB är 10⁹ byte.
"""

from pathlib import Path

import pytest

from djpiggvar.trafikvakt import Trafikgrans, las_trafikgranser

KONFIGURATION = Path(__file__).resolve().parents[3] / "config" / "trafikvakt.toml"
GB = 10**9

GRANS = Trafikgrans(anrop=50_000, byte=20 * GB)


def test_fr_062_nivaerna_i_konfigurationen_ar_specens() -> None:
    granser = las_trafikgranser(KONFIGURATION)

    assert granser.larm_timme == Trafikgrans(anrop=10_000, byte=2 * GB)
    assert granser.stopp_timme == Trafikgrans(anrop=50_000, byte=20 * GB)
    assert granser.stopp_dygn == Trafikgrans(anrop=300_000, byte=30 * GB)


def test_us7_gransen_ar_inte_nadd_strax_under_bada_nivaerna() -> None:
    assert not GRANS.ar_nadd(anrop=49_999, byte=20 * GB - 1)


@pytest.mark.parametrize(
    ("anrop", "byte"),
    [
        pytest.param(50_000, 0, id="precis-pa-anropen"),
        pytest.param(50_001, 0, id="over-anropen"),
        pytest.param(0, 20 * GB, id="precis-pa-datamangden"),
        pytest.param(0, 20 * GB + 1, id="over-datamangden"),
        pytest.param(50_000, 20 * GB, id="bada"),
    ],
)
def test_us7_gransen_ar_nadd_nar_anropen_eller_datamangden_ar_pa_eller_over_nivan(
    anrop: int, byte: int
) -> None:
    assert GRANS.ar_nadd(anrop=anrop, byte=byte)


@pytest.mark.parametrize(
    ("anrop", "byte"),
    [
        pytest.param(0, 20 * GB, id="0-anrop"),
        pytest.param(-1, 20 * GB, id="negativt-antal-anrop"),
        pytest.param(50_000, 0, id="0-byte"),
        pytest.param(50_000, -1, id="negativ-datamangd"),
    ],
)
def test_fr_062_en_grans_som_inte_ar_storre_an_0_gar_inte_att_skapa(anrop: int, byte: int) -> None:
    """En sådan gräns är alltid nådd, så vakten hade stängt sajten utan trafik (research R63)."""
    with pytest.raises(ValueError, match="Trafikgräns"):
        Trafikgrans(anrop=anrop, byte=byte)
