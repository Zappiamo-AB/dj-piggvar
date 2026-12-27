"""Blanksteg runt texten i ögonblicksbilden (T374, contracts/innehallsmodell.md, *Gemensamt*).

Blanksteg och radbrytningar först och sist i ett textfält tas bort när innehållet läses in,
oavsett källa. Längden prövas på texten utan dem, och det är den texten som publiceras. Fälten
här är de som längdprövas i `src/djpiggvar/innehall/doman/modeller.py`. `kort_presentation`
prövas redan i `tests/sajt/test_bygg_kort_presentation_blanksteg.py` (T370), och samma regel
för Sanity-källan i `tests/innehall/test_sanity_kalla.py`.
"""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.innehall import InnehallsKalla, las_ogonblicksbild

DATA = Path(__file__).resolve().parents[1] / "data" / "innehall"
RUNT = "  \n{}\n "
"""Texten med blanksteg och radbrytningar runt, som en redaktör kan klistra in."""


def _startsidan(kalla: InnehallsKalla) -> Any:
    return kalla.sidor()["start"]


def _startsidans_titel(kalla: InnehallsKalla) -> str:
    return str(_startsidan(kalla).titel.sv)


def _startsidans_beskrivning(kalla: InnehallsKalla) -> str:
    return str(_startsidan(kalla).beskrivning.sv)


def _startsidans_rubrik(kalla: InnehallsKalla) -> str:
    return str(_startsidan(kalla).rubrik.sv)


def _startsidans_ingress(kalla: InnehallsKalla) -> str:
    return str(_startsidan(kalla).ingress.sv)


def _startsidans_alternativtext(kalla: InnehallsKalla) -> str:
    return str(_startsidan(kalla).bild.alt.sv)


def _brollops_korta_text(kalla: InnehallsKalla) -> str:
    return kalla.eventtyper()["brollop"].kort_text.sv


def _topparnas_beskrivning(kalla: InnehallsKalla) -> str:
    return kalla.tillvalstexter()["toppar"].beskrivning.sv


def _forsta_fragan(kalla: InnehallsKalla) -> str:
    return kalla.fragor()[0].fraga.sv


def _djns_namn(kalla: InnehallsKalla) -> str:
    (dj,) = kalla.djar()
    return dj.namn


def _djns_forsta_genre(kalla: InnehallsKalla) -> str:
    (dj,) = kalla.djar()
    return dj.genrer[0]


FALTEN = [
    pytest.param("sida", (0, "titel", "sv"), _startsidans_titel, id="sidans_titel"),
    pytest.param("sida", (0, "beskrivning", "sv"), _startsidans_beskrivning, id="beskrivning"),
    pytest.param("sida", (0, "rubrik", "sv"), _startsidans_rubrik, id="sidans_rubrik"),
    pytest.param("sida", (0, "ingress", "sv"), _startsidans_ingress, id="sidans_ingress"),
    pytest.param("sida", (0, "bild", "alt", "sv"), _startsidans_alternativtext, id="alt"),
    pytest.param("eventtyp", (0, "kort_text", "sv"), _brollops_korta_text, id="kort_text"),
    pytest.param("tillval_text", (1, "beskrivning", "sv"), _topparnas_beskrivning, id="tillval"),
    pytest.param("fraga", (0, "fraga", "sv"), _forsta_fragan, id="fragan"),
    pytest.param("dj", (0, "namn"), _djns_namn, id="djns_namn"),
    pytest.param("dj", (0, "genrer", 0), _djns_forsta_genre, id="genre"),
]
"""Filen, sökvägen till texten i filen och fältet som källan ger det. Index 0 i `sida` är
`start`, i `eventtyp` `brollop` och index 1 i `tillval_text` `toppar`."""


def _behallaren(innehall: Any, sokvag: tuple[str | int, ...]) -> Any:
    """Det som håller den sista delen av sökvägen, till exempel språkfältet för `sv`."""
    behallare = innehall
    for del_ in sokvag[:-1]:
        behallare = behallare[del_]
    return behallare


def _med_blanksteg_runt(tmp_path: Path, filnamn: str, sokvag: tuple[str | int, ...]) -> str:
    """Kopierar ögonblicksbilden, lägger blanksteg runt texten och returnerar texten utan dem."""
    shutil.copytree(DATA, tmp_path, dirs_exist_ok=True)
    fil = tmp_path / f"{filnamn}.json"
    innehall = json.loads(fil.read_text(encoding="utf-8"))
    behallare = _behallaren(innehall, sokvag)
    texten = behallare[sokvag[-1]]
    behallare[sokvag[-1]] = RUNT.format(texten)
    fil.write_text(json.dumps(innehall, ensure_ascii=False), encoding="utf-8")
    return str(texten)


@pytest.mark.parametrize(("filnamn", "sokvag", "falt"), FALTEN)
def test_texten_publiceras_utan_blanksteg_runt(
    tmp_path: Path, filnamn: str, sokvag: tuple[str | int, ...], falt: Any
) -> None:
    texten = _med_blanksteg_runt(tmp_path, filnamn, sokvag)

    assert falt(las_ogonblicksbild(tmp_path)) == texten
