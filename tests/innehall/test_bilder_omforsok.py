"""Tillfälliga fel från Sanitys bild-API stoppar inte publiceringen (T387, US4-3, research R20).

Ägarens beslut 2026-12-28, som testerna prövar:

- WebP och JPEG hämtas högst 3 gånger, med `MELLAN_FORSOKEN_SEKUNDER` mellan försöken.
- HTTP 5xx, 429, tidsgräns och nätverksfel (`URLError`) görs om. 404 och andra 4xx fallerar
  direkt.
- Nätverksfel betyder alla fel från anslutningen, också när svaret läses (`OSError` och
  `http.client.HTTPException`, ägarens beslut efter förgranskningen av #222).
- Bygget fallerar med det sista felet och bildens namn.
- Ett HTTP-fel, en tidsgräns eller ett nätverksfel på en fråga efter AVIF räknas som att AVIF
  inte är klar än. Felet syns bara i den befintliga varningen om bredder som saknar AVIF, utan
  egna rader i loggen.

`hamta_bilder` anropar `urllib.request.urlopen`, som testerna byter mot ett låtsat bild-API som
fallerar de första gångerna en adress frågas. Väntan görs med `time.sleep`, som testerna byter
mot en klocka som bara räknar.
"""

import http
import http.client
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from email.message import Message
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.innehall.adaptrar import bilder

PROJEKT = "abc123xy"
BILD_ID = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"
STOR = f"image-{BILD_ID}-2400x1600-jpg"
NAMNET = f"{BILD_ID}-16x9"
"""Bildens namn för tillgången `STOR` i 16:9, utan beskärning och hotspot."""
SEXTON_NIO = (16, 9)
INNEHALLSTYP = {"jpg": "image/jpeg", "webp": "image/webp", "avif": "image/avif"}
VARNING = "::warning::"
HOGST_FORSOK = 3
ALLTID = 1_000
"""Fler fel än bygget någonsin försöker: frågan lyckas aldrig."""

Felet = Callable[[str], Exception]
"""Gör felet som bild-API:t ger för adressen."""


def _http_fel(status: int) -> Felet:
    def felet(adress: str) -> Exception:
        fras = http.HTTPStatus(status).phrase
        return urllib.error.HTTPError(adress, status, fras, Message(), None)

    return felet


def _tidsgrans(_adress: str) -> Exception:
    return TimeoutError("timed out")


def _tidsgrans_vid_anslutningen(_adress: str) -> Exception:
    return urllib.error.URLError(TimeoutError("timed out"))


def _natverksfel(_adress: str) -> Exception:
    return urllib.error.URLError("nätet är nere")


class FelVidLasningen(Exception):
    """Låter `urlopen` lyckas, och felet `fel` kastas först när svaret läses med `read()`."""

    def __init__(self, fel: Exception) -> None:
        super().__init__(str(fel))
        self.fel = fel


def _anslutningen_aterstalls(_adress: str) -> Exception:
    return ConnectionResetError(54, "Connection reset by peer")


def _anslutningen_stangs_fore_svaret(_adress: str) -> Exception:
    return http.client.RemoteDisconnected("Remote end closed connection without response")


def _anslutningen_aterstalls_vid_lasningen(adress: str) -> Exception:
    return FelVidLasningen(_anslutningen_aterstalls(adress))


def _ofullstandigt_svar_vid_lasningen(_adress: str) -> Exception:
    return FelVidLasningen(http.client.IncompleteRead(b"jpg", 1_000))


NATVERKSFEL_FRAN_ANSLUTNINGEN = {
    "anslutningen_aterstalls": _anslutningen_aterstalls,
    "anslutningen_stangs_fore_svaret": _anslutningen_stangs_fore_svaret,
    "anslutningen_aterstalls_vid_lasningen": _anslutningen_aterstalls_vid_lasningen,
    "ofullstandigt_svar_vid_lasningen": _ofullstandigt_svar_vid_lasningen,
}
"""Fel från anslutningen som urllib inte gör om till `URLError`, när svaret hämtas eller läses."""


TILLFALLIGA_FEL = {
    "500": _http_fel(500),
    "502": _http_fel(502),
    "503": _http_fel(503),
    "429": _http_fel(429),
    "tidsgrans": _tidsgrans,
    "natverksfel": _natverksfel,
    **NATVERKSFEL_FRAN_ANSLUTNINGEN,
}
"""Felen som görs om."""
FEL_SOM_INTE_GORS_OM = {"404": _http_fel(404), "400": _http_fel(400), "403": _http_fel(403)}
AVIF_FEL = {
    "500": _http_fel(500),
    "429": _http_fel(429),
    "404": _http_fel(404),
    "tidsgrans": _tidsgrans,
    "tidsgrans_vid_anslutningen": _tidsgrans_vid_anslutningen,
    **NATVERKSFEL_FRAN_ANSLUTNINGEN,
}
"""HTTP-fel, tidsgränser och nätverksfel på en fråga efter AVIF."""


@dataclass
class Bildsvar:
    """Ett svar från bild-API:t, med det som `urlopen` brukar ge. Med `fel_vid_lasningen`
    fallerar `read()` med det felet, som när anslutningen stängs mitt i svaret."""

    innehall: bytes
    innehallstyp: str
    headers: Message = field(default_factory=Message)
    fel_vid_lasningen: Exception | None = None

    def __post_init__(self) -> None:
        self.headers["Content-Type"] = self.innehallstyp

    def read(self) -> bytes:
        if self.fel_vid_lasningen is not None:
            raise self.fel_vid_lasningen
        return self.innehall

    def __enter__(self) -> "Bildsvar":
        return self

    def __exit__(self, *_: object) -> None:
        return None


def _fragan(forfragan: urllib.request.Request) -> dict[str, str]:
    parametrar = urllib.parse.parse_qs(urllib.parse.urlsplit(forfragan.full_url).query)
    return {namn: varden[0] for namn, varden in parametrar.items()}


def _filformatet(forfragan: urllib.request.Request) -> str:
    """`fm` för WebP och JPEG, och AVIF för en fråga med `auto=format`."""
    return _fragan(forfragan).get("fm", "avif")


@dataclass
class FelandeBildApi:
    """Byter ut `urllib.request.urlopen`. De första `antal_fel` frågorna till varje adress i
    `filformat` fallerar med `fel`, från `urlopen` eller, för `FelVidLasningen`, när svaret
    läses. Andra frågor får svaret `<format>-<bredd>` i formatet."""

    fel: Felet | None = None
    filformat: str = "jpg"
    antal_fel: int = 0
    anrop: list[urllib.request.Request] = field(default_factory=list)

    def __call__(self, forfragan: urllib.request.Request, **_: Any) -> Bildsvar:
        self.anrop.append(forfragan)
        filformat = _filformatet(forfragan)
        felet = self._felet(forfragan, filformat)
        if felet is None or isinstance(felet, FelVidLasningen):
            return self._svaret(forfragan, filformat, felet)
        raise felet

    def _felet(self, forfragan: urllib.request.Request, filformat: str) -> Exception | None:
        """Felet som frågan ska ge, eller `None` när den ska lyckas."""
        if self.fel is None or not self._ska_fallera(forfragan, filformat):
            return None
        return self.fel(forfragan.full_url)

    def _ska_fallera(self, forfragan: urllib.request.Request, filformat: str) -> bool:
        return (
            filformat == self.filformat and self.fragor_till(forfragan.full_url) <= self.antal_fel
        )

    @staticmethod
    def _svaret(
        forfragan: urllib.request.Request, filformat: str, felet: "FelVidLasningen | None"
    ) -> Bildsvar:
        innehall = f"{filformat}-{_fragan(forfragan)['w']}".encode()
        fel_vid_lasningen = felet.fel if felet is not None else None
        return Bildsvar(innehall, INNEHALLSTYP[filformat], fel_vid_lasningen=fel_vid_lasningen)

    def fragor_till(self, adress: str) -> int:
        return len([anrop for anrop in self.anrop if anrop.full_url == adress])

    def forsta_adressen_i(self, filformat: str) -> str:
        return next(a.full_url for a in self.anrop if _filformatet(a) == filformat)


@dataclass
class Klocka:
    """Byter ut `time.sleep` och `time.monotonic`: att sova flyttar fram klockan och minns hur
    länge, utan att vänta."""

    nu: float = 1_000_000.0
    vantan: list[float] = field(default_factory=list)

    def sova(self, sekunder: float) -> None:
        self.vantan.append(sekunder)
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
def api(monkeypatch: pytest.MonkeyPatch) -> FelandeBildApi:
    latsat = FelandeBildApi()
    monkeypatch.setattr(urllib.request, "urlopen", latsat)
    return latsat


def _hamta(tmp_path: Path) -> Path:
    """Hämtar bilden `STOR` i 16:9 till katalogen `bilder` med cachen `cache` i tmp_path."""
    falt = {"_type": "image", "asset": {"_type": "reference", "_ref": STOR}}
    bild = bilder.sanitybild(falt, SEXTON_NIO)
    katalog = tmp_path / "bilder"
    bilder.hamta_bilder([bild], projekt_id=PROJEKT, katalog=katalog, cache=tmp_path / "cache")
    return katalog


def _felet_fran_bygget(tmp_path: Path) -> str:
    """Texten i felet som stoppar bygget, som ska nämna bildens namn."""
    with pytest.raises(Exception, match=re.escape(NAMNET)) as fangat:
        _hamta(tmp_path)
    return str(fangat.value)


def _filerna(katalog: Path) -> set[str]:
    return {fil.name for fil in katalog.iterdir() if fil.is_file()}


def _varianterna(filformaten: tuple[str, ...]) -> set[str]:
    return {f"{NAMNET}-{b}.{typ}" for b in (640, 1024, 1600, 2400) for typ in filformaten}


# --- WebP och JPEG görs om ---------------------------------------------------------------------


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize("filformat", ["webp", "jpg"])
@pytest.mark.parametrize("fel", TILLFALLIGA_FEL.values(), ids=TILLFALLIGA_FEL.keys())
def test_us4_s3_ett_tillfalligt_fel_pa_webp_eller_jpeg_gors_om(
    fel: Felet, filformat: str, api: FelandeBildApi, tmp_path: Path
) -> None:
    """Två fel på varje adress, och det tredje försöket lyckas."""
    api.fel, api.filformat, api.antal_fel = fel, filformat, HOGST_FORSOK - 1

    katalog = _hamta(tmp_path)

    assert _filerna(katalog) == _varianterna(("avif", "webp", "jpg"))
    assert (katalog / f"{NAMNET}-640.{filformat}").read_bytes() == f"{filformat}-640".encode()


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize("fel", TILLFALLIGA_FEL.values(), ids=TILLFALLIGA_FEL.keys())
def test_us4_s3_webp_och_jpeg_hamtas_hogst_3_ganger(
    fel: Felet, api: FelandeBildApi, tmp_path: Path
) -> None:
    api.fel, api.antal_fel = fel, ALLTID

    _felet_fran_bygget(tmp_path)

    assert api.fragor_till(api.forsta_adressen_i("jpg")) == HOGST_FORSOK


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_bygget_vantar_mellan_forsoken(
    api: FelandeBildApi, klocka: Klocka, tmp_path: Path
) -> None:
    """Tre försök ger två väntor, och bygget fallerar efter det sista utan att vänta."""
    api.fel, api.antal_fel = _http_fel(503), ALLTID

    _felet_fran_bygget(tmp_path)

    mellan = bilder.MELLAN_FORSOKEN_SEKUNDER
    assert klocka.vantan == [mellan] * (HOGST_FORSOK - 1)


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize("fel", FEL_SOM_INTE_GORS_OM.values(), ids=FEL_SOM_INTE_GORS_OM.keys())
def test_us4_s3_404_och_andra_4xx_fallerar_direkt(
    fel: Felet, api: FelandeBildApi, klocka: Klocka, tmp_path: Path
) -> None:
    api.fel, api.antal_fel = fel, ALLTID

    _felet_fran_bygget(tmp_path)

    assert api.fragor_till(api.forsta_adressen_i("jpg")) == 1
    assert klocka.vantan == []


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize(
    ("fel", "i_felet"),
    [(_http_fel(503), "503"), (_http_fel(404), "404"), (_natverksfel, "nätet är nere")],
    ids=["503", "404", "natverksfel"],
)
def test_us4_s3_bygget_fallerar_med_det_sista_felet_och_bildens_namn(
    fel: Felet, i_felet: str, api: FelandeBildApi, tmp_path: Path
) -> None:
    api.fel, api.antal_fel = fel, ALLTID

    assert i_felet in _felet_fran_bygget(tmp_path)


# --- Ett fel på en fråga efter AVIF -------------------------------------------------------------


Utskrifterna = Callable[[], list[str]]


@pytest.fixture
def utskrifterna(
    capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture
) -> Utskrifterna:
    """Raderna som bygget har skrivit ut: standard ut, standard fel och loggen."""
    caplog.set_level(logging.DEBUG)

    def raderna() -> list[str]:
        utdata = capsys.readouterr()
        loggen = [post.getMessage() for post in caplog.records]
        return [rad for rad in (utdata.out + utdata.err).splitlines() + loggen if rad.strip()]

    return raderna


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize("fel", AVIF_FEL.values(), ids=AVIF_FEL.keys())
def test_us4_s3_ett_fel_pa_avif_ger_en_bild_utan_avif(
    fel: Felet, api: FelandeBildApi, tmp_path: Path
) -> None:
    api.fel, api.filformat, api.antal_fel = fel, "avif", ALLTID

    katalog = _hamta(tmp_path)

    assert _filerna(katalog) == _varianterna(("webp", "jpg"))


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize("fel", AVIF_FEL.values(), ids=AVIF_FEL.keys())
def test_us4_s3_ett_fel_pa_avif_syns_bara_i_varningen_om_bredder_utan_avif(
    fel: Felet,
    api: FelandeBildApi,
    tmp_path: Path,
    utskrifterna: Utskrifterna,
) -> None:
    api.fel, api.filformat, api.antal_fel = fel, "avif", ALLTID

    _hamta(tmp_path)

    (raden,) = utskrifterna()
    assert raden.startswith(VARNING)
    assert NAMNET in raden


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize("fel", AVIF_FEL.values(), ids=AVIF_FEL.keys())
def test_us4_s3_avif_hamtas_igen_efter_ett_fel(
    fel: Felet, api: FelandeBildApi, tmp_path: Path
) -> None:
    """Felet räknas som att AVIF inte är klar än, så bygget frågar igen inom väntan."""
    api.fel, api.filformat, api.antal_fel = fel, "avif", 1

    katalog = _hamta(tmp_path)

    assert (katalog / f"{NAMNET}-640.avif").read_bytes() == b"avif-640"
