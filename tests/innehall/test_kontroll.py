"""Byggkontrollerna för eventtyper (US3, data-model.md avsnitt 7, innehallsmodell.md)."""

import json
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from djpiggvar.ingangar.bygg import Skripten, kor_bygget
from djpiggvar.innehall import FelIInnehall

Andring = Callable[[list[dict]], list[dict]]

ROT = Path(__file__).resolve().parents[2]
INNEHALL = ROT / "tests" / "data" / "innehall"


def _bygg_med_andrade_eventtyper(tmp_path: Path, andra: Andring) -> None:
    katalog = tmp_path / "innehall"
    shutil.copytree(INNEHALL, katalog)
    fil = katalog / "eventtyp.json"
    fil.write_text(json.dumps(andra(json.loads(fil.read_text(encoding="utf-8")))), encoding="utf-8")
    kor_bygget(
        utkatalog=tmp_path / "dist",
        innehall_katalog=katalog,
        foretag_fil=ROT / "tests" / "data" / "foretag.toml",
        skripten=Skripten(kompilera_js=False),
    )


def _utan(eventtyp_id: str) -> Andring:
    return lambda dokument: [d for d in dokument if d["id"] != eventtyp_id]


def _med_kort_text(langd: int) -> Andring:
    def andra(dokument: list[dict]) -> list[dict]:
        dokument[0]["kort_text"] = {"sv": "x" * langd}
        return dokument

    return andra


@pytest.mark.scenario("001", "us3_s4")
@pytest.mark.parametrize(
    "eventtyp_id", ["brollop", "foretagsfest", "fodelsedag", "student", "klubb", "privatfest"]
)
def test_us3_s4_bygget_stoppas_nar_en_eventtyp_saknas_i_innehallet(
    eventtyp_id: str, tmp_path: Path
) -> None:
    with pytest.raises(FelIInnehall, match=eventtyp_id):
        _bygg_med_andrade_eventtyper(tmp_path, _utan(eventtyp_id))


@pytest.mark.scenario("001", "us3_s4")
def test_us3_s4_bygget_stoppas_nar_kort_text_ar_over_160_tecken(tmp_path: Path) -> None:
    with pytest.raises(FelIInnehall, match="Kort text"):
        _bygg_med_andrade_eventtyper(tmp_path, _med_kort_text(161))


@pytest.mark.scenario("001", "us3_s4")
def test_us3_s4_bygget_godtar_kort_text_pa_160_tecken(tmp_path: Path) -> None:
    _bygg_med_andrade_eventtyper(tmp_path, _med_kort_text(160))
