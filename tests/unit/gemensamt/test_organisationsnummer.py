"""Värdeobjektet Organisationsnummer (data-model §8, ordlistan)."""

import pytest

from djpiggvar.gemensamt.doman.organisationsnummer import (
    FelKontrollsiffra,
    OgiltigtOrganisationsnummer,
    Organisationsnummer,
)


@pytest.mark.parametrize("text", ["556677-8899", "5566778899", " 556677-8899 "])
def test_giltigt_nummer_normaliseras_med_bindestreck(text: str) -> None:
    assert str(Organisationsnummer.fran_text(text)) == "556677-8899"


@pytest.mark.parametrize(
    "text",
    [
        "556677-8890",  # fel kontrollsiffra
        "55667788",  # för kort
        "556677-88999",  # för långt
        "55667A-8899",  # bokstav
        "",
    ],
)
def test_ogiltigt_nummer_underkanns(text: str) -> None:
    with pytest.raises(OgiltigtOrganisationsnummer):
        Organisationsnummer.fran_text(text)


def test_momsregistreringsnummer_foljer_av_organisationsnumret() -> None:
    nummer = Organisationsnummer.fran_text("556677-8899")
    assert nummer.momsregistreringsnummer() == "SE556677889901"


def test_ett_ogiltigt_objekt_gar_inte_att_skapa_direkt() -> None:
    with pytest.raises(OgiltigtOrganisationsnummer):
        Organisationsnummer("556677-8890")


def test_fel_kontrollsiffra_skiljs_fran_fel_format() -> None:
    """T250: servern ger olika feltexter, så att kontrollsiffran går att skilja ut."""
    with pytest.raises(FelKontrollsiffra):
        Organisationsnummer.fran_text("556677-8890")
    with pytest.raises(OgiltigtOrganisationsnummer) as fangat:
        Organisationsnummer.fran_text("55667788")
    assert not isinstance(fangat.value, FelKontrollsiffra)
