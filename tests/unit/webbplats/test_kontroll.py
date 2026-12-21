"""Byggkontrollen för eventtyperna (data-model.md avsnitt 7, research R31).

En eventtyp som finns både i prisreglerna och i CMS-innehållet men saknar adress i
`contracts/sajt.md` ska stoppa bygget med ett svenskt fel, inte med ett `KeyError`.
"""

from datetime import date

import pytest

from djpiggvar.innehall import Eventtyp, FelIInnehall, Sektion, Text
from djpiggvar.webbplats.tillampning.kontroll import eventtyper_med_innehall

OKAND_EVENTTYP = "julbord"


def _eventtyp(eventtyp_id: str) -> Eventtyp:
    return Eventtyp(
        id=eventtyp_id,
        uppdaterad=date(2026, 12, 21),
        titel=Text("DJ till julbord | DJ Piggvar"),
        beskrivning=Text(
            "DJ till julbordet på jobbet eller hemma. Se priset direkt i kalkylatorn."
        ),
        rubrik=Text("DJ till julbord"),
        ingress=Text("Julbordet ska låta som ni vill."),
        sektioner=(Sektion(Text("Så bokar ni"), (Text("Välj eventtyp i prisräknaren."),)),),
        kort_text=Text("Musik till julbordet."),
    )


def test_bygget_stoppas_nar_en_eventtyp_saknar_adress() -> None:
    innehall = {OKAND_EVENTTYP: _eventtyp(OKAND_EVENTTYP)}

    with pytest.raises(FelIInnehall, match=OKAND_EVENTTYP):
        eventtyper_med_innehall((OKAND_EVENTTYP,), innehall)
