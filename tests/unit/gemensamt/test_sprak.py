"""Språkfiler med systemtexter (FR-024)."""

from pathlib import Path

import pytest

from djpiggvar.gemensamt.adaptrar.sprak import OkantTextId, Sprakfil


@pytest.fixture
def sprak(tmp_path: Path) -> Sprakfil:
    (tmp_path / "ui.toml").write_text(
        '[sidfot]\ndrivs_av = "DJ Piggvar drivs av {bolag}"\n[fel]\nallmant = "Något gick fel."\n',
        encoding="utf-8",
    )
    return Sprakfil.las(tmp_path / "ui.toml")


def test_text_hamtas_med_punktnotation(sprak: Sprakfil) -> None:
    assert sprak.text("fel.allmant") == "Något gick fel."


def test_platshallare_fylls_i(sprak: Sprakfil) -> None:
    assert sprak.text("sidfot.drivs_av", bolag="Zappiamo AB") == "DJ Piggvar drivs av Zappiamo AB"


def test_okant_id_ger_fel(sprak: Sprakfil) -> None:
    with pytest.raises(OkantTextId, match=r"fel\.saknas"):
        sprak.text("fel.saknas")


def test_projektets_sprakfil_gar_att_lasa() -> None:
    fil = Path(__file__).resolve().parents[3] / "content" / "sv" / "ui.toml"
    assert Sprakfil.las(fil).text("sidfot.drivs_av", bolag="X")
