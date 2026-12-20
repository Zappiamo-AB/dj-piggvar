"""Strömposterna från DynamoDB Streams blir händelsen ForfraganMottagen (T076, research R27).

Strömmen skickar bara en `INSERT` av en förfrågan (filtret i T077), men adaptern kontrollerar
det också, eftersom filtret ligger i infrastrukturen och inte går att testa här.
"""

from datetime import UTC, datetime
from typing import Any

import pytest

from djpiggvar.forfragningar import ForfraganMottagen, Referens
from djpiggvar.utskick.adaptrar.dynamodb_strom import handelser_fran_strom


def _post(handelse: str = "INSERT", pk: str = "FORFRAGAN#DP-7K3M9Q") -> dict[str, Any]:
    return {
        "eventName": handelse,
        "dynamodb": {
            "Keys": {"pk": {"S": pk}},
            "NewImage": {"pk": {"S": pk}, "skapad": {"S": "2027-03-01T12:30:00+00:00"}},
        },
    }


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_en_insert_av_en_forfragan_blir_forfragan_mottagen() -> None:
    handelser = handelser_fran_strom({"Records": [_post()]})

    assert handelser == [
        ForfraganMottagen(
            referens=Referens("DP-7K3M9Q"), tidpunkt=datetime(2027, 3, 1, 12, 30, tzinfo=UTC)
        )
    ]


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_andra_handelser_an_insert_ger_ingen_handelse() -> None:
    poster = [_post("MODIFY"), _post("REMOVE")]

    assert handelser_fran_strom({"Records": poster}) == []


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_andra_poster_an_forfragningar_ger_ingen_handelse() -> None:
    poster = [_post(pk="DUBBLETT#" + "a" * 64), _post(pk="GRANS#ip_timme#abc#2027-03-01T12")]

    assert handelser_fran_strom({"Records": poster}) == []


@pytest.mark.scenario("001", "us2_s6")
def test_us2_s6_flera_poster_ger_en_handelse_var_i_ordning() -> None:
    handelser = handelser_fran_strom(
        {"Records": [_post(pk="FORFRAGAN#DP-AAAAAA"), _post(pk="FORFRAGAN#DP-BBBBBB")]}
    )

    assert [h.referens.varde for h in handelser] == ["DP-AAAAAA", "DP-BBBBBB"]
