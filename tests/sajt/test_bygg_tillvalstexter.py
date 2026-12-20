"""Bygget stoppas när ett tillval i prisreglerna saknar text (FR-050, innehallsmodell.md)."""

import json
import shutil
from pathlib import Path

import pytest

from djpiggvar.ingangar.bygg import Skripten, kor_bygget
from djpiggvar.innehall import FelIInnehall

ROT = Path(__file__).resolve().parents[2]
INNEHALL = ROT / "tests" / "data" / "innehall"


def _bygg_utan_text_for(tillval_id: str, tmp_path: Path) -> None:
    katalog = tmp_path / "innehall"
    shutil.copytree(INNEHALL, katalog)
    fil = katalog / "tillval_text.json"
    texter = json.loads(fil.read_text(encoding="utf-8"))
    fil.write_text(
        json.dumps([text for text in texter if text["tillval_id"] != tillval_id]),
        encoding="utf-8",
    )
    kor_bygget(
        utkatalog=tmp_path / "dist",
        innehall_katalog=katalog,
        foretag_fil=ROT / "tests" / "data" / "foretag.toml",
        skripten=Skripten(kompilera_js=False),
    )


@pytest.mark.scenario("001", "us1_s12")
def test_us1_s12_bygget_stoppas_nar_rokmaskinen_saknar_text(tmp_path: Path) -> None:
    with pytest.raises(FelIInnehall, match="rokmaskin"):
        _bygg_utan_text_for("rokmaskin", tmp_path)


@pytest.mark.scenario("001", "us1_s12")
def test_us1_s12_bygget_stoppas_nar_ett_tillval_med_pris_saknar_text(tmp_path: Path) -> None:
    with pytest.raises(FelIInnehall, match="toppar"):
        _bygg_utan_text_for("toppar", tmp_path)
