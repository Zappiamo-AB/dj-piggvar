"""Platshållarna i redaktionell text (FR-032, FR-047, FR-049, research R26, T089, T336, T339,
T340).

Platshållarna fylls i med belopp inklusive moms från prisreglerna. Beloppen nedan är specens
(US1-1 och US1-2: grundpaket 4 000 kr, toppar 1 250 kr, baslåda 625 kr; US1-15: 1 extra timme
1 000 kr), inte uträknade med samma formel som koden. `{pris:timmar}` är grundpaketets 3 timmar
(FR-002). Ett tillval utan pris ger texten `pris.pa_forfragan_i_text` i `content/sv/ui.toml`,
med liten bokstav eftersom den står mitt i en mening (spec revision 13,
contracts/innehallsmodell.md).

`{kontakt:svarstid}` ger svarstiden från `kontakt.svarstid` i `content/sv/ui.toml`, "1–3 dagar"
(FR-049: "oftast inom 1–3 dagar"). `{foretag:f_skatt}` ger meningen "DJ Piggvar drivs av
Zappiamo AB, som är godkänt för F-skatt." med varumärket och bolagsnamnet från
företagsuppgifterna (ägarens beslut 2026-12-22), och ger fel när `f_skatt` är falskt (T339).
Alla tre sorterna har formen `{<sort>:<namn>}`, och något som liknar en platshållare men står
kvar efter ifyllningen ger fel (T340, contracts/innehallsmodell.md, avsnittet `fraga`).
"""

import re
from dataclasses import replace
from pathlib import Path

import pytest

from djpiggvar.foretaget import Foretagsuppgifter, las_foretagsuppgifter
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.innehall import FelIInnehall
from djpiggvar.prissattning import Prisregler, las_prisregler
from djpiggvar.webbplats.tillampning import platshallare as platshallarna

ROT = Path(__file__).resolve().parents[3]
PA_FORFRAGAN = "pris på förfrågan"
"""Texten `pris.pa_forfragan_i_text` i content/sv/ui.toml (contracts/innehallsmodell.md)."""
SVARSTID = "1–3 dagar"
"""Svarstiden i FR-049, "oftast inom 1–3 dagar", som `kontakt.svarstid` i content/sv/ui.toml."""
F_SKATT_I_TESTDATA = "DJ Piggvar drivs av Exempelbolaget AB, som är godkänt för F-skatt."
"""Meningen i contracts/innehallsmodell.md, med uppgifterna i tests/data/foretag.toml."""
F_SKATT_I_KONFIGURATIONEN = "DJ Piggvar drivs av Zappiamo AB, som är godkänt för F-skatt."
"""Meningen ordagrant ur contracts/innehallsmodell.md, med config/foretag.toml."""


@pytest.fixture(scope="module")
def regler() -> Prisregler:
    return las_prisregler(ROT / "config" / "prisregler.toml")


@pytest.fixture(scope="module")
def sprak() -> Sprakfil:
    return Sprakfil.las(ROT / "content" / "sv" / "ui.toml")


@pytest.fixture(scope="module")
def foretag() -> Foretagsuppgifter:
    return las_foretagsuppgifter(ROT / "tests" / "data" / "foretag.toml")


def _fyll_i(
    text: str, regler: Prisregler, sprak: Sprakfil, foretag: Foretagsuppgifter | None = None
) -> str:
    uppgifter = foretag or las_foretagsuppgifter(ROT / "tests" / "data" / "foretag.toml")
    return platshallarna.fyll_i_platshallare(text, regler, sprak, uppgifter)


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
        "{pris :grundpaket}",
        "{pris.grundpaket}",
        "{Pris:timmar}",
        "{kontakt:svarstid",
        "{Kontakt:svarstid}",
        "{ kontakt:svarstid}",
        "{kontakt :svarstid}",
        "{kontakt.svarstid}",
        "{foretag:f_skatt",
        "{Foretag:f_skatt}",
        "{ foretag:f_skatt}",
        "{foretag :f_skatt}",
        "{foretag.f_skatt}",
    ],
)
def test_platshallare_med_fel_form_stoppar_bygget(
    regler: Prisregler, sprak: Sprakfil, fel_form: str
) -> None:
    """En platshållare utan avslutande klammer, med versaler, med mellanslag eller med punkt i
    stället för kolon står kvar efter ifyllningen och ger fel, i stället för att publiceras som
    rå text. Det gäller alla tre sorterna (contracts/innehallsmodell.md, avsnittet `fraga`,
    T340)."""
    with pytest.raises(FelIInnehall, match=re.escape(fel_form.removesuffix("}"))):
        _fyll_i(f"Det kostar {fel_form}.", regler, sprak)


@pytest.mark.parametrize("fel_form", ["{Pirs:x}", "{pirs :x}", "{PIRS:grundpaket}", "{ pirs:x}"])
def test_okand_sort_med_fel_form_stoppar_bygget(
    regler: Prisregler, sprak: Sprakfil, fel_form: str
) -> None:
    """En okänd sort med versaler eller mellanslag har inte formen `{<sort>:<namn>}` och ska
    inte publiceras som rå text, lika lite som en känd sort med fel form (T342,
    contracts/innehallsmodell.md, avsnittet `fraga`)."""
    with pytest.raises(FelIInnehall, match=re.escape(fel_form.removesuffix("}"))):
        _fyll_i(f"Det kostar {fel_form}.", regler, sprak)


# --- Svarstiden och F-skatten (T339, FR-049, contracts/innehallsmodell.md) ---------------------


def test_platshallaren_for_svarstiden_blir_svarstiden_i_sprakfilen(
    regler: Prisregler, sprak: Sprakfil
) -> None:
    text = "Vi svarar oftast inom {kontakt:svarstid}."

    assert _fyll_i(text, regler, sprak) == f"Vi svarar oftast inom {SVARSTID}."


def test_platshallaren_for_f_skatt_blir_meningen_med_varumarket_och_bolagsnamnet(
    regler: Prisregler, sprak: Sprakfil, foretag: Foretagsuppgifter
) -> None:
    text = "Om företaget. {foretag:f_skatt}"

    assert _fyll_i(text, regler, sprak, foretag) == f"Om företaget. {F_SKATT_I_TESTDATA}"


def test_platshallaren_for_f_skatt_tar_varumarket_fran_foretagsuppgifterna(
    regler: Prisregler, sprak: Sprakfil, foretag: Foretagsuppgifter
) -> None:
    annat_varumarke = replace(foretag, varumarke="DJ Exempel")

    assert _fyll_i("{foretag:f_skatt}", regler, sprak, annat_varumarke) == (
        "DJ Exempel drivs av Exempelbolaget AB, som är godkänt för F-skatt."
    )


def test_platshallaren_for_f_skatt_med_foretagsuppgifterna_i_konfigurationen(
    regler: Prisregler, sprak: Sprakfil
) -> None:
    foretag = las_foretagsuppgifter(ROT / "config" / "foretag.toml")

    assert _fyll_i("{foretag:f_skatt}", regler, sprak, foretag) == F_SKATT_I_KONFIGURATIONEN


def test_platshallaren_for_f_skatt_stoppar_bygget_nar_foretaget_saknar_f_skatt(
    regler: Prisregler, sprak: Sprakfil, foretag: Foretagsuppgifter
) -> None:
    """Sajten ska aldrig påstå att företaget är godkänt för F-skatt när det inte stämmer."""
    utan_f_skatt = replace(foretag, f_skatt=False)

    with pytest.raises(FelIInnehall, match=r"\{foretag:f_skatt\}"):
        _fyll_i("{foretag:f_skatt}", regler, sprak, utan_f_skatt)


def test_text_utan_platshallaren_for_f_skatt_gar_igenom_nar_foretaget_saknar_f_skatt(
    regler: Prisregler, sprak: Sprakfil, foretag: Foretagsuppgifter
) -> None:
    utan_f_skatt = replace(foretag, f_skatt=False)
    text = "Vi svarar oftast inom {kontakt:svarstid}."

    assert _fyll_i(text, regler, sprak, utan_f_skatt) == f"Vi svarar oftast inom {SVARSTID}."


def test_alla_sorter_fylls_i_i_samma_text(
    regler: Prisregler, sprak: Sprakfil, foretag: Foretagsuppgifter
) -> None:
    text = "Grundpaketet kostar {pris:grundpaket}. Svar inom {kontakt:svarstid}. {foretag:f_skatt}"

    assert _fyll_i(text, regler, sprak, foretag) == (
        f"Grundpaketet kostar 4 000 kr. Svar inom {SVARSTID}. {F_SKATT_I_TESTDATA}"
    )


@pytest.mark.parametrize(
    "okand", ["{kontakt:okant}", "{kontakt:}", "{foretag:okant}", "{foretag:}"]
)
def test_okand_platshallare_av_de_nya_sorterna_stoppar_bygget(
    regler: Prisregler, sprak: Sprakfil, okand: str
) -> None:
    with pytest.raises(FelIInnehall, match=re.escape(okand)):
        _fyll_i(f"Text med {okand}.", regler, sprak)


def _alla_texter(nod: object, sokvag: str = "") -> dict[str, str]:
    """Varje text i språkfilen, med sitt text-id."""
    if isinstance(nod, str):
        return {sokvag: nod}
    if not isinstance(nod, dict):
        return {}
    return {
        text_id: text
        for nyckel, under in nod.items()
        for text_id, text in _alla_texter(under, f"{sokvag}.{nyckel}".lstrip(".")).items()
    }


def test_svarstiden_finns_i_sprakfilen_som_kontakt_svarstid(sprak: Sprakfil) -> None:
    assert sprak.text("kontakt.svarstid") == SVARSTID


def test_svarstiden_star_bara_i_kontakt_svarstid_i_sprakfilen(sprak: Sprakfil) -> None:
    """Meningarna `forfragan.svarstid` och `mejl.svarstid` byggs av `kontakt.svarstid`, så att
    svarstiden står på ett enda ställe (contracts/innehallsmodell.md, T339). Att meningarna
    fortfarande visas prövas i tests/sajt/test_forfragan_formular.py och
    tests/integration/test_mejl.py."""
    med_svarstiden = [
        text_id for text_id, text in _alla_texter(sprak.texter).items() if SVARSTID in text
    ]

    assert med_svarstiden == ["kontakt.svarstid"]
