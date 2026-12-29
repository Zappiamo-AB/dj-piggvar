"""Platshållarna i ögonblicksbilden och ifyllningen i `platshallarna.py` (T411)."""

from platshallarna import (
    F_SKATTENS_PLATSHALLARE,
    SVARSTIDENS_PLATSHALLARE,
    antal_i_texten,
    ifylld,
)
from sajtkatalog import las_ogonblicksbilden


def test_platshallarna_fylls_i_med_specens_varden() -> None:
    text = "{pris:timmar} timmar för {pris:grundpaket}, svar inom {kontakt:svarstid}"

    assert ifylld(text) == "3 timmar för 4 000 kr, svar inom 1–3 dagar"


def test_bara_svenska_texter_raknas() -> None:
    """Engelska visas inte på sajten än (FR-024)."""
    text = {"sv": SVARSTIDENS_PLATSHALLARE, "en": SVARSTIDENS_PLATSHALLARE}

    assert antal_i_texten(SVARSTIDENS_PLATSHALLARE, [{"stycken": [text]}]) == 1


def test_ogonblicksbilden_provar_platshallarna_pa_sidorna() -> None:
    """Annars hoppas testerna av värdena i test_us3_sidor.py över i `make check`.
    F-skatten står en gång på Om oss."""
    om_oss = next(sida for sida in las_ogonblicksbilden("sida") if sida["id"] == "om-oss")
    eventtyper = las_ogonblicksbilden("eventtyp")

    antal = {
        "eventtyper": [antal_i_texten(SVARSTIDENS_PLATSHALLARE, d) for d in eventtyper],
        "om_oss": antal_i_texten(F_SKATTENS_PLATSHALLARE, om_oss),
        "fragor": antal_i_texten(F_SKATTENS_PLATSHALLARE, las_ogonblicksbilden("fraga")),
    }

    assert antal == {"eventtyper": [1] * 6, "om_oss": 1, "fragor": 1}
