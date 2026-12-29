"""Bilderna från Sanity med uppspelade svar från bild-API:t (T102, T111, US4-3, FR-030,
research R20 *Ändring 2026-12-28*).

Ägarens beslut 2026-12-28 och genomförandet i T111, som testerna prövar:

- Varianterna följer de statiska bilderna: AVIF, WebP och JPEG i 640, 1 024, 1 600 och
  2 400 px, aldrig bredare än den beskurna bilden, beskurna till sidans format.
- Filnamnet är `<bildens namn>-<bredd>.<format>`, där bildens namn tar med formatet, till
  exempel `<bild-id>-16x9`, så att samma bild i 16:9 och 4:3 inte krockar. Bild-id:t är
  tillgångens id i Sanity utan prefix, storlek och ändelse: `image-<id>-2400x1600-jpg` ger
  `<id>`.
- En bild med redaktörens beskärning eller hotspot får också de första åtta tecknen av
  `nyckel()` i namnet, `<bild-id>-16x9-<nyckel[:8]>`, så att samma tillgång med olika utsnitt
  på olika sidor inte skriver över varandras varianter (förgranskningen av #218). Utan
  beskärning och hotspot är namnet `<bild-id>-16x9`.
- Väntan på AVIF är gemensam för hela bygget: alla bilder frågas först, och flera bilder utan
  AVIF väntar tillsammans högst `AVIF_VANTAN_SEKUNDER` (förgranskningen av #218).
- Bilderna hämtas från `https://cdn.sanity.io/images/<projekt>/production/<id>-<B>x<H>.<ext>`
  med `fit=crop`, `w` och `h`, redaktörens `crop` som `rect` i pixlar och hotspotens mitt som
  `crop=focalpoint&fp-x&fp-y`. WebP och JPEG hämtas med `fm`, AVIF med `auto=format` och en
  `Accept` som innehåller `image/avif`, eftersom `fm` inte tar `avif`.
- Ett svar på en AVIF-fråga som inte är `image/avif` sparas aldrig som AVIF, varken i katalogen
  eller i cachen. Bygget försöker igen en kort stund och bygger annars bilden utan AVIF med en
  varning (`::warning::`).
- Cachen är en katalog, som `actions/cache` sparar mellan körningarna av `publicera.yml`. En
  träff i cachen hämtar inte bilden igen.
- En bild smalare än 1 200 px ger en varning men stoppar inte bygget. Det gäller inte kundernas
  logotyper, som ger en varning när de är lägre än 96 px (ägarens beslut 2026-12-29, T388).
- Kundernas logotyper hämtas som WebP med PNG som reserv, utan AVIF och JPEG, i en enda bredd:
  640 px, eller originalets bredd om den är mindre (research R20 *Ändring 2026-12-29*).

Modulen `djpiggvar.innehall.adaptrar.bilder` har `sanitybild(falt, bildformat)`, som gör en bild
ur Sanitys bildfält och sidans format, och `hamta_bilder(bilder, projekt_id=, katalog=, cache=)`,
som lägger varianterna i katalogen. Den anropar `urllib.request.urlopen`, som testerna byter mot
ett låtsat bild-API, så inget når Sanity. Väntan mellan försöken görs med `time.sleep`, som
testerna byter mot en klocka som bara räknar, så att testerna inte väntar på riktigt.
"""

import importlib
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from email.message import Message
from pathlib import Path
from typing import Any

import pytest

PROJEKT = "abc123xy"
BILD_ID = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"
SMAL_ID = "f0e1d2c3b4a5968778695a4b3c2d1e0f98765432"
STOR = f"image-{BILD_ID}-2400x1600-jpg"
SMAL = f"image-{SMAL_ID}-640x480-jpg"
ALT = {"sv": "DJ Stig bakom DJ-bordet en sommarkväll med ljusslingor i taket"}
SEXTON_NIO = (16, 9)
FYRA_TRE = (4, 3)
FILFORMAT = ("avif", "webp", "jpg")
INNEHALLSTYP = {"jpg": "image/jpeg", "webp": "image/webp", "avif": "image/avif", "png": "image/png"}
BESKARNING = {
    "_type": "sanity.imageCrop",
    "top": 0.125,
    "bottom": 0.125,
    "left": 0.25,
    "right": 0.25,
}
"""Redaktörens beskärning av bilden 2400 × 1600: rutan 1 200 × 1 200 px från (600, 200)."""
HOTSPOT = {"_type": "sanity.imageHotspot", "x": 0.3, "y": 0.6, "height": 0.2, "width": 0.2}
VARNING = "::warning::"
MODULEN = "djpiggvar.innehall.adaptrar.bilder"


def _sanitybild(falt: dict[str, Any], bildformat: tuple[int, int] | None) -> Any:
    """Modulen läses in i testet, inte när testerna samlas, så att kravmatrisen kan samla dem
    innan modulen finns."""
    return importlib.import_module(MODULEN).sanitybild(falt, bildformat)


def _falt(tillgang: str, **extra: Any) -> dict[str, Any]:
    """Ett bildfält som Sanity har det, med beskärning och hotspot i `extra`."""
    return {
        "_type": "image",
        "asset": {"_type": "reference", "_ref": tillgang},
        "alt": ALT,
        **extra,
    }


@dataclass
class Bildsvar:
    """Ett svar från bild-API:t, med det som `urlopen` brukar ge."""

    innehall: bytes
    innehallstyp: str
    status: int = 200
    headers: Message = field(default_factory=Message)

    def __post_init__(self) -> None:
        self.headers["Content-Type"] = self.innehallstyp

    def getcode(self) -> int:
        return self.status

    def getheader(self, namn: str, standard: str | None = None) -> str | None:
        return self.headers.get(namn, standard)

    def info(self) -> Message:
        return self.headers

    def read(self) -> bytes:
        return self.innehall

    def __enter__(self) -> "Bildsvar":
        return self

    def __exit__(self, *_: object) -> None:
        return None


def _fragan(forfragan: urllib.request.Request) -> dict[str, str]:
    """Adressens parametrar, med det första värdet för varje."""
    parametrar = urllib.parse.parse_qs(urllib.parse.urlsplit(forfragan.full_url).query)
    return {namn: varden[0] for namn, varden in parametrar.items()}


def _vill_ha_avif(forfragan: urllib.request.Request) -> bool:
    return "image/avif" in str(forfragan.get_header("Accept", ""))


@dataclass
class LatsatBildApi:
    """Byter ut `urllib.request.urlopen` och svarar som Sanitys bild-API. Svaret är
    `<format>-<bredd>` i formatet som `fm` anger. En fråga med `auto=format` och en `Accept`
    med `image/avif` får WebP de första `webp_fore_avif` gångerna för samma adress, och
    sedan AVIF. Med `aldrig_avif` blir svaret alltid WebP. Med `med_utsnitt` slutar svaret
    med `-<rect>`, så att det syns vilket utsnitt en variant kommer från. Med `avif_bara_i`
    ger API:t AVIF bara i de bredderna och WebP i de andra."""

    webp_fore_avif: int = 0
    aldrig_avif: bool = False
    med_utsnitt: bool = False
    avif_bara_i: tuple[int, ...] | None = None
    anrop: list[urllib.request.Request] = field(default_factory=list)

    def __call__(self, forfragan: str | urllib.request.Request, **_: Any) -> Bildsvar:
        if isinstance(forfragan, str):
            forfragan = urllib.request.Request(forfragan)
        self.anrop.append(forfragan)
        filformat = self._filformat(forfragan)
        return Bildsvar(self._innehall(forfragan, filformat), INNEHALLSTYP[filformat])

    def _innehall(self, forfragan: urllib.request.Request, filformat: str) -> bytes:
        fragan = _fragan(forfragan)
        utsnitt = f"-{fragan.get('rect', '')}" if self.med_utsnitt else ""
        return f"{filformat}-{fragan.get('w', '')}{utsnitt}".encode()

    def _filformat(self, forfragan: urllib.request.Request) -> str:
        fragan = _fragan(forfragan)
        if fragan.get("fm"):
            return fragan["fm"]
        if _vill_ha_avif(forfragan) and self._avif_ar_klar(forfragan):
            return "avif"
        return "webp"

    def _avif_ar_klar(self, forfragan: urllib.request.Request) -> bool:
        if self.aldrig_avif or not self._har_avif_i_bredden(forfragan):
            return False
        tidigare = [a for a in self.anrop if a.full_url == forfragan.full_url]
        return len(tidigare) > self.webp_fore_avif

    def _har_avif_i_bredden(self, forfragan: urllib.request.Request) -> bool:
        if self.avif_bara_i is None:
            return True
        return int(_fragan(forfragan)["w"]) in self.avif_bara_i

    def fragorna(self) -> list[dict[str, str]]:
        return [_fragan(anrop) for anrop in self.anrop]

    def avif_fragorna(self) -> list[urllib.request.Request]:
        return [anrop for anrop in self.anrop if _fragan(anrop).get("auto") == "format"]


@dataclass
class Klocka:
    """Byter ut `time.sleep`, `time.monotonic` och `time.time`: att sova flyttar fram klockan
    utan att vänta."""

    nu: float = 1_000_000.0

    def sova(self, sekunder: float) -> None:
        self.nu += sekunder

    def tid(self) -> float:
        return self.nu


@pytest.fixture(autouse=True)
def klocka(monkeypatch: pytest.MonkeyPatch) -> Klocka:
    latsad = Klocka()
    monkeypatch.setattr(time, "sleep", latsad.sova)
    monkeypatch.setattr(time, "monotonic", latsad.tid)
    monkeypatch.setattr(time, "time", latsad.tid)
    return latsad


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> LatsatBildApi:
    latsat = LatsatBildApi()
    monkeypatch.setattr(urllib.request, "urlopen", latsat)
    return latsat


def _hamta(bildlista: list[Any], katalog: Path, cache: Path) -> Path:
    hamta_bilder = importlib.import_module(MODULEN).hamta_bilder
    hamta_bilder(bildlista, projekt_id=PROJEKT, katalog=katalog, cache=cache)
    return katalog


def _hamta_en(falt: dict[str, Any], bildformat: tuple[int, int], tmp_path: Path) -> Path:
    """Hämtar bilden i fältet till katalogen `bilder` med cachen `cache` i tmp_path."""
    return _hamta([_sanitybild(falt, bildformat)], tmp_path / "bilder", tmp_path / "cache")


def _filerna(katalog: Path) -> set[str]:
    return {fil.name for fil in katalog.iterdir() if fil.is_file()}


def _varianterna(namn: str, bredder: tuple[int, ...]) -> set[str]:
    return {f"{namn}-{bredd}.{filformat}" for bredd in bredder for filformat in FILFORMAT}


def _bredder_i(api: LatsatBildApi) -> set[tuple[int, int]]:
    return {(int(fragan["w"]), int(fragan["h"])) for fragan in api.fragorna()}


# --- Bildens namn och varianterna ---------------------------------------------------------------


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize(
    ("bildformat", "namn"),
    [(SEXTON_NIO, f"{BILD_ID}-16x9"), (FYRA_TRE, f"{BILD_ID}-4x3")],
    ids=["16x9", "4x3"],
)
def test_us4_s3_bildens_namn_ar_bild_id_och_formatet(
    bildformat: tuple[int, int], namn: str
) -> None:
    assert _sanitybild(_falt(STOR), bildformat).namn == namn


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize(
    ("bildformat", "varianterna"),
    [
        (SEXTON_NIO, _varianterna(f"{BILD_ID}-16x9", (640, 1024, 1600, 2400))),
        (FYRA_TRE, _varianterna(f"{BILD_ID}-4x3", (640, 1024, 1600))),
    ],
    ids=["16x9", "4x3"],
)
@pytest.mark.usefixtures("api")
def test_us4_s3_varianterna_finns_i_avif_webp_och_jpeg_i_de_bredder_bilden_racker_till(
    bildformat: tuple[int, int], varianterna: set[str], tmp_path: Path
) -> None:
    """Bilden 2400 × 1600 räcker till 2 400 px i 16:9 men bara till 2 133 px i 4:3."""
    assert _filerna(_hamta_en(_falt(STOR), bildformat, tmp_path)) == varianterna


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.usefixtures("api")
def test_us4_s3_ingen_variant_ar_bredare_an_den_beskurna_bilden(tmp_path: Path) -> None:
    """Redaktörens beskärning lämnar 1 200 × 1 200 px, som räcker till 1 200 px i 16:9."""
    bild = _sanitybild(_falt(STOR, crop=BESKARNING), SEXTON_NIO)
    katalog = _hamta([bild], tmp_path / "bilder", tmp_path / "cache")

    assert _filerna(katalog) == _varianterna(bild.namn, (640, 1024))


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.usefixtures("api")
def test_us4_s3_varianten_ar_bild_apits_svar_i_formatet(tmp_path: Path) -> None:
    katalog = _hamta_en(_falt(STOR), SEXTON_NIO, tmp_path)

    for filformat in FILFORMAT:
        fil = katalog / f"{BILD_ID}-16x9-640.{filformat}"
        assert fil.read_bytes() == f"{filformat}-640".encode()


# --- Frågorna till Sanitys bild-API --------------------------------------------------------------


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_bilden_hamtas_fran_sanitys_bild_api(api: LatsatBildApi, tmp_path: Path) -> None:
    _hamta_en(_falt(STOR), SEXTON_NIO, tmp_path)

    adresserna = {urllib.parse.urlsplit(anrop.full_url)[:3] for anrop in api.anrop}
    assert adresserna == {
        ("https", "cdn.sanity.io", f"/images/{PROJEKT}/production/{BILD_ID}-2400x1600.jpg")
    }


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize(
    ("bildformat", "storlekarna"),
    [
        (SEXTON_NIO, {(640, 360), (1024, 576), (1600, 900), (2400, 1350)}),
        (FYRA_TRE, {(640, 480), (1024, 768), (1600, 1200)}),
    ],
    ids=["16x9", "4x3"],
)
def test_us4_s3_bilden_beskars_till_sidans_format_med_bredd_och_hojd(
    bildformat: tuple[int, int],
    storlekarna: set[tuple[int, int]],
    api: LatsatBildApi,
    tmp_path: Path,
) -> None:
    _hamta_en(_falt(STOR), bildformat, tmp_path)

    assert _bredder_i(api) == storlekarna
    assert {fragan.get("fit") for fragan in api.fragorna()} == {"crop"}


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_redaktorens_beskarning_blir_rect_i_pixlar(
    api: LatsatBildApi, tmp_path: Path
) -> None:
    _hamta_en(_falt(STOR, crop=BESKARNING), SEXTON_NIO, tmp_path)

    assert {fragan.get("rect") for fragan in api.fragorna()} == {"600,200,1200,1200"}


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_hotspotens_mitt_blir_beskarningens_fokuspunkt(
    api: LatsatBildApi, tmp_path: Path
) -> None:
    _hamta_en(_falt(STOR, hotspot=HOTSPOT), SEXTON_NIO, tmp_path)

    for fragan in api.fragorna():
        assert fragan.get("crop") == "focalpoint"
        assert float(fragan["fp-x"]) == pytest.approx(0.3)
        assert float(fragan["fp-y"]) == pytest.approx(0.6)


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_webp_och_jpeg_hamtas_med_fm(api: LatsatBildApi, tmp_path: Path) -> None:
    _hamta_en(_falt(STOR), SEXTON_NIO, tmp_path)

    assert {fragan["fm"] for fragan in api.fragorna() if "fm" in fragan} == {"webp", "jpg"}


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_avif_hamtas_med_auto_format_och_accept_image_avif(
    api: LatsatBildApi, tmp_path: Path
) -> None:
    """Sanitys `fm` tar inte `avif`, så AVIF fås bara med `auto=format`."""
    _hamta_en(_falt(STOR), SEXTON_NIO, tmp_path)

    avif_fragorna = api.avif_fragorna()
    assert avif_fragorna, "ingen fråga med auto=format"
    assert all(_vill_ha_avif(fragan) for fragan in avif_fragorna)
    assert "avif" not in {fragan.get("fm") for fragan in api.fragorna()}


# --- AVIF som inte är klar -----------------------------------------------------------------------


def _avif_filerna(katalog: Path) -> set[str]:
    return {namn for namn in _filerna(katalog) if namn.endswith(".avif")}


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_avif_hamtas_igen_nar_svaret_annu_inte_ar_avif(
    api: LatsatBildApi, tmp_path: Path
) -> None:
    """De första svaren kan vara WebP medan Sanity tar fram AVIF."""
    api.webp_fore_avif = 1

    katalog = _hamta_en(_falt(STOR), SEXTON_NIO, tmp_path)

    assert (katalog / f"{BILD_ID}-16x9-640.avif").read_bytes() == b"avif-640"


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_utan_avif_fran_sanity_byggs_bilden_med_webp_och_jpeg(
    api: LatsatBildApi, tmp_path: Path
) -> None:
    api.aldrig_avif = True

    katalog = _hamta_en(_falt(STOR), SEXTON_NIO, tmp_path)

    namn = f"{BILD_ID}-16x9"
    assert _filerna(katalog) == {
        f"{namn}-{bredd}.{filformat}"
        for bredd in (640, 1024, 1600, 2400)
        for filformat in ("webp", "jpg")
    }


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_utan_avif_forsoker_bygget_igen_innan_det_ger_upp(
    api: LatsatBildApi, tmp_path: Path
) -> None:
    api.aldrig_avif = True

    _hamta_en(_falt(STOR), SEXTON_NIO, tmp_path)

    forsta_adressen = api.avif_fragorna()[0].full_url
    assert len([a for a in api.avif_fragorna() if a.full_url == forsta_adressen]) > 1


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_utan_avif_ger_bygget_en_varning_om_bilden(
    api: LatsatBildApi, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    api.aldrig_avif = True

    _hamta_en(_falt(STOR), SEXTON_NIO, tmp_path)

    varningarna = [rad for rad in capsys.readouterr().out.splitlines() if VARNING in rad]
    assert [rad for rad in varningarna if BILD_ID in rad], varningarna


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_ett_svar_som_inte_ar_avif_sparas_inte_som_avif_i_cachen(
    api: LatsatBildApi, tmp_path: Path
) -> None:
    """Nästa bygge med samma cache hämtar AVIF när Sanity har tagit fram den."""
    bild = _sanitybild(_falt(STOR), SEXTON_NIO)
    api.aldrig_avif = True
    _hamta([bild], tmp_path / "forsta", tmp_path / "cache")

    api.aldrig_avif = False
    katalog = _hamta([bild], tmp_path / "andra", tmp_path / "cache")

    assert (katalog / f"{BILD_ID}-16x9-640.avif").read_bytes() == b"avif-640"


# --- Cachen --------------------------------------------------------------------------------------


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_en_traff_i_cachen_hamtar_inte_bilden_igen(
    api: LatsatBildApi, tmp_path: Path
) -> None:
    bild = _sanitybild(_falt(STOR), SEXTON_NIO)
    forsta = _hamta([bild], tmp_path / "forsta", tmp_path / "cache")
    api.anrop.clear()

    andra = _hamta([bild], tmp_path / "andra", tmp_path / "cache")

    assert api.anrop == []
    assert _innehallet(andra) == _innehallet(forsta)


def _innehallet(katalog: Path) -> dict[str, bytes]:
    return {fil.name: fil.read_bytes() for fil in katalog.iterdir() if fil.is_file()}


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_en_andrad_beskarning_hamtas_igen(api: LatsatBildApi, tmp_path: Path) -> None:
    """Redaktörens nya beskärning ska synas, fast tillgången är densamma."""
    _hamta([_sanitybild(_falt(STOR), SEXTON_NIO)], tmp_path / "forsta", tmp_path / "cache")
    api.anrop.clear()

    beskuren = _sanitybild(_falt(STOR, crop=BESKARNING), SEXTON_NIO)
    _hamta([beskuren], tmp_path / "andra", tmp_path / "cache")

    assert {fragan.get("rect") for fragan in api.fragorna()} == {"600,200,1200,1200"}


# --- En smal bild --------------------------------------------------------------------------------


def _varningarna_om(bild_id: str, utdata: str) -> list[str]:
    return [rad for rad in utdata.splitlines() if VARNING in rad and bild_id in rad]


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.usefixtures("api")
def test_us4_s3_en_bild_smalare_an_1200_px_ger_en_varning(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _hamta_en(_falt(SMAL), FYRA_TRE, tmp_path)

    assert _varningarna_om(SMAL_ID, capsys.readouterr().out)


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.usefixtures("api")
def test_us4_s3_en_bild_smalare_an_1200_px_stoppar_inte_bygget(tmp_path: Path) -> None:
    katalog = _hamta_en(_falt(SMAL), FYRA_TRE, tmp_path)

    assert _filerna(katalog) == _varianterna(f"{SMAL_ID}-4x3", (640,))


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.usefixtures("api")
def test_us4_s3_en_bred_bild_ger_ingen_varning(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _hamta_en(_falt(STOR), SEXTON_NIO, tmp_path)

    assert VARNING not in capsys.readouterr().out


# --- En bild smalare än alla bredder -------------------------------------------------------------

SMALARE_ID = "0a1b2c3d4e5f60718293a4b5c6d7e8f901234567"
SMALARE = f"image-{SMALARE_ID}-500x400-jpg"
"""En bild som bara räcker till 500 px i 4:3, smalare än den minsta bredden 640 px."""


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_en_bild_smalare_an_640_px_far_en_variant_i_sin_egen_bredd(
    api: LatsatBildApi, tmp_path: Path
) -> None:
    """Ingen variant skalas upp, men bilden visas ändå (implementerarens gren i T111)."""
    katalog = _hamta_en(_falt(SMALARE), FYRA_TRE, tmp_path)

    assert _filerna(katalog) == _varianterna(f"{SMALARE_ID}-4x3", (500,))
    assert _bredder_i(api) == {(500, 375)}


# --- Fokuspunkten i en beskuren bild -------------------------------------------------------------


def _hotspot(x: float, y: float) -> dict[str, Any]:
    return {**HOTSPOT, "x": x, "y": y}


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize(
    ("hotspot", "fokus"),
    [
        (_hotspot(0.375, 0.5), (0.25, 0.5)),
        (_hotspot(0.1, 0.95), (0.0, 1.0)),
    ],
    ids=["inom_beskarningen", "utanfor_beskarningen"],
)
def test_us4_s3_fokuspunkten_ar_hotspotens_mitt_i_redaktorens_beskarning(
    hotspot: dict[str, Any], fokus: tuple[float, float], api: LatsatBildApi, tmp_path: Path
) -> None:
    """Beskärningen är rutan 1 200 × 1 200 px från (600, 200) i bilden 2400 × 1600. Hotspoten
    (0,375; 0,5) är punkten (900, 800), som är (0,25; 0,5) av rutan. En hotspot utanför rutan
    hamnar på rutans kant."""
    _hamta_en(_falt(STOR, crop=BESKARNING, hotspot=hotspot), SEXTON_NIO, tmp_path)

    fokuspunkterna = {(float(f["fp-x"]), float(f["fp-y"])) for f in api.fragorna()}
    assert list(fokuspunkterna) == [pytest.approx(fokus)]


# --- Kundernas logotyper -------------------------------------------------------------------------

LOGO_ID = "9f8e7d6c5b4a39281706f5e4d3c2b1a098765432"
LOGOTYP = f"image-{LOGO_ID}-2000x500-png"
"""En logotyp i proportionerna 4:1, bredare än 640 px."""
LOGOTYPENS_FORMAT = ("webp", "png")
HELA_BILDEN = None
"""Bildformatet för en bild som visas hel, utan beskärning: kundernas logotyper i fakta
(huvudagentens beslut inom T111 och R20)."""


def _logotypen(tillgang: str = LOGOTYP, **extra: Any) -> Any:
    return _sanitybild(_falt(tillgang, **extra), HELA_BILDEN)


def _logotyp_med_storlek(storlek: str, andelse: str = "png") -> Any:
    return _logotypen(f"image-{LOGO_ID}-{storlek}-{andelse}")


def _hamta_logotypen(logotypen: Any, tmp_path: Path) -> Path:
    return _hamta([logotypen], tmp_path / "bilder", tmp_path / "cache")


def _logotypens_varianter(bredd: int) -> set[str]:
    return {f"{LOGO_ID}-{bredd}.{filformat}" for filformat in LOGOTYPENS_FORMAT}


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_logotypens_namn_ar_bild_id_utan_format() -> None:
    assert _logotypen().namn == LOGO_ID


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize(
    ("storlek", "bredd"),
    [("2000x500", 640), ("640x160", 640), ("500x125", 500)],
    ids=["bredare", "precis_640", "smalare"],
)
@pytest.mark.parametrize("andelse", ["png", "webp"])
@pytest.mark.usefixtures("api")
def test_us4_s3_logotypen_finns_som_webp_och_png_i_hogst_640_px(
    andelse: str, storlek: str, bredd: int, tmp_path: Path
) -> None:
    """En enda bredd, och aldrig bredare än originalet."""
    katalog = _hamta_logotypen(_logotyp_med_storlek(storlek, andelse), tmp_path)

    assert _filerna(katalog) == _logotypens_varianter(bredd)


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_logotypen_hamtas_med_fm_utan_fraga_efter_avif(
    api: LatsatBildApi, tmp_path: Path
) -> None:
    """Bygget väntar inte på AVIF för en bild som visas 32 px hög."""
    _hamta_logotypen(_logotypen(), tmp_path)

    assert {fragan.get("fm") for fragan in api.fragorna()} == set(LOGOTYPENS_FORMAT)


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize("storlek", ["800x200", "384x96"], ids=["smal", "precis_96_hog"])
@pytest.mark.usefixtures("api")
def test_us4_s3_en_logotyp_smalare_an_1200_px_ger_ingen_varning(
    storlek: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _hamta_logotypen(_logotyp_med_storlek(storlek), tmp_path)

    assert VARNING not in capsys.readouterr().out


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.usefixtures("api")
def test_us4_s3_en_logotyp_lagre_an_96_px_ger_en_varning_om_hojden(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Logotypen är bredare än 1 200 px, så varningen gäller bara höjden."""
    _hamta_logotypen(_logotyp_med_storlek("1300x95"), tmp_path)

    varningarna = _varningarna_om(LOGO_ID, capsys.readouterr().out)
    assert ["96 px" in varningen for varningen in varningarna] == [True], varningarna


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_logotypen_hamtas_hel_utan_beskarning(api: LatsatBildApi, tmp_path: Path) -> None:
    """En logotyp visas hel, också när redaktören har beskurit den eller satt en hotspot:
    bara bredden och `fit=max`, som aldrig skalar upp."""
    logotypen = _logotypen(crop=BESKARNING, hotspot=HOTSPOT)

    _hamta([logotypen], tmp_path / "bilder", tmp_path / "cache")

    assert {int(fragan["w"]) for fragan in api.fragorna()} == {640}
    assert {fragan.get("fit") for fragan in api.fragorna()} == {"max"}
    assert _beskarningens_parametrar(api) == set()


def _beskarningens_parametrar(api: LatsatBildApi) -> set[str]:
    beskarning = {"h", "rect", "crop", "fp-x", "fp-y"}
    return {namn for fragan in api.fragorna() for namn in fragan if namn in beskarning}


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_logotypens_namn_andras_inte_av_beskarning_eller_hotspot() -> None:
    """Logotypen visas hel, så redaktörens utsnitt påverkar varken bilden eller namnet."""
    assert _logotypen(crop=BESKARNING, hotspot=HOTSPOT).namn == LOGO_ID


# --- Samma tillgång med olika utsnitt ------------------------------------------------------------

UTSNITTEN = {
    "beskuren": {"crop": BESKARNING},
    "hotspot": {"hotspot": HOTSPOT},
    "beskuren_med_hotspot": {"crop": BESKARNING, "hotspot": HOTSPOT},
}
"""Redaktörens utsnitt av bilden 2400 × 1600, som var och ett ger bilden ett eget namn."""


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize("utsnitt", UTSNITTEN.values(), ids=UTSNITTEN.keys())
def test_us4_s3_en_bild_med_utsnitt_har_nyckeln_i_namnet(utsnitt: dict[str, Any]) -> None:
    bild = _sanitybild(_falt(STOR, **utsnitt), SEXTON_NIO)

    assert bild.namn == f"{BILD_ID}-16x9-{bild.nyckel()[:8]}"


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_samma_tillgang_med_olika_utsnitt_far_olika_namn() -> None:
    utan_utsnitt = _sanitybild(_falt(STOR), SEXTON_NIO).namn
    namnen = [_sanitybild(_falt(STOR, **u), SEXTON_NIO).namn for u in UTSNITTEN.values()]

    assert len({utan_utsnitt, *namnen}) == len(UTSNITTEN) + 1


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_samma_tillgang_med_olika_beskarning_ger_var_sin_uppsattning_varianter(
    api: LatsatBildApi, tmp_path: Path
) -> None:
    """Hela bilden räcker till 2 400 px och den beskurna till 1 200 px. Båda finns i katalogen,
    var och en under sitt eget namn och med sitt eget utsnitt."""
    api.med_utsnitt = True
    hela = _sanitybild(_falt(STOR), SEXTON_NIO)
    beskuren = _sanitybild(_falt(STOR, crop=BESKARNING), SEXTON_NIO)

    katalog = _hamta([hela, beskuren], tmp_path / "bilder", tmp_path / "cache")

    assert _filerna(katalog) == (
        _varianterna(f"{BILD_ID}-16x9", (640, 1024, 1600, 2400))
        | _varianterna(beskuren.namn, (640, 1024))
    )
    assert (katalog / f"{BILD_ID}-16x9-640.jpg").read_bytes() == b"jpg-640-"
    assert (katalog / f"{beskuren.namn}-640.jpg").read_bytes() == b"jpg-640-600,200,1200,1200"


# --- Väntan på AVIF är gemensam för bygget -------------------------------------------------------


def _avif_vantan_sekunder() -> int:
    return int(importlib.import_module(MODULEN).AVIF_VANTAN_SEKUNDER)


@dataclass
class ForstaVantan:
    """Byter ut `time.sleep` och minns vilka tillgångar som hade frågats efter AVIF när bygget
    väntade första gången. Väntan räknas på den låtsade klockan."""

    api: LatsatBildApi
    klocka: Klocka
    fragade: set[str] | None = None

    def sova(self, sekunder: float) -> None:
        if self.fragade is None:
            self.fragade = {_tillgangen(a) for a in self.api.avif_fragorna()}
        self.klocka.sova(sekunder)


def _tillgangen(forfragan: urllib.request.Request) -> str:
    return urllib.parse.urlsplit(forfragan.full_url).path.rsplit("/", 1)[-1]


@pytest.fixture
def forsta_vantan(
    api: LatsatBildApi, klocka: Klocka, monkeypatch: pytest.MonkeyPatch
) -> ForstaVantan:
    api.aldrig_avif = True
    vantan = ForstaVantan(api, klocka)
    monkeypatch.setattr(time, "sleep", vantan.sova)
    return vantan


def _tva_bilder_utan_avif(tmp_path: Path) -> None:
    bilderna = [_sanitybild(_falt(STOR), SEXTON_NIO), _sanitybild(_falt(SMAL), FYRA_TRE)]
    _hamta(bilderna, tmp_path / "bilder", tmp_path / "cache")


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.usefixtures("forsta_vantan")
def test_us4_s3_flera_bilder_utan_avif_vantar_tillsammans_hogst_avif_vantan(
    klocka: Klocka, tmp_path: Path
) -> None:
    borjan = klocka.nu

    _tva_bilder_utan_avif(tmp_path)

    assert klocka.nu - borjan <= _avif_vantan_sekunder()


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_alla_bilder_fragas_efter_avif_innan_bygget_vantar(
    forsta_vantan: ForstaVantan, tmp_path: Path
) -> None:
    _tva_bilder_utan_avif(tmp_path)

    assert forsta_vantan.fragade == {f"{BILD_ID}-2400x1600.jpg", f"{SMAL_ID}-640x480.jpg"}


# --- AVIF i bara några av bredderna --------------------------------------------------------------


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_med_avif_i_bara_nagra_bredder_byggs_bilden_utan_avif(
    api: LatsatBildApi, tmp_path: Path
) -> None:
    """Webbläsaren väljer format före bredd. En AVIF bara i 640 px skulle skalas upp på en
    stor skärm, så bilden byggs utan AVIF (T111: "bygger annars utan AVIF för den bilden")."""
    api.avif_bara_i = (640,)

    katalog = _hamta_en(_falt(STOR), SEXTON_NIO, tmp_path)

    assert _filerna(katalog) == {
        f"{BILD_ID}-16x9-{bredd}.{filformat}"
        for bredd in (640, 1024, 1600, 2400)
        for filformat in ("webp", "jpg")
    }


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_med_avif_i_bara_nagra_bredder_varnar_bygget_om_bilden(
    api: LatsatBildApi, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    api.avif_bara_i = (640,)

    _hamta_en(_falt(STOR), SEXTON_NIO, tmp_path)

    assert _varningarna_om(BILD_ID, capsys.readouterr().out)


def _avif_bredder_som_hamtades(api: LatsatBildApi) -> set[int]:
    return {int(_fragan(anrop)["w"]) for anrop in api.avif_fragorna()}


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_avif_som_blev_klar_hamtas_inte_igen_i_nasta_bygge(
    api: LatsatBildApi, tmp_path: Path
) -> None:
    """AVIF i 640 px blev klar i första bygget och ligger i cachen. När Sanity har tagit fram
    resten hämtar nästa bygge bara de andra bredderna, och bilden får AVIF i alla."""
    bild = _sanitybild(_falt(STOR), SEXTON_NIO)
    api.avif_bara_i = (640,)
    _hamta([bild], tmp_path / "forsta", tmp_path / "cache")

    api.avif_bara_i = None
    api.anrop.clear()
    katalog = _hamta([bild], tmp_path / "andra", tmp_path / "cache")

    assert _avif_bredder_som_hamtades(api) == {1024, 1600, 2400}
    assert _avif_filerna(katalog) == {
        f"{BILD_ID}-16x9-{bredd}.avif" for bredd in (640, 1024, 1600, 2400)
    }
