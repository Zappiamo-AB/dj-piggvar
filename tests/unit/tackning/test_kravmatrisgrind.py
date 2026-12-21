"""Grinden för kravmatrisen: avvikelser och nya luckor fäller den (T290, spec 002 US5 scenario
15–17, 19 och 20, FR-019, research R43 punkt 16–19, 21 och 22, T301, T306).

`scripts/kravmatrisgrind.py --rot <projekt> --data <katalog>` läser specarna och de märkta
testerna i fixturens projekt (`tackningsprojekt.py`), som `scripts/kravmatris.py`, och jämför
luckorna med `<rot>/config/kravmatris-baslinje.json`. Baslinjen skrivs med
`scripts/kravmatris.py --skriv-baslinjen` (`make kravmatrisbaslinje`), och testerna läser
den bara som bytes, så att formen är skriptets: en sorterad lista med spec och id för de
kända luckorna (punkt 17).

Fixturens testfil har tre avvikelser. Testerna som inte gäller avvikelserna byter den mot
`REN_TESTFIL`, med samma märkta tester utan avvikelserna. Luckorna är då 001 us4_s1, 002 us3_s1
och 002 us4_s2, och 002 us3_s2 kontrolleras för hand.
"""

import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from tackningsprojekt import KorSkript, Projekt

BASLINJEN = "config/kravmatris-baslinje.json"
TESTFILEN = "tests/unit/test_pris.py"
SPEC_002 = "specs/002-arbetssatt/spec.md"

REN_TESTFIL = """import pytest


@pytest.mark.scenario("001", "us1_s1")
def test_us1_s1_resan_syns() -> None:
    pass


@pytest.mark.scenario("001", "us1_s2")
@pytest.mark.scenario("001", "us1_s3")
def test_us1_s2_datum_och_tillval() -> None:
    pass


@pytest.mark.scenario("002", "us4_s1")
def test_us4_s1_cykeln_i_unit() -> None:
    pass


def test_vanligt_test() -> None:
    pass
"""

TESTET_FOR_US1_S1 = """@pytest.mark.scenario("001", "us1_s1")
def test_us1_s1_resan_syns() -> None:
    pass
"""

TEST_FOR_EN_LUCKA = """

@pytest.mark.scenario("002", "us4_s2")
def test_us4_s2_kontexten_namns() -> None:
    pass
"""

SCENARIO_2 = "2. **Given** en ny kontext, **When** grinden körs, **Then** namnger den kontexten."
SCENARIO_3 = "3. **Given** en ny dubblett, **When** grinden körs, **Then** namnger den filerna."


def _utskriften(resultat: subprocess.CompletedProcess[str]) -> str:
    return resultat.stdout + resultat.stderr


def _rader_med(utskrift: str, *orden: str) -> list[str]:
    """Raderna där vart och ett av orden står som ett eget ord."""
    return [
        rad
        for rad in utskrift.splitlines()
        if all(re.search(rf"(?<![\w-]){re.escape(ordet)}\b", rad) for ordet in orden)
    ]


def _skriv_testfilen(projekt: Projekt, text: str) -> None:
    (projekt.rot / TESTFILEN).write_text(text, encoding="utf-8")


def _utan_avvikelser(projekt: Projekt) -> Projekt:
    _skriv_testfilen(projekt, REN_TESTFIL)
    return projekt


def _skriv_baslinjen(kor_skript: KorSkript, projekt: Projekt) -> bytes:
    """Skriver baslinjen som `make kravmatrisbaslinje` och svarar med dess bytes."""
    resultat = kor_skript("kravmatris", projekt, "--skriv-baslinjen")
    assert resultat.returncode == 0, _utskriften(resultat)
    return (projekt.rot / BASLINJEN).read_bytes()


def _lagg_till_scenario_3_i_us4(projekt: Projekt) -> None:
    specen = projekt.rot / SPEC_002
    text = specen.read_text(encoding="utf-8")
    assert SCENARIO_2 in text
    specen.write_text(text.replace(SCENARIO_2, f"{SCENARIO_2}\n{SCENARIO_3}"), encoding="utf-8")


def test_grinden_lyckas_nar_luckorna_ar_baslinjens(kor_skript: KorSkript, projekt: Projekt) -> None:
    """FR-019: FR-kraven utan scenario (001 FR-001 och 002 FR-002) och scenariot som
    kontrolleras för hand (002 us3_s2) fäller inte grinden."""
    _skriv_baslinjen(kor_skript, _utan_avvikelser(projekt))

    resultat = kor_skript("kravmatrisgrind", projekt)

    assert resultat.returncode == 0, _utskriften(resultat)


@pytest.mark.scenario("002", "us5_s15")
def test_002_us5_s15_nytt_scenario_utan_test_fallerar_och_namnger_specen_och_scenariot(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    """Edge case i spec 002 US5: en PR som lägger till scenarier innan testerna finns."""
    _skriv_baslinjen(kor_skript, _utan_avvikelser(projekt))
    _lagg_till_scenario_3_i_us4(projekt)

    resultat = kor_skript("kravmatrisgrind", projekt)

    assert resultat.returncode != 0, _utskriften(resultat)
    assert _rader_med(_utskriften(resultat), "002", "us4_s3"), _utskriften(resultat)


@pytest.mark.scenario("002", "us5_s15")
def test_002_us5_s15_scenario_som_tappar_sitt_test_fallerar(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    _skriv_baslinjen(kor_skript, _utan_avvikelser(projekt))
    _skriv_testfilen(projekt, REN_TESTFIL.replace(TESTET_FOR_US1_S1, ""))

    resultat = kor_skript("kravmatrisgrind", projekt)

    assert resultat.returncode != 0, _utskriften(resultat)
    assert _rader_med(_utskriften(resultat), "001", "us1_s1"), _utskriften(resultat)


@pytest.mark.scenario("002", "us5_s16")
@pytest.mark.parametrize(
    ("testet", "skalet"),
    [
        ("test_us4_s9_scenariot_finns_inte", "finns inte i specen"),
        ("test_us1_s3_namnet_har_ett_annat_id", "stämmer inte med märkningen"),
        ("test_us1_s1_utan_markning", "ingen märkning"),
    ],
)
def test_002_us5_s16_avvikelse_fallerar_och_namnger_testet_och_skalet(
    testet: str, skalet: str, kor_skript: KorSkript, projekt: Projekt
) -> None:
    """Baslinjen skrivs med fixturens luckor, så den är oförändrad när grinden körs."""
    _skriv_baslinjen(kor_skript, projekt)

    resultat = kor_skript("kravmatrisgrind", projekt)

    assert resultat.returncode != 0, _utskriften(resultat)
    rader = _rader_med(_utskriften(resultat), testet)
    assert any(skalet in rad for rad in rader), _utskriften(resultat)


@pytest.mark.scenario("002", "us5_s17")
def test_002_us5_s17_stangd_lucka_lyckas_och_sager_att_luckan_ar_stangd(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    _skriv_baslinjen(kor_skript, _utan_avvikelser(projekt))
    _skriv_testfilen(projekt, REN_TESTFIL + TEST_FOR_EN_LUCKA)

    resultat = kor_skript("kravmatrisgrind", projekt)

    assert resultat.returncode == 0, _utskriften(resultat)
    rader = _rader_med(_utskriften(resultat), "002", "us4_s2")
    assert any("stängd" in rad.lower() for rad in rader), _utskriften(resultat)


@pytest.mark.scenario("002", "us5_s17")
def test_002_us5_s17_stangd_lucka_lamnar_baslinjen_oforandrad(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    fore = _skriv_baslinjen(kor_skript, _utan_avvikelser(projekt))
    _skriv_testfilen(projekt, REN_TESTFIL + TEST_FOR_EN_LUCKA)

    resultat = kor_skript("kravmatrisgrind", projekt)

    assert resultat.returncode == 0, _utskriften(resultat)
    assert (projekt.rot / BASLINJEN).read_bytes() == fore


def _skriv_baslinjen_med_forsvunnet_scenario(kor_skript: KorSkript, projekt: Projekt) -> bytes:
    """Baslinjen med en lucka för 002 us4_s9, som specen inte har, och dess bytes."""
    _skriv_baslinjen(kor_skript, _utan_avvikelser(projekt))
    fil = projekt.rot / BASLINJEN
    text = fil.read_text(encoding="utf-8")
    fil.write_text(
        text.replace('"002 us4_s2"', '"002 us4_s2",\n    "002 us4_s9"'), encoding="utf-8"
    )
    assert "002 us4_s9" in fil.read_text(encoding="utf-8")
    return fil.read_bytes()


@pytest.mark.scenario("002", "us5_s19")
def test_002_us5_s19_forsvunnet_scenario_lyckas_och_sager_att_det_har_forsvunnit(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    _skriv_baslinjen_med_forsvunnet_scenario(kor_skript, projekt)

    resultat = kor_skript("kravmatrisgrind", projekt)

    assert resultat.returncode == 0, _utskriften(resultat)
    rader = _rader_med(_utskriften(resultat), "002", "us4_s9")
    assert any("försvunnit" in rad for rad in rader), _utskriften(resultat)


@pytest.mark.scenario("002", "us5_s19")
def test_002_us5_s19_forsvunnet_scenario_ar_inte_en_stangd_lucka(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    _skriv_baslinjen_med_forsvunnet_scenario(kor_skript, projekt)

    resultat = kor_skript("kravmatrisgrind", projekt)

    rader = _rader_med(_utskriften(resultat), "002", "us4_s9")
    assert rader, _utskriften(resultat)
    assert not any("stängd" in rad.lower() for rad in rader), _utskriften(resultat)


@pytest.mark.scenario("002", "us5_s19")
def test_002_us5_s19_forsvunnet_scenario_ber_om_make_kravmatrisbaslinje(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    _skriv_baslinjen_med_forsvunnet_scenario(kor_skript, projekt)

    resultat = kor_skript("kravmatrisgrind", projekt)

    assert "make kravmatrisbaslinje" in _utskriften(resultat), _utskriften(resultat)


@pytest.mark.scenario("002", "us5_s19")
def test_002_us5_s19_forsvunnet_scenario_lamnar_baslinjen_oforandrad(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    fore = _skriv_baslinjen_med_forsvunnet_scenario(kor_skript, projekt)

    kor_skript("kravmatrisgrind", projekt)

    assert (projekt.rot / BASLINJEN).read_bytes() == fore


def _skriv_baslinjen_med_manuellt_scenario(kor_skript: KorSkript, projekt: Projekt) -> bytes:
    """Baslinjen med en lucka för 002 us3_s2, som kontrolleras för hand, och dess bytes."""
    _skriv_baslinjen(kor_skript, _utan_avvikelser(projekt))
    fil = projekt.rot / BASLINJEN
    text = fil.read_text(encoding="utf-8")
    fil.write_text(
        text.replace('"002 us3_s1"', '"002 us3_s1",\n    "002 us3_s2"'), encoding="utf-8"
    )
    assert "002 us3_s2" in fil.read_text(encoding="utf-8")
    return fil.read_bytes()


@pytest.mark.scenario("002", "us5_s20")
def test_002_us5_s20_manuellt_scenario_lyckas_och_sager_att_det_kontrolleras_for_hand(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    _skriv_baslinjen_med_manuellt_scenario(kor_skript, projekt)

    resultat = kor_skript("kravmatrisgrind", projekt)

    assert resultat.returncode == 0, _utskriften(resultat)
    rader = _rader_med(_utskriften(resultat), "002", "us3_s2")
    assert any("kontrolleras för hand" in rad for rad in rader), _utskriften(resultat)


@pytest.mark.scenario("002", "us5_s20")
def test_002_us5_s20_manuellt_scenario_ar_inte_en_stangd_lucka(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    _skriv_baslinjen_med_manuellt_scenario(kor_skript, projekt)

    resultat = kor_skript("kravmatrisgrind", projekt)

    rader = _rader_med(_utskriften(resultat), "002", "us3_s2")
    assert rader, _utskriften(resultat)
    assert not any("stängd" in rad.lower() for rad in rader), _utskriften(resultat)


@pytest.mark.scenario("002", "us5_s20")
def test_002_us5_s20_manuellt_scenario_ber_om_make_kravmatrisbaslinje(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    _skriv_baslinjen_med_manuellt_scenario(kor_skript, projekt)

    resultat = kor_skript("kravmatrisgrind", projekt)

    assert "make kravmatrisbaslinje" in _utskriften(resultat), _utskriften(resultat)


@pytest.mark.scenario("002", "us5_s20")
def test_002_us5_s20_manuellt_scenario_lamnar_baslinjen_oforandrad(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    fore = _skriv_baslinjen_med_manuellt_scenario(kor_skript, projekt)

    kor_skript("kravmatrisgrind", projekt)

    assert (projekt.rot / BASLINJEN).read_bytes() == fore


def test_baslinjen_har_luckorna_i_ordning_men_inte_de_manuella(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    """Research R43 punkt 17: en sorterad lista med spec och id för de kända luckorna."""
    text = _skriv_baslinjen(kor_skript, _utan_avvikelser(projekt)).decode("utf-8")

    platserna = [text.find(id_) for id_ in ("us4_s1", "us3_s1", "us4_s2")]
    assert -1 not in platserna, text
    assert platserna == sorted(platserna), text
    assert "us3_s2" not in text, text
    assert "us1_s1" not in text, text


def test_baslinjen_skrivs_likadant_tva_ganger(kor_skript: KorSkript, projekt: Projekt) -> None:
    forsta = _skriv_baslinjen(kor_skript, _utan_avvikelser(projekt))

    assert _skriv_baslinjen(kor_skript, projekt) == forsta
