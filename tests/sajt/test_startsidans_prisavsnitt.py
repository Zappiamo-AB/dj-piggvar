"""Startsidans prisavsnitt (T345, FR-022, contracts/innehallsmodell.md, `sida`).

Prisavsnittet har samma form som prismodellen på Pris och boka (test_pris_och_boka.py): en
`<section>` med `aria-labelledby="prismodell"`. Klubbens villkor är texten från första gången
ordet klubb står i avsnittet (test_prismodell_klubb.py). Beloppen är specens: grundpaket 4 000 kr
(US1-1), en extra timme 1 000 kr (US1-15), resa i Östergötland 1 250 kr (US1-3), frakt till
Göteborgsregionen 2 500 kr (US1-5) och klubbens resa 625 kr (US1-15).
"""

import re

import pytest
from sajtkatalog import som_text

SERVICEOMRADET = ["Linköping", "Östergötland", "Göteborgsregionen", "Övriga Sverige"]
"""Serviceområdet i FR-022."""
ALLMANNA_BELOPP = ["4 000 kr", "1 000 kr", "1 250 kr", "2 500 kr"]


def _startsidans_prisavsnitt(html_sidor: dict[str, str]) -> str:
    start = html_sidor["index.html"]
    traff = re.search(r'<section[^>]*aria-labelledby="prismodell".*?</section>', start, re.DOTALL)
    assert traff, "startsidan saknar prisavsnittet"
    return som_text(traff.group(0))


def _klubbens_start(prisavsnitt: str) -> int:
    traff = re.search(r"(?i)klubb", prisavsnitt)
    assert traff, "prisavsnittet nämner inte klubb"
    return traff.start()


@pytest.mark.parametrize("ort", SERVICEOMRADET)
def test_fr_022_startsidans_prisavsnitt_beskriver_serviceomradet(
    ort: str, html_sidor: dict[str, str]
) -> None:
    assert ort in _startsidans_prisavsnitt(html_sidor)


@pytest.mark.parametrize("belopp", ALLMANNA_BELOPP)
def test_fr_022_startsidans_prisavsnitt_visar_prismodellens_belopp(
    belopp: str, html_sidor: dict[str, str]
) -> None:
    prisavsnitt = _startsidans_prisavsnitt(html_sidor)

    assert belopp in prisavsnitt[: _klubbens_start(prisavsnitt)]


def test_fr_022_startsidans_prisavsnitt_beskriver_klubbens_villkor(
    html_sidor: dict[str, str],
) -> None:
    """Klubbens grundpaket är DJ och 4 timmar för 4 000 kr, utan tillval, och resan till
    övriga Östergötland och Göteborgsregionen kostar 625 kr (FR-060, US1-14, US1-15)."""
    prisavsnitt = _startsidans_prisavsnitt(html_sidor)
    klubbens_del = prisavsnitt[_klubbens_start(prisavsnitt) :]

    assert "4 000 kr" in klubbens_del
    assert re.search(r"\b4 timmar", klubbens_del)
    assert re.search(r"(?i)inga tillval", klubbens_del)
    assert "625 kr" in klubbens_del
