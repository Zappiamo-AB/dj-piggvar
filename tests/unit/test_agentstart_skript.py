"""Skrivningen i `scripts/agentstart.py`, som körs utanför sandlådan (T210, research R34, *En
egen katalog per session, och starten skriver aldrig där en session kan skriva*).

Starten skriver bara nya filer. Finns något redan på platsen, också en länk som pekar på en
av ägarens filer eller på ingenting, vägrar den, utan att skriva genom länken.
Hela starten prövas i `test_agentstart.py`.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import agentstart as skript

TEXTEN = "[user]\n\tname = dj-piggvar-agent[bot]\n"
AGARENS_TEXT = "ägarens egen fil\n"


def test_en_ny_fil_skrivs_med_texten(tmp_path: Path) -> None:
    filen = tmp_path / "gitconfig"

    skript.skriv_ny_fil(filen, TEXTEN)

    assert filen.read_text(encoding="utf-8") == TEXTEN


def test_en_lank_dar_filen_ska_skrivas_stoppar_utan_att_skriva_i_malet(tmp_path: Path) -> None:
    """Granskningen av #69: en länk som starten skrev över ändrade en av ägarens filer."""
    agarens = tmp_path / "agarens.gitconfig"
    agarens.write_text(AGARENS_TEXT, encoding="utf-8")
    filen = tmp_path / "gitconfig"
    filen.symlink_to(agarens)

    with pytest.raises(skript.Startfel):
        skript.skriv_ny_fil(filen, TEXTEN)

    assert agarens.read_text(encoding="utf-8") == AGARENS_TEXT


def test_en_lank_till_ingenting_dar_filen_ska_skrivas_stoppar_utan_att_skapa_malet(
    tmp_path: Path,
) -> None:
    malet = tmp_path / "finns-inte"
    filen = tmp_path / "gitconfig"
    filen.symlink_to(malet)

    with pytest.raises(skript.Startfel):
        skript.skriv_ny_fil(filen, TEXTEN)

    assert not malet.exists()


def test_en_fil_som_redan_finns_skrivs_inte_over(tmp_path: Path) -> None:
    filen = tmp_path / "gitconfig"
    filen.write_text(AGARENS_TEXT, encoding="utf-8")

    with pytest.raises(skript.Startfel):
        skript.skriv_ny_fil(filen, TEXTEN)

    assert filen.read_text(encoding="utf-8") == AGARENS_TEXT
