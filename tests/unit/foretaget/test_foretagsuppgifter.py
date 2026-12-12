"""Företagsuppgifter i config/foretag.toml (data-model §8, FR-044)."""

from pathlib import Path

import pytest

from djpiggvar.foretaget import FelIForetagsuppgifter, las_foretagsuppgifter

TESTFIL = Path(__file__).resolve().parents[2] / "data" / "foretag.toml"


def test_giltig_fil_ger_foretagsuppgifter() -> None:
    uppgifter = las_foretagsuppgifter(TESTFIL)
    assert uppgifter.bolagsnamn == "Exempelbolaget AB"
    assert uppgifter.varumarke == "DJ Piggvar"
    assert str(uppgifter.organisationsnummer) == "556677-8899"
    assert uppgifter.momsregistreringsnummer == "SE556677889901"
    assert uppgifter.fakturaadress is None
    assert uppgifter.personuppgiftsbitraden[0].namn == "Amazon Web Services"


def _skriv(tmp_path: Path, text: str) -> Path:
    fil = tmp_path / "foretag.toml"
    fil.write_text(text, encoding="utf-8")
    return fil


def test_obligatoriskt_falt_som_saknas_stoppar(tmp_path: Path) -> None:
    text = TESTFIL.read_text(encoding="utf-8").replace('faktura_epost = "faktura@exempel.se"\n', "")
    with pytest.raises(FelIForetagsuppgifter, match="faktura_epost"):
        las_foretagsuppgifter(_skriv(tmp_path, text))


def test_momsnummer_som_inte_stammer_med_organisationsnumret_stoppar(tmp_path: Path) -> None:
    text = TESTFIL.read_text(encoding="utf-8").replace("SE556677889901", "SE111111111101")
    with pytest.raises(FelIForetagsuppgifter, match="momsregistreringsnummer"):
        las_foretagsuppgifter(_skriv(tmp_path, text))


def test_ogiltigt_organisationsnummer_stoppar(tmp_path: Path) -> None:
    text = TESTFIL.read_text(encoding="utf-8").replace("556677-8899", "556677-8890")
    with pytest.raises(FelIForetagsuppgifter, match="organisationsnummer"):
        las_foretagsuppgifter(_skriv(tmp_path, text))


def test_fakturaadress_far_finnas(tmp_path: Path) -> None:
    text = TESTFIL.read_text(encoding="utf-8") + (
        '\n[fakturaadress]\ngata = "Box 1"\npostnummer = "581 00"\nort = "Linköping"\n'
    )
    uppgifter = las_foretagsuppgifter(_skriv(tmp_path, text))
    assert uppgifter.fakturaadress is not None
    assert uppgifter.fakturaadress.gata == "Box 1"


def test_telefon_far_saknas_tills_den_ar_beslutad(tmp_path: Path) -> None:
    text = TESTFIL.read_text(encoding="utf-8").replace('telefon = "013-00 00 00"\n', "")
    uppgifter = las_foretagsuppgifter(_skriv(tmp_path, text))
    assert uppgifter.telefon is None
    assert "telefon" in uppgifter.saknas_infor_lansering()
