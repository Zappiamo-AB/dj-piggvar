"""Statusövergångarna för ett mejlutskick (T075, data-model §5, tillståndet för ett mejlutskick).

`vantar` går till `skickat` eller `misslyckat`. De två sista är slutliga, så ett mejl som
redan är skickat kan aldrig skickas igen.
"""

import pytest

from djpiggvar.utskick.doman.mejlutskick import (
    MAX_FORSOK,
    Mejlutskick,
    OgiltigStatusovergang,
    ar_sista_forsoket,
)


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_ett_nytt_mejlutskick_vantar() -> None:
    utskick = Mejlutskick(mottagare="dj", status="vantar")

    assert utskick.vantar


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_vantar_blir_skickat() -> None:
    assert Mejlutskick("dj", "vantar").skickat() == Mejlutskick("dj", "skickat")


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_vantar_blir_misslyckat() -> None:
    assert Mejlutskick("besokare", "vantar").misslyckat() == Mejlutskick("besokare", "misslyckat")


@pytest.mark.parametrize("slutlig", ["skickat", "misslyckat"])
@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_skickat_och_misslyckat_ar_slutliga(slutlig: str) -> None:
    utskick = Mejlutskick("dj", slutlig)  # type: ignore[arg-type]

    assert not utskick.vantar
    with pytest.raises(OgiltigStatusovergang):
        utskick.skickat()
    with pytest.raises(OgiltigStatusovergang):
        utskick.misslyckat()


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_sista_forsoket_ar_det_tionde() -> None:
    assert MAX_FORSOK == 10
    assert not ar_sista_forsoket(forsok_hittills=MAX_FORSOK - 2)
    assert ar_sista_forsoket(forsok_hittills=MAX_FORSOK - 1)
