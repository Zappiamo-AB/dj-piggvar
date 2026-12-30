"""Studios valideringsregler på påhittade dokument (T155, research R31,
contracts/innehallsmodell.md).

Dokumenten ligger i `tests/data/sanity/`: `giltiga.ndjson` ska godkännas och `ogiltiga.ndjson`
har ett fel per dokument. Valideringen körs med kommandot `validera` i `cms/`
(`npm --prefix cms run --silent validera -- <fil>`), som prövar dokumenten mot schemat i `cms/`
utan inloggning och skriver resultatet som `sanity documents validate --format ndjson`: en rad
per dokument med fel, med `documentId` och `markers`, där varje markering har `path` och
`level`. Kommandot avslutas med status 0 när inget dokument har fel. Kommandot kräver
Studios paket, som installeras med `npm ci --prefix cms`.

Länkarna i begränsad rik text får gå till sajten (börja med `/`, men inte `//`), till
`https://` och till `mailto:`. Studio och bygget följer samma regel (contracts/innehallsmodell.md,
*Begränsad rik text*).

SVG går inte att använda i något bildfält, och en logotyp är PNG eller WebP. En logotyp lägre
än 96 px ger en varning, och varningen vid 1 200 px gäller inte logotyper (T388, ägarens beslut
2026-12-29, contracts/innehallsmodell.md, *Bild* och *fakta*).

En DJ och en fråga måste ha en ordning, och 0 är en giltig ordning (T405).

En DJ:s namn får ha högst 47 tecken (T412). Att namnet är unikt prövas i
`test_studions_unika_varden.py`, eftersom kommandot `validera` inte ställer frågor till ett dataset.
"""

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

ROT = Path(__file__).resolve().parents[2]
CMS = ROT / "cms"
DOKUMENTEN = ROT / "tests" / "data" / "sanity"
FAKTAN = CMS / "schemas" / "fakta.ts"

Sokvagar = dict[str, list[list[Any]]]
"""Sökvägarna till de markerade fälten per dokument."""
Texter = dict[str, list[str]]
"""Texterna som redigeraren ser vid fälten med fel, per dokument."""


@dataclass(frozen=True)
class Resultat:
    """Valideringens slutstatus, och felen och varningarna per dokument."""

    status: int
    fel: Sokvagar
    varningar: Sokvagar
    feltexter: Texter

    def sokvagar(self, dokument: str) -> list[list[Any]]:
        """Sökvägarna till fälten med fel i dokumentet."""
        return self.fel.get(dokument, [])


def _nivans_sokvagar(rad: dict[str, Any], niva: str) -> list[list[Any]]:
    return [list(m["path"]) for m in rad.get("markers", []) if m.get("level") == niva]


def _raderna(utdata: str) -> list[dict[str, Any]]:
    return [json.loads(rad) for rad in utdata.splitlines() if rad.startswith("{")]


def _per_dokument(utdata: str, niva: str) -> Sokvagar:
    markerade = {rad["documentId"]: _nivans_sokvagar(rad, niva) for rad in _raderna(utdata)}
    return {dokument: sokvagar for dokument, sokvagar in markerade.items() if sokvagar}


def _felens_texter(rad: dict[str, Any]) -> list[str]:
    return [m["message"] for m in rad.get("markers", []) if m.get("level") == "error"]


def _validera(filnamn: str) -> Resultat:
    npm = shutil.which("npm")
    assert npm is not None, "npm saknas"
    assert (CMS / "package.json").exists(), "cms/ saknas, och med den kommandot validera"
    assert (CMS / "node_modules").is_dir(), "cms/node_modules saknas: kör npm ci --prefix cms"
    kommando = [npm, "--prefix", str(CMS), "run", "--silent", "validera", "--"]
    korning = subprocess.run(
        [*kommando, str(DOKUMENTEN / filnamn)], capture_output=True, text=True, check=False
    )
    return Resultat(
        korning.returncode,
        fel=_per_dokument(korning.stdout, "error"),
        varningar=_per_dokument(korning.stdout, "warning"),
        feltexter={rad["documentId"]: _felens_texter(rad) for rad in _raderna(korning.stdout)},
    )


@pytest.fixture(scope="module")
def giltiga() -> Resultat:
    return _validera("giltiga.ndjson")


@pytest.fixture(scope="module")
def ogiltiga() -> Resultat:
    resultat = _validera("ogiltiga.ndjson")
    assert resultat.fel, "valideringen gav inga fel för ogiltiga.ndjson"
    return resultat


def _har_fel_i(resultat: Resultat, dokument: str, falt: str) -> bool:
    """Sant när dokumentet har ett fel i fältet eller i något under det."""
    return any(sokvag[:1] == [falt] for sokvag in resultat.sokvagar(dokument))


def test_giltiga_dokument_godkanns(giltiga: Resultat) -> None:
    assert giltiga.fel == {}
    assert giltiga.status == 0


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_alternativtext_kravs(ogiltiga: Resultat) -> None:
    sokvagar = ogiltiga.sokvagar("dj-utan-alternativtext")

    assert [s for s in sokvagar if s[:1] == ["foto"] and "alt" in s], sokvagar


@pytest.mark.scenario("001", "us5_s4")
@pytest.mark.parametrize(
    ("dokument", "falt"), [("omdome-utan-kalla", "kalla"), ("omdome-utan-datum", "datum")]
)
def test_us5_s4_omdome_kraver_kalla_och_datum(ogiltiga: Resultat, dokument: str, falt: str) -> None:
    assert _har_fel_i(ogiltiga, dokument, falt), ogiltiga.sokvagar(dokument)


def test_fr037_mix_fran_en_otillaten_vard_underkanns(ogiltiga: Resultat) -> None:
    sokvagar = ogiltiga.sokvagar("dj-mix-fran-otillaten-vard")

    assert [s for s in sokvagar if s[:1] == ["mixar"] and s[-1:] == ["url"]], sokvagar


@pytest.mark.parametrize(
    "dokument",
    [
        pytest.param("dj-lank-med-tel", id="tel"),
        pytest.param("dj-relativ-lank-utan-snedstreck", id="relativ_utan_snedstreck"),
        pytest.param("dj-relativ-lank-med-punkt", id="relativ_med_punkt"),
        pytest.param("dj-lank-till-annan-vard", id="annan_vard"),
    ],
)
def test_en_lank_som_bygget_inte_godkanner_underkanns(ogiltiga: Resultat, dokument: str) -> None:
    """Bygget godkänner bara länkar till sajten, `https` och `mailto`, så Studio ska inte
    godkänna `tel:`, en relativ adress som inte börjar med `/` eller `//värd`, som går till en
    annan värd."""
    sokvagar = ogiltiga.sokvagar(dokument)

    assert [s for s in sokvagar if s[:1] == ["presentation"] and s[-1:] == ["href"]], sokvagar


def test_en_lank_till_sajten_godkanns(giltiga: Resultat) -> None:
    assert giltiga.sokvagar("dj-lank-pa-sajten") == []


# --- Ordningen (T405) ----------------------------------------------------------------------------


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize("dokument", ["dj-utan-ordning", "fraga-utan-ordning"])
def test_us4_s5_en_dj_eller_fraga_utan_ordning_underkanns(
    ogiltiga: Resultat, dokument: str
) -> None:
    assert ogiltiga.sokvagar(dokument) == [["ordning"]]


@pytest.mark.parametrize("dokument", ["dj-ordning-0", "fraga-ordning-0"])
def test_ordningen_0_godkanns(giltiga: Resultat, dokument: str) -> None:
    assert giltiga.sokvagar(dokument) == []


# --- Namnets längd (T412) ------------------------------------------------------------------------


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_en_dj_med_48_tecken_i_namnet_underkanns(ogiltiga: Resultat) -> None:
    """Texten står i contracts/innehallsmodell.md, *Vad bygget hämtar*."""
    assert ogiltiga.sokvagar("dj-namn-48-tecken") == [["namn"]]
    assert ogiltiga.feltexter["dj-namn-48-tecken"] == ["Högst 47 tecken, nu 48."]


def test_en_dj_med_47_tecken_i_namnet_godkanns(giltiga: Resultat) -> None:
    assert giltiga.sokvagar("dj-namn-47-tecken") == []


# --- Bildernas format och storlek (T388) ---------------------------------------------------------


def _kundens_logotyp(kund: str) -> list[Any]:
    """Sökvägen till logotypen hos kunden med nyckeln `kund` i faktan."""
    return ["kunder", {"_key": kund}, "logotyp"]


def _finns_under(sokvagar: list[list[Any]], falt: list[Any]) -> bool:
    """Sant när fältet eller något under det är markerat."""
    return any(sokvag[: len(falt)] == falt for sokvag in sokvagar)


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize(
    ("dokument", "falt"),
    [
        pytest.param("dj-foto-i-svg", ["foto"], id="foto"),
        pytest.param("om-oss", ["bild"], id="sidans_bild"),
        pytest.param("om-oss", ["sektioner", {"_key": "s1"}, "bild"], id="sektionens_bild"),
        pytest.param("fakta", _kundens_logotyp("svg"), id="logotyp"),
    ],
)
def test_us4_s3_svg_i_ett_bildfalt_underkanns(
    ogiltiga: Resultat, dokument: str, falt: list[Any]
) -> None:
    assert _finns_under(ogiltiga.sokvagar(dokument), falt), ogiltiga.sokvagar(dokument)


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_en_logotyp_i_jpeg_underkanns(ogiltiga: Resultat) -> None:
    sokvagar = ogiltiga.sokvagar("fakta")

    assert _finns_under(sokvagar, _kundens_logotyp("jpeg")), sokvagar


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_bara_en_logotyp_lagre_an_96_px_ger_en_varning(giltiga: Resultat) -> None:
    """Logotyperna i PNG och WebP är smalare än 1 200 px, och en är precis 96 px hög."""
    varningar = giltiga.varningar.get("fakta", [])
    varnade = [k for k in ("png", "webp", "lag") if _finns_under(varningar, _kundens_logotyp(k))]

    assert varnade == ["lag"]


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_ett_foto_smalare_an_1200_px_ger_en_varning(giltiga: Resultat) -> None:
    varningar = giltiga.varningar.get("dj-smalt-foto", [])

    assert _finns_under(varningar, ["foto"]), varningar


def test_logotypens_hjalptext_ber_om_en_version_for_mork_bakgrund() -> None:
    """Hjälptexten syns inte i valideringen, så den läses ur schemat, utan kommentarerna."""
    rader = FAKTAN.read_text(encoding="utf-8").splitlines()
    schemat = " ".join(rad for rad in rader if not rad.lstrip().startswith("//"))

    assert "mörk bakgrund" in schemat
