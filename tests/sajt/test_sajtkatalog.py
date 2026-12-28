"""Sajttesterna prövar den redan byggda katalogen i `SAJT_DIST` när variabeln är satt, och
annars en egen katalog från ögonblicksbilden (FR-029, T114, `sajtkatalog.py`). Företagsuppgifterna
läses ur samma fil som bygget använde (ägarens beslut 2026-12-27)."""

from pathlib import Path

import pytest
from sajtkatalog import (
    BYGGETS_FORETAG,
    FORETAG_VARIABEL,
    MILJOVARIABEL,
    TESTDATANS_FORETAG,
    byggd_katalog,
    foretagets_fil,
)


@pytest.mark.parametrize("miljo", [{}, {MILJOVARIABEL: ""}], ids=["saknas", "tom"])
def test_utan_sajt_dist_byggs_en_egen_katalog(miljo: dict[str, str]) -> None:
    assert byggd_katalog(miljo) is None


def test_sajt_dist_pekar_ut_den_byggda_katalogen(tmp_path: Path) -> None:
    assert byggd_katalog({MILJOVARIABEL: str(tmp_path)}) == tmp_path.resolve()


def test_en_relativ_sajt_dist_raknas_fran_arbetskatalogen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "dist").mkdir()
    monkeypatch.chdir(tmp_path)

    assert byggd_katalog({MILJOVARIABEL: "dist"}) == (tmp_path / "dist").resolve()


def test_en_sajt_dist_som_inte_finns_ger_fel(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        byggd_katalog({MILJOVARIABEL: str(tmp_path / "saknas")})


@pytest.mark.parametrize(
    ("miljo", "fil"),
    [
        ({}, TESTDATANS_FORETAG),
        ({MILJOVARIABEL: "dist"}, BYGGETS_FORETAG),
        ({MILJOVARIABEL: "dist", FORETAG_VARIABEL: str(TESTDATANS_FORETAG)}, TESTDATANS_FORETAG),
        ({FORETAG_VARIABEL: str(BYGGETS_FORETAG)}, BYGGETS_FORETAG),
    ],
    ids=["egen_katalog", "sajt_dist", "sajt_dist_med_vald_fil", "egen_katalog_med_vald_fil"],
)
def test_foretagsuppgifterna_lases_ur_samma_fil_som_bygget(
    miljo: dict[str, str], fil: Path
) -> None:
    assert foretagets_fil(miljo) == fil
