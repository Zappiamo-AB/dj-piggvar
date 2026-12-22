"""Prisplatshållarna i svaren på vanliga frågor (FR-032, FR-047, research R26, T089, T336).

Platshållarna fylls i med belopp inklusive moms från prisreglerna. Beloppen nedan är specens
(US1-1 och US1-2: grundpaket 4 000 kr, toppar 1 250 kr, baslåda 625 kr; US1-15: 1 extra timme
1 000 kr), inte uträknade med samma formel som koden.
"""

from pathlib import Path

import pytest

from djpiggvar.innehall import FelIInnehall
from djpiggvar.prissattning import Prisregler, las_prisregler
from djpiggvar.webbplats.tillampning import platshallare as platshallarna

ROT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def regler() -> Prisregler:
    return las_prisregler(ROT / "config" / "prisregler.toml")


@pytest.mark.parametrize(
    ("platshallare", "belopp"),
    [
        ("{pris:grundpaket}", "4 000 kr"),
        ("{pris:extra_timme}", "1 000 kr"),
        ("{pris:tillval.toppar}", "1 250 kr"),
        ("{pris:tillval.baslada}", "625 kr"),
    ],
)
def test_platshallaren_blir_beloppet_inklusive_moms(
    regler: Prisregler, platshallare: str, belopp: str
) -> None:
    assert (
        platshallarna.fyll_i_priser(f"Det kostar {platshallare}.", regler)
        == f"Det kostar {belopp}."
    )


def test_flera_platshallare_i_samma_svar_fylls_i(regler: Prisregler) -> None:
    text = "Grundpaketet kostar {pris:grundpaket} och en extra timme {pris:extra_timme}."

    assert platshallarna.fyll_i_priser(text, regler) == (
        "Grundpaketet kostar 4 000 kr och en extra timme 1 000 kr."
    )


def test_text_utan_platshallare_ar_oforandrad(regler: Prisregler) -> None:
    text = "Vi spelar det ni vill höra {och mer}."

    assert platshallarna.fyll_i_priser(text, regler) == text


@pytest.mark.parametrize(
    "okand",
    ["{pris:okant}", "{pris:tillval.finns_inte}", "{pris:}", "{pris:grundpaket.extra}"],
)
def test_okand_platshallare_stoppar_bygget(regler: Prisregler, okand: str) -> None:
    with pytest.raises(FelIInnehall, match=okand.replace("{", r"\{").replace("}", r"\}")):
        platshallarna.fyll_i_priser(f"Det kostar {okand}.", regler)
