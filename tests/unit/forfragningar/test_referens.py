"""Referensnummer för en bokningsförfrågan (T059, data-model §5 Bokningsforfragan.referens).

Formatet är `DP-` och sex tecken i Crockford Base32: siffrorna och versalerna utom I, L, O
och U, så att numret går att läsa upp i telefon utan förväxlingar.
"""

import re

import pytest

from djpiggvar.forfragningar import Referens, ReferensKrock, spara_med_ny_referens

FORMAT = re.compile(r"^DP-[0-9A-HJKMNP-TV-Z]{6}$")


def test_ny_referens_har_formatet_dp_och_sex_tecken() -> None:
    for _ in range(200):
        assert FORMAT.fullmatch(str(Referens.ny()))


def test_slumpen_valjer_tecken_ur_crockford_base32() -> None:
    assert str(Referens.ny(slump=lambda antal: 0)) == "DP-000000"
    assert str(Referens.ny(slump=lambda antal: antal - 1)) == "DP-ZZZZZZ"


def test_giltig_referens_kan_skapas_fran_text() -> None:
    assert Referens("DP-7K3M9Q").varde == "DP-7K3M9Q"


@pytest.mark.parametrize(
    "text",
    ["", "DP-7K3M9", "DP-7K3M9QQ", "dp-7k3m9q", "XX-7K3M9Q", "DP-7K3M9I", "DP-LOU000", "DP7K3M9Q"],
)
def test_ogiltig_referens_gar_inte_att_skapa(text: str) -> None:
    with pytest.raises(ValueError, match="Referens"):
        Referens(text)


def test_ny_referens_provas_vid_krock() -> None:
    """Skrivningen är villkorad. Finns referensen redan provas en ny."""
    provade: list[Referens] = []
    siffror = iter([0] * 6 + [1] * 6)

    def spara(referens: Referens) -> bool:
        provade.append(referens)
        return len(provade) == 2

    referens = spara_med_ny_referens(spara, slump=lambda antal: next(siffror))

    assert provade == [Referens("DP-000000"), Referens("DP-111111")]
    assert referens == Referens("DP-111111")


def test_for_manga_krockar_ger_fel() -> None:
    antal_forsok = 0

    def spara(referens: Referens) -> bool:
        nonlocal antal_forsok
        antal_forsok += 1
        return False

    with pytest.raises(ReferensKrock):
        spara_med_ny_referens(spara)

    assert antal_forsok == 5
