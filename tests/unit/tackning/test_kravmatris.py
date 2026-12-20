"""Kravmatrisen: scenarier och FR-krav med tester, bevis, luckor och avvikelser (T289, R43).

`scripts/kravmatris.py --rot <projekt> --data <katalog>` läser specarna och de märkta
testerna i fixturens projekt (`tackningsprojekt.py`) och skriver matrisen som text. Raderna:

- ett scenario står med specens nummer och id:t efter varandra, `002 us4_s1`, och antalet
  tester per nivå som `unit=2 e2e=1`, och `bevis=ja` när något av testerna anropar
  `bevis(page, ...)` med ett id som börjar med scenariots id. Ett scenario utan märkt test
  står som `lucka`, och ett scenario som kontrolleras för hand som `manuellt`,
- ett FR-krav står med specens nummer och kravets id efter varandra, `002 FR-001`, och de
  scenarier som nämner det, eller `lucka`,
- en avvikelse står med testets namn och skälet, med orden ur scenario 8: "finns inte i
  specen", "stämmer inte med märkningen" eller "ingen märkning",
- täckningen per scenario namnger filerna i `src/djpiggvar/` som scenariots tester kör, på
  en rad med scenariots spec och id, och för varje fil raderna som inget scenariotest kör.

Fixturen har bland annat ett scenario som är nytt i en revision, ett radbrutet scenario som
nämner FR-002, ett scenario som kontrolleras för hand och id:t `us4_s1` i båda specarna.
"""

import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from tackningsprojekt import KorSkript, Projekt

FINNS_INTE = "finns inte i specen"
STAMMER_INTE = "stämmer inte med märkningen"
INGEN_MARKNING = "ingen märkning"


@pytest.fixture(scope="module")
def matrisen(kor_skript: KorSkript, orort_projekt: Projekt) -> subprocess.CompletedProcess[str]:
    """Matrisen för fixturens projekt, med täckningsdata."""
    return kor_skript("kravmatris", orort_projekt)


def _utskriften(resultat: subprocess.CompletedProcess[str]) -> str:
    return resultat.stdout + resultat.stderr


def _rader_om(resultat: subprocess.CompletedProcess[str], spec: str, id_: str) -> list[str]:
    """Raderna där specens nummer och id:t står efter varandra, men inte som i `FR-001`."""
    monster = re.compile(rf"(?<![\w-]){spec}\s+{re.escape(id_)}\b")
    return [rad for rad in resultat.stdout.splitlines() if monster.search(rad)]


def _rader_med_ordet(resultat: subprocess.CompletedProcess[str], ordet: str) -> list[str]:
    return [rad for rad in resultat.stdout.splitlines() if re.search(rf"\b{ordet}\b", rad)]


def _avvikelser_for(resultat: subprocess.CompletedProcess[str], testet: str, skalet: str) -> bool:
    return any(skalet in rad for rad in _rader_med_ordet(resultat, testet))


def _lyckades(resultat: subprocess.CompletedProcess[str]) -> None:
    assert resultat.returncode == 0, _utskriften(resultat)


@pytest.mark.scenario("002", "us5_s6")
def test_002_us5_s6_scenariot_har_antalet_tester_per_niva(
    matrisen: subprocess.CompletedProcess[str],
) -> None:
    _lyckades(matrisen)
    rader = _rader_om(matrisen, "002", "us4_s1")

    assert any("unit=2" in rad and "e2e=1" in rad for rad in rader), matrisen.stdout


@pytest.mark.scenario("002", "us5_s6")
def test_002_us5_s6_bevis_med_ett_id_som_borjar_med_scenariots_id_raknas(
    matrisen: subprocess.CompletedProcess[str],
) -> None:
    _lyckades(matrisen)

    assert any("bevis=ja" in rad for rad in _rader_om(matrisen, "002", "us4_s1")), matrisen.stdout


@pytest.mark.scenario("002", "us5_s6")
def test_002_us5_s6_scenario_utan_bevis_har_inget_bevis(
    matrisen: subprocess.CompletedProcess[str],
) -> None:
    _lyckades(matrisen)
    rader = _rader_om(matrisen, "001", "us1_s1")

    assert any("unit=2" in rad for rad in rader), matrisen.stdout
    assert not any("bevis=ja" in rad for rad in rader), matrisen.stdout


@pytest.mark.scenario("002", "us5_s6")
@pytest.mark.parametrize("id_", ["us1_s2", "us1_s3"])
def test_002_us5_s6_ett_test_med_tva_markningar_raknas_for_bada(
    id_: str, matrisen: subprocess.CompletedProcess[str]
) -> None:
    """us1_s2 är radbrutet och us1_s3 börjar med *(Ny i revision 8.)*."""
    _lyckades(matrisen)

    assert any("unit=1" in rad for rad in _rader_om(matrisen, "001", id_)), matrisen.stdout


@pytest.mark.scenario("002", "us5_s7")
@pytest.mark.parametrize(("spec", "id_"), [("002", "us4_s2"), ("002", "us3_s1")])
def test_002_us5_s7_scenario_utan_markt_test_ar_en_lucka(
    spec: str, id_: str, matrisen: subprocess.CompletedProcess[str]
) -> None:
    _lyckades(matrisen)

    assert any("lucka" in rad for rad in _rader_om(matrisen, spec, id_)), matrisen.stdout


def test_samma_id_i_en_annan_spec_raknas_inte(
    matrisen: subprocess.CompletedProcess[str],
) -> None:
    """Edge case i spec 002 US5: märkningen 002 us4_s1 gäller inte 001 us4_s1."""
    _lyckades(matrisen)
    rader = _rader_om(matrisen, "001", "us4_s1")

    assert any("lucka" in rad for rad in rader), matrisen.stdout
    assert not any("unit=" in rad or "e2e=" in rad for rad in rader), matrisen.stdout


def test_scenario_som_kontrolleras_for_hand_ar_manuellt_och_ingen_lucka(
    matrisen: subprocess.CompletedProcess[str],
) -> None:
    """Edge case i spec 002 US5, med texten radbruten som i spec 002 US3 scenario 5."""
    _lyckades(matrisen)
    rader = _rader_om(matrisen, "002", "us3_s2")

    assert any("manuellt" in rad for rad in rader), matrisen.stdout
    assert not any("lucka" in rad for rad in rader), matrisen.stdout


@pytest.mark.scenario("002", "us5_s8")
@pytest.mark.parametrize(
    ("testet", "skalet"),
    [
        ("test_us4_s9_scenariot_finns_inte", FINNS_INTE),
        ("test_us1_s3_namnet_har_ett_annat_id", STAMMER_INTE),
        ("test_us1_s1_utan_markning", INGEN_MARKNING),
    ],
)
def test_002_us5_s8_avvikelsen_star_med_testets_namn_och_skalet(
    testet: str, skalet: str, matrisen: subprocess.CompletedProcess[str]
) -> None:
    _lyckades(matrisen)

    assert _avvikelser_for(matrisen, testet, skalet), matrisen.stdout


@pytest.mark.scenario("002", "us5_s8")
@pytest.mark.parametrize("testet", ["test_us1_s2_datum_och_tillval", "test_vanligt_test"])
def test_002_us5_s8_test_som_stammer_ar_ingen_avvikelse(
    testet: str, matrisen: subprocess.CompletedProcess[str]
) -> None:
    _lyckades(matrisen)

    skalen = (FINNS_INTE, STAMMER_INTE, INGEN_MARKNING)
    assert not any(_avvikelser_for(matrisen, testet, skal) for skal in skalen), matrisen.stdout


@pytest.mark.scenario("002", "us5_s9")
@pytest.mark.parametrize(("spec", "kravet"), [("001", "FR-001"), ("002", "FR-002")])
def test_002_us5_s9_fr_krav_som_inget_scenario_namner_ar_en_lucka(
    spec: str, kravet: str, matrisen: subprocess.CompletedProcess[str]
) -> None:
    _lyckades(matrisen)

    assert any("lucka" in rad for rad in _rader_om(matrisen, spec, kravet)), matrisen.stdout


@pytest.mark.scenario("002", "us5_s9")
@pytest.mark.parametrize(
    ("spec", "kravet", "scenariot"),
    [("001", "FR-002", "us1_s2"), ("002", "FR-001", "us4_s1")],
)
def test_002_us5_s9_fr_krav_star_med_scenarierna_som_namner_det(
    spec: str, kravet: str, scenariot: str, matrisen: subprocess.CompletedProcess[str]
) -> None:
    _lyckades(matrisen)
    rader = _rader_om(matrisen, spec, kravet)

    assert any(re.search(rf"\b{scenariot}\b", rad) for rad in rader), matrisen.stdout
    assert not any("lucka" in rad for rad in rader), matrisen.stdout


@pytest.mark.scenario("002", "us5_s7")
def test_002_us5_s7_matrisen_lyckas_fast_den_visar_luckor(
    matrisen: subprocess.CompletedProcess[str],
) -> None:
    assert matrisen.returncode == 0, _utskriften(matrisen)
    assert "lucka" in matrisen.stdout


@pytest.mark.scenario("002", "us5_s10")
def test_002_us5_s10_scenariot_namnger_filerna_som_dess_tester_kor(
    matrisen: subprocess.CompletedProcess[str],
) -> None:
    _lyckades(matrisen)
    rader = _rader_om(matrisen, "001", "us1_s1")

    assert any("src/djpiggvar/prissattning/pris.py" in rad for rad in rader), matrisen.stdout


@pytest.mark.scenario("002", "us5_s10")
def test_002_us5_s10_rader_som_bara_ett_test_utan_markning_kor_star_som_ej_korda(
    matrisen: subprocess.CompletedProcess[str],
) -> None:
    """Rad 6 i `pris.py`, `return 800`, körs bara av `test_vanligt_test`."""
    _lyckades(matrisen)
    rader = [
        rad
        for rad in matrisen.stdout.splitlines()
        if "src/djpiggvar/prissattning/pris.py" in rad and re.search(r"\b6\b", rad)
    ]

    assert rader, matrisen.stdout


@pytest.mark.scenario("002", "us5_s11")
def test_002_us5_s11_samma_data_ger_samma_matris_byte_for_byte(
    kor_skript: KorSkript,
    orort_projekt: Projekt,
    matrisen: subprocess.CompletedProcess[str],
) -> None:
    andra = kor_skript("kravmatris", orort_projekt)

    _lyckades(matrisen)
    _lyckades(andra)
    assert andra.stdout == matrisen.stdout


# --- Bevis, parametriserade tester och data som saknas (research R43 punkt 6) ---------------

E2E_MED_BEVIS = """import pytest


@pytest.mark.scenario("001", "us1_s1")
def test_us1_s1_bevis_i_webblasaren(page: object, bevis: object) -> None:
    bevis(page, "{id_}")
"""

E2E_MED_BEVIS_I_EN_TABELL = """import pytest

BEVIS_PER_TEMA = {"ljust": "us4_s2_ljust", "morkt": "us4_s2_morkt"}


@pytest.mark.scenario("002", "us4_s2")
@pytest.mark.parametrize("tema", ["ljust", "morkt"])
def test_us4_s2_bevis_per_tema(tema: str, page: object, bevis: object) -> None:
    bevis(page, BEVIS_PER_TEMA[tema])
"""

UNIT_PARAMETRISERAT = """import pytest


@pytest.mark.scenario("002", "us3_s1")
@pytest.mark.parametrize("specen", ["001", "002", "003"])
def test_us3_s1_ett_id_per_spec(specen: str) -> None:
    pass
"""


def _matris_med_testfil(
    kor_skript: KorSkript, projekt: Projekt, fil: str, text: str
) -> subprocess.CompletedProcess[str]:
    """Matrisen när projektet har fått en testfil till."""
    (projekt.rot / fil).write_text(text, encoding="utf-8")
    return kor_skript("kravmatris", projekt)


@pytest.mark.scenario("002", "us5_s6")
@pytest.mark.parametrize(
    ("id_", "ar_bevis"),
    [("us1_s1", True), ("us1_s1_mobil", True), ("us1_s10_mobil", False)],
)
def test_002_us5_s6_bevis_id_ar_scenariots_id_eller_id_foljt_av_understreck(
    id_: str, ar_bevis: bool, kor_skript: KorSkript, projekt: Projekt
) -> None:
    text = E2E_MED_BEVIS.replace("{id_}", id_)

    matrisen = _matris_med_testfil(kor_skript, projekt, "tests/e2e/test_bevis.py", text)

    _lyckades(matrisen)
    rader = _rader_om(matrisen, "001", "us1_s1")
    assert any("e2e=1" in rad for rad in rader), matrisen.stdout
    assert any("bevis=ja" in rad for rad in rader) == ar_bevis, matrisen.stdout


@pytest.mark.scenario("002", "us5_s6")
def test_002_us5_s6_bevis_med_ett_id_som_inte_ar_en_strang_raknas_for_markningen(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    matrisen = _matris_med_testfil(
        kor_skript, projekt, "tests/e2e/test_tema.py", E2E_MED_BEVIS_I_EN_TABELL
    )

    _lyckades(matrisen)
    rader = _rader_om(matrisen, "002", "us4_s2")
    assert any("bevis=ja" in rad for rad in rader), matrisen.stdout


@pytest.mark.scenario("002", "us5_s6")
def test_002_us5_s6_en_parametriserad_testfunktion_ar_ett_test(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    matrisen = _matris_med_testfil(
        kor_skript, projekt, "tests/unit/test_specar.py", UNIT_PARAMETRISERAT
    )

    _lyckades(matrisen)
    rader = _rader_om(matrisen, "002", "us3_s1")
    assert any("unit=1" in rad for rad in rader), matrisen.stdout
    assert not any("lucka" in rad for rad in rader), matrisen.stdout


@pytest.mark.scenario("002", "us5_s7")
def test_002_us5_s7_matrisen_utan_tackningsdata_lyckas_och_sager_att_den_saknas(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    for datafil in projekt.data.iterdir():
        datafil.unlink()

    matrisen = kor_skript("kravmatris", projekt)

    _lyckades(matrisen)
    assert "lucka" in matrisen.stdout
    assert "saknas" in matrisen.stdout, matrisen.stdout


# --- En testfil som pytest inte kan samla in -------------------------------------------------

UNIT_SOM_INTE_GAR_ATT_SAMLA_IN = """import modulen_som_saknas


def test_us1_s1_importen_fallerar() -> None:
    pass
"""


def test_en_testfil_som_inte_gar_att_samla_in_namns_och_matrisen_fallerar(
    kor_skript: KorSkript, projekt: Projekt
) -> None:
    """Ett insamlingsfel ska inte se ut som luckor: rapporten skrivs, men matrisen fallerar."""
    fil = "tests/unit/test_trasig.py"

    matrisen = _matris_med_testfil(kor_skript, projekt, fil, UNIT_SOM_INTE_GAR_ATT_SAMLA_IN)

    assert matrisen.returncode == 1, _utskriften(matrisen)
    assert fil in matrisen.stderr, matrisen.stderr
    assert any("unit=2" in rad for rad in _rader_om(matrisen, "001", "us1_s1")), matrisen.stdout
