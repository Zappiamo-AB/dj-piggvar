"""Röktester som bara gäller teststeget (research R29): sökmotorer stängs ute (T148) och en
bokningsförfrågan tas emot (T251)."""

import json
import re
import uuid
from datetime import date, timedelta

from sajt import Sajt


def test_testmiljon_skickar_noindex(testsajt: Sajt) -> None:
    assert testsajt.hamta("/").huvuden["X-Robots-Tag"] == "noindex"


def test_testmiljons_robots_txt_stanger_ute_alla(testsajt: Sajt) -> None:
    svar = testsajt.hamta("/robots.txt")
    assert svar.status == 200
    assert svar.text.splitlines() == ["User-agent: *", "Disallow: /"]


def test_t251_en_bokningsforfragan_tas_emot_med_ett_referensnummer(testsajt: Sajt) -> None:
    """Mejlkedjan prövas av larmet `KonInteTom` och av T081, inte av det här testet (R29).
    Adressen har en etikett per körning, så att spamskyddet (3 per e-post och dygn, FR-056)
    inte stoppar nästa körning. SES-simulatorn tar emot alla etiketter."""
    svar = testsajt.skicka_json(
        "/api/forfragan",
        {
            "eventtyp": "privatfest",
            "datum": (date.today() + timedelta(days=60)).isoformat(),
            "starttid": "20:00",
            "timmar": 3,
            "postnummer": "582 22",
            "tillval": [],
            "namn": "Röktest",
            "epost": f"success+{uuid.uuid4().hex[:12]}@simulator.amazonses.com",
            "telefon": "070-000 00 00",
            "kundtyp": "privat",
            "adress": "Storgatan 1, Linköping",
            "samtycke": True,
        },
    )
    assert svar.status == 201, svar.text
    assert re.fullmatch(r"DP-[0-9A-HJKMNP-TV-Z]{6}", json.loads(svar.text)["referens"])
