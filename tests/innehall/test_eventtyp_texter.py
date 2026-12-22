"""Texterna på eventtypsidorna i ögonblicksbilden (T303, spec.md, kantfall om priser i fri text).

Antalet timmar i prisreglerna ska inte stå som fri text i eventtypernas texter, eftersom det
blir fel utan att något märker det när `config/prisregler.toml` ändras (FR-032). Tillvalen och
DJ-bänken får nämnas (ägarens beslut 2026-12-21, issue #18).
Texterna tilltalar läsaren med "ni" genomgående (ägarens beslut 2026-12-21, issue #18).
En eventtyp vars grundpaket är utan DJ-bänk säger inte att grundpaketet innehåller DJ-bänk
(FR-002, research R52 punkt 3).
"""

import json
import re
import tomllib
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
EVENTTYPER = ROT / "tests" / "data" / "innehall" / "eventtyp.json"
PRISREGLER = ROT / "config" / "prisregler.toml"

# Antal timmar skrivna med siffror eller som ord, följt av timme, timmar eller timmars.
ORDTAL = (
    "två|tre|fyra|fem|sex|sju|åtta|nio|tio|elva|tolv|tretton|fjorton|femton|sexton|sjutton|"
    "arton|nitton|tjugo|tjugoett|tjugotvå|tjugotre|tjugofyra"
)
ANTAL_TIMMAR = re.compile(rf"\b(\d+|{ORDTAL})\s+timm", re.IGNORECASE)

DU_FORMER = re.compile(r"\b(du|dig|din|ditt|dina)\b", re.IGNORECASE)

# "Grundpaketet innehåller" följt av en uppräkning som har DJ-bänk med, till exempel
# "Grundpaketet innehåller DJ och DJ-bänk" eller "innehåller DJ, DJ-bänk och ...".
GRUNDPAKET_MED_DJBANK = re.compile(
    r"grundpaketet innehåller (?:[\w-]+(?:, | och ))*DJ-bänk", re.IGNORECASE
)


def _dokument() -> dict[str, dict]:
    return {d["id"]: d for d in json.loads(EVENTTYPER.read_text(encoding="utf-8"))}


def _eventtyper_med_egen_grundpaketstext() -> list[str]:
    """Eventtyperna vars eventtypsregler har en egen radtext för grundpaketet (FR-060)."""
    regler = tomllib.loads(PRISREGLER.read_text(encoding="utf-8"))["eventtypsregler"]
    return [eventtyp for eventtyp, regel in regler.items() if "text_id_grundpaket" in regel]


def _texter(dokument: dict) -> list[str]:
    """Alla texter i ett eventtypsdokument som besökaren eller en sökmotor kan läsa."""
    sektioner = dokument["sektioner"]
    sektionsrubriker = [sektion["rubrik"]["sv"] for sektion in sektioner]
    stycken = [stycke["sv"] for sektion in sektioner for stycke in sektion["stycken"]]
    falt = ("titel", "beskrivning", "rubrik", "ingress", "kort_text")
    return [dokument[namn]["sv"] for namn in falt] + sektionsrubriker + stycken


@pytest.mark.parametrize("eventtyp", _dokument())
def test_eventtypens_texter_anger_inget_antal_timmar(eventtyp: str) -> None:
    """Grundpaketets timmar och högsta antal timmar står i prisreglerna, inte i texten.

    Testet stoppar varje antal timmar, inte bara dagens värden (3 och 12), eftersom en text med
    de gamla värdena annars skulle gå igenom när prisreglerna ändras.
    """
    traffar = [t for t in _texter(_dokument()[eventtyp]) if ANTAL_TIMMAR.search(t)]

    assert traffar == []


@pytest.mark.parametrize("eventtyp", _dokument())
def test_eventtypens_texter_tilltalar_lasaren_med_ni(eventtyp: str) -> None:
    """Ingen text säger du, dig, din, ditt eller dina till läsaren."""
    traffar = [t for t in _texter(_dokument()[eventtyp]) if DU_FORMER.search(t)]

    assert traffar == []


@pytest.mark.parametrize("eventtyp", _eventtyper_med_egen_grundpaketstext())
def test_eventtypens_texter_sager_inte_att_grundpaketet_innehaller_djbank(eventtyp: str) -> None:
    """Grundpaketet är utan DJ-bänk för eventtypen, så texten får inte säga motsatsen.

    Eventtypen har en egen radtext för grundpaketet i prisreglerna (FR-002, research R52
    punkt 3). Texten får nämna att eventtypen har egen DJ-bänk.
    """
    traffar = [t for t in _texter(_dokument()[eventtyp]) if GRUNDPAKET_MED_DJBANK.search(t)]

    assert traffar == []
