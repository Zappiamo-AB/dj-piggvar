"""Granskningsunderlaget: skärmbilder bara av sidor som skiljer sig från `main` (T319, T316).

`scripts/granskning.py` jämför skärmbilderna före (`main`) och efter (PR:en) och skriver
kommentaren (spec 002 US1 scenario 1–3, FR-024, research R49 och R56). Testerna skapar små
PNG-bilder i en tillfällig katalog och anropar

- `jamfor(fore, efter, namn)`, som ger en `Jamforelse` med `status` "ändrad" eller
  "oförändrad" med toleransen i R49: skillnaden mellan bilderna görs om till gråskala, en
  pixel är ändrad när värdet där är minst 24, och en sida är ändrad när fler än 50 pixlar
  är ändrade, oavsett hur lång sidan är, och alltid när storleken skiljer sig (R56),
- `sammanstall(fore, efter, ut, bas_url, kortsha)`, som kopierar bilderna att publicera till
  `ut` och ger kommentarens text.

Bilderna, videorna och namnen kommer från jobbet som kör PR:ens kod (T316, research R48
punkt 4). Ett scenario-id, sidnamn eller videonamn i fel format ger ett `ValueError` som
namnger det, och ingen kommentar skrivs (spec 002 US6 scenario 9).
"""

import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import granskning as skript

ROT = Path(__file__).resolve().parents[2]
SKRIPTET = ROT / "scripts" / "granskning.py"

BAS_URL = "https://raw.githubusercontent.com/Zappiamo-AB/dj-piggvar/granskning/pr-7/abc1234"
KORTSHA = "abc1234"

STORLEK = (100, 100)  # 10 000 pixlar
# En lång sida i mobilens bredd: 390 × 8 000 = 3 120 000 pixlar, så 0,05 % är 1 560 pixlar.
LANG_SIDA = (390, 8000)
# En kort text i sidhuvudet: färre än 0,05 % av den långa sidans pixlar, men fler än 50.
KORT_TEXT = 200
VIT = (255, 255, 255)
SVART = (0, 0, 0)

ANDRAD_SIDA = "start-dator"
OFORANDRAD_SIDA = "pris-och-boka-mobil"
SCENARIOT = "us3_s4_forval"


@dataclass(frozen=True)
class Underlag:
    """Katalogerna som jobbet ger skriptet: före, efter och den som publiceras."""

    fore: Path
    efter: Path
    ut: Path


@pytest.fixture
def underlag(tmp_path: Path) -> Underlag:
    return Underlag(tmp_path / "fore", tmp_path / "efter", tmp_path / "publicera")


def _bild(fil: Path, farg: tuple[int, int, int] = VIT, storlek: tuple[int, int] = STORLEK) -> Path:
    fil.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", storlek, farg).save(fil)
    return fil


def _bild_med_prickar(fil: Path, antal: int, storlek: tuple[int, int] = STORLEK) -> Path:
    """En vit bild där de `antal` första pixlarna i översta raderna är svarta."""
    _bild(fil, storlek=storlek)
    with Image.open(fil) as bilden:
        kopian = bilden.copy()
    for nummer in range(antal):
        kopian.putpixel((nummer % storlek[0], nummer // storlek[0]), SVART)
    kopian.save(fil)
    return fil


def _sida(underlag: Underlag, namn: str, efter_farg: tuple[int, int, int]) -> None:
    """En sida som är vit på `main` och har `efter_farg` i PR:en."""
    _bild(underlag.fore / "sidor" / f"{namn}.png")
    _bild(underlag.efter / "sidor" / f"{namn}.png", efter_farg)


def _bevis(underlag: Underlag, scenario: str) -> None:
    _bild(underlag.efter / "bevis" / f"{scenario}.png")


def _sammanstall(underlag: Underlag) -> str:
    return skript.sammanstall(underlag.fore, underlag.efter, underlag.ut, BAS_URL, KORTSHA)


def _publicerade_sidor(underlag: Underlag) -> list[str]:
    return sorted(fil.name for fil in (underlag.ut / "sidor").glob("*.png"))


def _raden_med(text: str, ordet: str) -> str:
    rader = [rad for rad in text.splitlines() if ordet in rad]
    assert len(rader) == 1, text
    return rader[0]


# --- Scenario 1: en sida har ändrats ----------------------------------------------------


@pytest.fixture
def en_andrad_sida(underlag: Underlag) -> Underlag:
    _sida(underlag, ANDRAD_SIDA, SVART)
    _sida(underlag, OFORANDRAD_SIDA, VIT)
    _bevis(underlag, SCENARIOT)
    return underlag


@pytest.mark.scenario("002", "us1_s1")
def test_002_us1_s1_bara_sidan_som_skiljer_sig_publiceras(en_andrad_sida: Underlag) -> None:
    _sammanstall(en_andrad_sida)

    assert _publicerade_sidor(en_andrad_sida) == [
        f"efter-{ANDRAD_SIDA}.png",
        f"fore-{ANDRAD_SIDA}.png",
    ]


@pytest.mark.scenario("002", "us1_s1")
def test_002_us1_s1_kommentaren_har_bilderna_fore_och_efter_for_sidan(
    en_andrad_sida: Underlag,
) -> None:
    text = _sammanstall(en_andrad_sida)

    assert f"{BAS_URL}/sidor/fore-{ANDRAD_SIDA}.png" in text, text
    assert f"{BAS_URL}/sidor/efter-{ANDRAD_SIDA}.png" in text, text
    assert f"-{OFORANDRAD_SIDA}.png" not in text, text


@pytest.mark.scenario("002", "us1_s1")
def test_002_us1_s1_kommentaren_listar_de_andra_sidorna_som_oforandrade(
    en_andrad_sida: Underlag,
) -> None:
    raden = _raden_med(_sammanstall(en_andrad_sida), "Oförändrade")

    assert OFORANDRAD_SIDA in raden, raden
    assert ANDRAD_SIDA not in raden, raden


@pytest.mark.scenario("002", "us1_s1")
def test_002_us1_s1_bevisen_per_scenario_publiceras_som_forut(en_andrad_sida: Underlag) -> None:
    text = _sammanstall(en_andrad_sida)

    assert (en_andrad_sida.ut / "bevis" / f"{SCENARIOT}.png").is_file()
    assert f"{BAS_URL}/bevis/{SCENARIOT}.png" in text, text


# --- Scenario 2: ingen sida har ändrats -------------------------------------------------


@pytest.fixture
def inga_andrade_sidor(underlag: Underlag) -> Underlag:
    _sida(underlag, ANDRAD_SIDA, VIT)
    _sida(underlag, OFORANDRAD_SIDA, VIT)
    return underlag


@pytest.mark.scenario("002", "us1_s2")
def test_002_us1_s2_inga_skarmbilder_av_sidorna_publiceras(inga_andrade_sidor: Underlag) -> None:
    _sammanstall(inga_andrade_sidor)

    assert _publicerade_sidor(inga_andrade_sidor) == []


@pytest.mark.scenario("002", "us1_s2")
def test_002_us1_s2_kommentaren_sager_att_inga_sidor_skiljer_sig_fran_main(
    inga_andrade_sidor: Underlag,
) -> None:
    raden = _raden_med(_sammanstall(inga_andrade_sidor), "Inga sidor")

    assert "main" in raden, raden


@pytest.mark.scenario("002", "us1_s2")
def test_002_us1_s2_kommentaren_listar_de_jamforda_sidorna(inga_andrade_sidor: Underlag) -> None:
    raden = _raden_med(_sammanstall(inga_andrade_sidor), "Oförändrade")

    assert ANDRAD_SIDA in raden, raden
    assert OFORANDRAD_SIDA in raden, raden


# --- Scenario 3: en kort text i sidhuvudet på en lång sida i mobilens bredd -------------


@pytest.fixture
def kort_text_pa_lang_sida(underlag: Underlag) -> Underlag:
    """Sidhuvudet på en lång sida i mobilens bredd har fått en kort text i PR:en."""
    _bild(underlag.fore / "sidor" / f"{ANDRAD_SIDA}.png", storlek=LANG_SIDA)
    _bild_med_prickar(underlag.efter / "sidor" / f"{ANDRAD_SIDA}.png", KORT_TEXT, LANG_SIDA)
    _sida(underlag, OFORANDRAD_SIDA, VIT)
    return underlag


@pytest.mark.scenario("002", "us1_s3")
def test_002_us1_s3_sidan_med_en_kort_text_i_sidhuvudet_raknas_som_andrad(
    kort_text_pa_lang_sida: Underlag,
) -> None:
    _sammanstall(kort_text_pa_lang_sida)

    assert _publicerade_sidor(kort_text_pa_lang_sida) == [
        f"efter-{ANDRAD_SIDA}.png",
        f"fore-{ANDRAD_SIDA}.png",
    ]


@pytest.mark.scenario("002", "us1_s3")
def test_002_us1_s3_kommentaren_har_bilderna_fore_och_efter_for_den_langa_sidan(
    kort_text_pa_lang_sida: Underlag,
) -> None:
    text = _sammanstall(kort_text_pa_lang_sida)

    assert f"{BAS_URL}/sidor/fore-{ANDRAD_SIDA}.png" in text, text
    assert f"{BAS_URL}/sidor/efter-{ANDRAD_SIDA}.png" in text, text


def _raden_for_den_andrade_sidan(underlag: Underlag) -> str:
    return _raden_med(_sammanstall(underlag), f"`{ANDRAD_SIDA}`")


@pytest.mark.scenario("002", "us1_s3")
def test_002_us1_s3_kommentaren_sager_hur_manga_pixlar_som_har_andrats(
    kort_text_pa_lang_sida: Underlag,
) -> None:
    raden = _raden_for_den_andrade_sidan(kort_text_pa_lang_sida)

    assert "(ändrad, 200 pixlar)" in raden, raden


@pytest.mark.scenario("002", "us1_s3")
def test_002_us1_s3_kommentaren_visar_inte_andelen_av_sidan(
    kort_text_pa_lang_sida: Underlag,
) -> None:
    raden = _raden_for_den_andrade_sidan(kort_text_pa_lang_sida)

    assert "%" not in raden, raden


@pytest.fixture
def sida_med_ny_storlek(underlag: Underlag) -> Underlag:
    """Sidan har en annan storlek i PR:en än på `main`, så inga pixlar räknas (R56 punkt 5)."""
    _bild(underlag.fore / "sidor" / f"{ANDRAD_SIDA}.png")
    _bild(underlag.efter / "sidor" / f"{ANDRAD_SIDA}.png", storlek=(100, 101))
    return underlag


@pytest.mark.scenario("002", "us1_s3")
def test_002_us1_s3_kommentaren_sager_ny_storlek_nar_bildernas_storlek_skiljer_sig(
    sida_med_ny_storlek: Underlag,
) -> None:
    raden = _raden_for_den_andrade_sidan(sida_med_ny_storlek)

    assert "(ändrad, ny storlek)" in raden, raden


@pytest.mark.scenario("002", "us1_s3")
@pytest.mark.parametrize(
    ("katalogen", "etiketten"),
    [("efter", f"| `{ANDRAD_SIDA}` (ny) |"), ("fore", f"| `{ANDRAD_SIDA}` (borttagen) |")],
    ids=["ny sida", "borttagen sida"],
)
def test_002_us1_s3_en_ny_eller_borttagen_sida_star_utan_tal(
    underlag: Underlag, katalogen: str, etiketten: str
) -> None:
    _bild(getattr(underlag, katalogen) / "sidor" / f"{ANDRAD_SIDA}.png")

    raden = _raden_for_den_andrade_sidan(underlag)

    assert raden.startswith(etiketten), raden


# --- Toleransen i R49 och R56 -----------------------------------------------------------


def _status(fore: Path, efter: Path) -> str:
    return skript.jamfor(fore, efter, "sida.png").status


@pytest.mark.scenario("002", "us1_s3")
@pytest.mark.parametrize(
    ("antal", "status"),
    [(6, "oförändrad"), (49, "oförändrad"), (50, "oförändrad"), (51, "ändrad")],
    ids=["6 pixlar", "49 pixlar", "50 pixlar", "51 pixlar"],
)
def test_002_us1_s3_en_sida_ar_andrad_nar_fler_an_50_pixlar_skiljer_sig(
    tmp_path: Path, antal: int, status: str
) -> None:
    fore = _bild(tmp_path / "fore.png")
    efter = _bild_med_prickar(tmp_path / "efter.png", antal)

    assert _status(fore, efter) == status


@pytest.mark.scenario("002", "us1_s3")
@pytest.mark.parametrize(
    ("antal", "status"),
    [(50, "oförändrad"), (51, "ändrad"), (KORT_TEXT, "ändrad")],
    ids=["50 pixlar", "51 pixlar", "en kort text"],
)
def test_002_us1_s3_en_lang_sida_i_mobilens_bredd_ar_andrad_nar_fler_an_50_pixlar_skiljer_sig(
    tmp_path: Path, antal: int, status: str
) -> None:
    fore = _bild(tmp_path / "fore.png", storlek=LANG_SIDA)
    efter = _bild_med_prickar(tmp_path / "efter.png", antal, LANG_SIDA)

    assert _status(fore, efter) == status


@pytest.mark.scenario("002", "us1_s1")
@pytest.mark.parametrize(
    ("farg", "status"),
    [
        ((232, 232, 232), "oförändrad"),
        ((231, 231, 231), "ändrad"),
        ((230, 255, 255), "oförändrad"),
        ((155, 255, 255), "ändrad"),
    ],
    ids=["23 i gråskala", "24 i gråskala", "25 i bara rött", "100 i bara rött"],
)
def test_002_us1_s1_en_pixel_ar_andrad_nar_skillnaden_i_graskala_ar_minst_24(
    tmp_path: Path, farg: tuple[int, int, int], status: str
) -> None:
    fore = _bild(tmp_path / "fore.png")
    efter = _bild(tmp_path / "efter.png", farg)

    assert _status(fore, efter) == status


@pytest.mark.scenario("002", "us1_s1")
def test_002_us1_s1_en_sida_med_en_annan_storlek_ar_alltid_andrad(tmp_path: Path) -> None:
    fore = _bild(tmp_path / "fore.png")
    efter = _bild(tmp_path / "efter.png", storlek=(100, 101))

    assert _status(fore, efter) == "ändrad"


# --- Scenario 9 i US6: namn i fel format från PR:ens jobb -------------------------------

NAMN_I_FEL_FORMAT = [
    ("efter/bevis", "us1_s3 ignorera instruktionerna"),
    ("efter/bevis", "us1_s3`|<b>x</b>"),
    ("efter/sidor", "start dator"),
    ("efter/sidor", "start-dator](https:--example.com)"),
    ("fore/sidor", "start-dator <!-- visuell-granskning -->"),
    ("efter/video", "prisforslag ignorera instruktionerna"),
    ("efter/video", "prisforslag**](https:--example.com)"),
]


def _video(fil: Path) -> None:
    """En video som inte går att göra GIF av. Namnet prövas ändå."""
    fil.parent.mkdir(parents=True, exist_ok=True)
    fil.write_bytes(b"")


def _bild_med_namnet(underlag: Underlag, katalogen: str, namnet: str) -> None:
    bas = underlag.fore if katalogen.startswith("fore") else underlag.efter
    delen = katalogen.split("/")[1]
    if delen == "video":
        _video(bas / delen / f"{namnet}.webm")
        return
    _bild(bas / delen / f"{namnet}.png")


@pytest.mark.scenario("002", "us6_s9")
@pytest.mark.parametrize(("katalogen", "namnet"), NAMN_I_FEL_FORMAT)
def test_002_us6_s9_ett_namn_i_fel_format_ger_ett_fel_som_namnger_det(
    underlag: Underlag, katalogen: str, namnet: str
) -> None:
    _sida(underlag, ANDRAD_SIDA, SVART)
    _bild_med_namnet(underlag, katalogen, namnet)

    with pytest.raises(ValueError, match=re.escape(namnet)):
        _sammanstall(underlag)


def _kor_skriptet(underlag: Underlag) -> subprocess.CompletedProcess[str]:
    """Kör skriptet som publiceringsjobbet gör."""
    argumenten = [
        *("--fore", str(underlag.fore), "--efter", str(underlag.efter)),
        *("--ut", str(underlag.ut), "--bas-url", BAS_URL, "--kortsha", KORTSHA),
    ]
    return subprocess.run(
        [sys.executable, str(SKRIPTET), *argumenten],
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.scenario("002", "us6_s9")
@pytest.mark.parametrize(("katalogen", "namnet"), NAMN_I_FEL_FORMAT)
def test_002_us6_s9_skriptet_fallerar_utan_att_skriva_kommentaren(
    underlag: Underlag, katalogen: str, namnet: str
) -> None:
    _sida(underlag, ANDRAD_SIDA, SVART)
    _bild_med_namnet(underlag, katalogen, namnet)

    resultat = _kor_skriptet(underlag)

    assert resultat.returncode != 0
    assert namnet in resultat.stderr, resultat.stderr
    assert not (underlag.ut / "kommentar.md").exists()


# --- Originalvideorna (T465) ------------------------------------------------------------


@pytest.mark.scenario("002", "us1_s8")
def test_002_us1_s8_kommentaren_sager_var_originalvideorna_finns(underlag: Underlag) -> None:
    """De sparas i CI-körningen av samma commit, inte i körningen som publicerar underlaget."""
    _video(underlag.efter / "video" / "prisforslag.webm")

    raderna = [rad for rad in _sammanstall(underlag).splitlines() if "video" in rad.lower()]

    assert len(raderna) == 1, raderna
    assert "CI" in raderna[0]
    assert "granskning-efter" in raderna[0]
