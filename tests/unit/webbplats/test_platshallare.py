"""Prisplatshållarna i svaren på vanliga frågor (FR-032, FR-047, research R26, T089, T336).

Platshållarna fylls i med belopp inklusive moms från prisreglerna. Beloppen nedan är specens
(US1-1 och US1-2: grundpaket 4 000 kr, toppar 1 250 kr, baslåda 625 kr; US1-15: 1 extra timme
1 000 kr), inte uträknade med samma formel som koden. `{pris:timmar}` är grundpaketets 3 timmar
(FR-002). Ett tillval utan pris ger texten `pris.pa_forfragan_i_text` i `content/sv/ui.toml`,
med liten bokstav eftersom den står mitt i en mening (spec revision 13,
contracts/innehallsmodell.md).
"""

import re
from pathlib import Path

import pytest

from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.innehall import FelIInnehall
from djpiggvar.prissattning import Prisregler, las_prisregler
from djpiggvar.webbplats.tillampning import platshallare as platshallarna

ROT = Path(__file__).resolve().parents[3]
PA_FORFRAGAN = "pris på förfrågan"
"""Texten `pris.pa_forfragan_i_text` i content/sv/ui.toml (contracts/innehallsmodell.md)."""


@pytest.fixture(scope="module")
def regler() -> Prisregler:
    return las_prisregler(ROT / "config" / "prisregler.toml")


@pytest.fixture(scope="module")
def sprak() -> Sprakfil:
    return Sprakfil.las(ROT / "content" / "sv" / "ui.toml")


def _fyll_i(text: str, regler: Prisregler, sprak: Sprakfil) -> str:
    return platshallarna.fyll_i_priser(text, regler, sprak)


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
    regler: Prisregler, sprak: Sprakfil, platshallare: str, belopp: str
) -> None:
    assert _fyll_i(f"Det kostar {platshallare}.", regler, sprak) == f"Det kostar {belopp}."


def test_platshallaren_for_timmar_blir_grundpaketets_timmar(
    regler: Prisregler, sprak: Sprakfil
) -> None:
    text = "Grundpaketet har {pris:timmar} timmars spelning."

    assert _fyll_i(text, regler, sprak) == "Grundpaketet har 3 timmars spelning."


@pytest.mark.parametrize("tillval", ["rokmaskin", "silent_disco"])
def test_tillval_utan_pris_blir_pris_pa_forfragan(
    regler: Prisregler, sprak: Sprakfil, tillval: str
) -> None:
    text = f"Pris: {{pris:tillval.{tillval}}}."

    assert _fyll_i(text, regler, sprak) == f"Pris: {PA_FORFRAGAN}."


def test_flera_platshallare_i_samma_svar_fylls_i(regler: Prisregler, sprak: Sprakfil) -> None:
    text = "Grundpaketet kostar {pris:grundpaket} och en extra timme {pris:extra_timme}."

    assert _fyll_i(text, regler, sprak) == (
        "Grundpaketet kostar 4 000 kr och en extra timme 1 000 kr."
    )


def test_text_utan_platshallare_ar_oforandrad(regler: Prisregler, sprak: Sprakfil) -> None:
    text = "Vi spelar det ni vill höra {och mer}."

    assert _fyll_i(text, regler, sprak) == text


@pytest.mark.parametrize(
    "okand",
    ["{pris:okant}", "{pris:}", "{pris:grundpaket.extra}", "{pris:timmar.extra}"],
)
def test_okand_platshallare_stoppar_bygget(regler: Prisregler, sprak: Sprakfil, okand: str) -> None:
    with pytest.raises(FelIInnehall, match=okand.replace("{", r"\{").replace("}", r"\}")):
        _fyll_i(f"Det kostar {okand}.", regler, sprak)


@pytest.mark.parametrize("tillval", ["finns_inte", "julgran"])
def test_tillval_som_inte_finns_i_prisreglerna_stoppar_bygget(
    regler: Prisregler, sprak: Sprakfil, tillval: str
) -> None:
    with pytest.raises(FelIInnehall, match=rf"\{{pris:tillval\.{tillval}\}}"):
        _fyll_i(f"Det kostar {{pris:tillval.{tillval}}}.", regler, sprak)


@pytest.mark.parametrize(
    "fel_form",
    [
        "{pris:grundpaket",
        "{Pris:grundpaket}",
        "{PRIS:grundpaket}",
        "{ pris:grundpaket}",
    ],
)
def test_platshallare_med_fel_form_stoppar_bygget(
    regler: Prisregler, sprak: Sprakfil, fel_form: str
) -> None:
    """En platshållare utan avslutande klammer, med versaler eller med mellanslag efter
    klammern är okänd och ger fel, i stället för att publiceras som rå text
    (contracts/innehallsmodell.md, avsnittet `fraga`)."""
    with pytest.raises(FelIInnehall, match=re.escape(fel_form.removesuffix("}"))):
        _fyll_i(f"Det kostar {fel_form}.", regler, sprak)
