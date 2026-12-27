"""Sajttesterna prövar den redan byggda katalogen i `SAJT_DIST` när variabeln är satt, och
annars en egen katalog från ögonblicksbilden (FR-029, T114, `sajtkatalog.py`)."""

from pathlib import Path

import pytest
from sajtkatalog import MILJOVARIABEL, byggd_katalog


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
