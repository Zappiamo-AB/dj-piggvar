"""Texterna i vanliga frågor i ögonblicksbilden (T335, FR-032, FR-047, research R50).

Prisuppgifter är belopp, antal timmar och andra värden som räknas fram ur prisreglerna
(FR-032). De skrivs inte som fri text i frågor och svar utan som platshållare, som bygget
fyller i från prisreglerna (research R26): ett belopp till exempel som `{pris:grundpaket}`, och
grundpaketets timmar som `{pris:timmar} timmar` (spec revision 13). Mönstret för antal timmar
träffar bara siffror och räkneord, så platshållaren följd av "timmar" godtas.
"""

import json
import re
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
FRAGOR = ROT / "tests" / "data" / "innehall" / "fraga.json"

BELOPP = re.compile(r"\d\s*kr\b", re.IGNORECASE)

# Antal timmar skrivna med siffror eller som ord, som i test_eventtyp_texter.py (R50).
# `{pris:timmar} timmar` träffas inte, eftersom platshållaren slutar med "}".
ORDTAL = (
    "två|tre|fyra|fem|sex|sju|åtta|nio|tio|elva|tolv|tretton|fjorton|femton|sexton|sjutton|"
    "arton|nitton|tjugo|tjugoett|tjugotvå|tjugotre|tjugofyra"
)
ANTAL_TIMMAR = re.compile(rf"\b(\d+|{ORDTAL})\s+timm", re.IGNORECASE)


def _texter() -> list[str]:
    """Varje fråga och varje svar i ögonblicksbilden."""
    fragor = json.loads(FRAGOR.read_text(encoding="utf-8"))
    return [d["fraga"]["sv"] for d in fragor] + [d["svar"]["sv"] for d in fragor]


@pytest.mark.parametrize(
    ("monster", "vad"),
    [(BELOPP, "belopp"), (ANTAL_TIMMAR, "antal timmar")],
    ids=["belopp", "antal_timmar"],
)
def test_fragornas_texter_har_inga_prisuppgifter_i_fri_text(monster: re.Pattern, vad: str) -> None:
    traffar = [text for text in _texter() if monster.search(text)]

    assert traffar == [], f"{vad} i fri text, använd en platshållare eller prisräknaren"
