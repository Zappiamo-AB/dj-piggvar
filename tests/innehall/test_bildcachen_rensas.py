"""Bildcachen växer inte utan gräns: bygget tar bort det som det inte använde (T385, US4-3,
research R20).

Ägarens beslut 2026-12-28, som testerna prövar:

- Bygget rensar cachen på nivån `<namn>/<nyckel>`, så att både borttagna bilder och gamla
  beskärningar av bilder som fortfarande används försvinner.
- En `<namn>`-katalog som blir tom tas bort.
- Vad som används räknas från bildlistan som bygget fick, inte från vilka filer som hämtades,
  så att bredder som väntar på AVIF ligger kvar till nästa bygge.

Cachen har en katalog per bild och nyckel, `<cache>/<namn>/<nyckel>/<fil>`. `hamta_bilder` får
bildlistan och anropar `urllib.request.urlopen`, som testerna byter mot ett låtsat bild-API.
Väntan på AVIF görs med `time.sleep`, som testerna byter mot en klocka som bara räknar.
"""

import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from email.message import Message
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.innehall.adaptrar import bilder

PROJEKT = "abc123xy"
BILD_ID = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"
ANDRA_ID = "f0e1d2c3b4a5968778695a4b3c2d1e0f98765432"
SEXTON_NIO = (16, 9)
BESKARNING = {"_type": "sanity.imageCrop", "top": 0.125, "bottom": 0.125, "left": 0.25, "right": 0}
NY_BESKARNING = {**BESKARNING, "left": 0, "right": 0.25}
INNEHALLSTYP = {"jpg": "image/jpeg", "webp": "image/webp", "avif": "image/avif"}
GAMMAL_NYCKEL = "0000000000000000"
"""En nyckel som ingen bild i testerna har, som efter en gammal beskärning."""


@dataclass
class Bildsvar:
    innehall: bytes
    innehallstyp: str
    headers: Message = field(default_factory=Message)

    def __post_init__(self) -> None:
        self.headers["Content-Type"] = self.innehallstyp

    def read(self) -> bytes:
        return self.innehall

    def __enter__(self) -> "Bildsvar":
        return self

    def __exit__(self, *_: object) -> None:
        return None


def _fragan(forfragan: urllib.request.Request) -> dict[str, str]:
    parametrar = urllib.parse.parse_qs(urllib.parse.urlsplit(forfragan.full_url).query)
    return {namn: varden[0] for namn, varden in parametrar.items()}


@dataclass
class LatsatBildApi:
    """Byter ut `urllib.request.urlopen`. WebP och JPEG kommer i formatet som `fm` anger. En
    fråga efter AVIF får AVIF bara i bredderna i `avif_i`, och WebP i de andra."""

    avif_i: tuple[int, ...] = bilder.BREDDER
    anrop: list[urllib.request.Request] = field(default_factory=list)

    def __call__(self, forfragan: urllib.request.Request, **_: Any) -> Bildsvar:
        self.anrop.append(forfragan)
        fragan = _fragan(forfragan)
        filformat = fragan.get("fm") or self._avif_eller_webp(int(fragan["w"]))
        return Bildsvar(f"{filformat}-{fragan['w']}".encode(), INNEHALLSTYP[filformat])

    def _avif_eller_webp(self, bredd: int) -> str:
        return "avif" if bredd in self.avif_i else "webp"


@pytest.fixture(autouse=True)
def klocka(monkeypatch: pytest.MonkeyPatch) -> None:
    """Att sova flyttar fram klockan utan att vänta."""
    nu = [1_000_000.0]

    def sova(sekunder: float) -> None:
        nu[0] += sekunder

    monkeypatch.setattr(time, "sleep", sova)
    monkeypatch.setattr(time, "monotonic", lambda: nu[0])
    monkeypatch.setattr(time, "time", lambda: nu[0])


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> LatsatBildApi:
    latsat = LatsatBildApi()
    monkeypatch.setattr(urllib.request, "urlopen", latsat)
    return latsat


@pytest.fixture
def cache(tmp_path: Path) -> Path:
    return tmp_path / "cache"


def _bild(bild_id: str, **utsnitt: Any) -> Any:
    tillgang = f"image-{bild_id}-2400x1600-jpg"
    falt = {"_type": "image", "asset": {"_type": "reference", "_ref": tillgang}, **utsnitt}
    return bilder.sanitybild(falt, SEXTON_NIO)


def _bygg(bildlistan: list[Any], cache: Path) -> None:
    """Ett bygge med bildlistan och cachen, till en ny katalog för varje bygge."""
    katalog = cache.parent / f"bilder-{len(list(cache.parent.glob('bilder-*')))}"
    bilder.hamta_bilder(bildlistan, projekt_id=PROJEKT, katalog=katalog, cache=cache)


def _katalogerna(cache: Path) -> set[str]:
    """Katalogerna i cachen som `<namn>/<nyckel>`."""
    return {str(katalog.relative_to(cache)) for katalog in cache.glob("*/*") if katalog.is_dir()}


def _bildernas_kataloger(*bildlistan: Any) -> set[str]:
    return {f"{bild.namn}/{bild.nyckel()}" for bild in bildlistan}


def _namnen(cache: Path) -> set[str]:
    return {katalog.name for katalog in cache.iterdir()}


def _gammal_variant(cache: Path, bild: Any) -> Path:
    """En variant i cachen under bildens namn men med en gammal nyckel."""
    fil: Path = cache / bild.namn / GAMMAL_NYCKEL / f"{bild.namn}-640.jpg"
    fil.parent.mkdir(parents=True)
    fil.write_bytes(b"jpg-640")
    return fil.parent


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.usefixtures("api")
def test_us4_s3_bildcachen_tar_bort_en_borttagen_bild(cache: Path) -> None:
    kvar, borttagen = _bild(BILD_ID), _bild(ANDRA_ID)
    _bygg([kvar, borttagen], cache)

    _bygg([kvar], cache)

    assert _katalogerna(cache) == _bildernas_kataloger(kvar)
    assert _namnen(cache) == {kvar.namn}


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.usefixtures("api")
def test_us4_s3_bildcachen_tar_bort_en_gammal_beskarning(cache: Path) -> None:
    """Redaktören har beskurit om bilden. Den gamla beskärningen har ett annat namn."""
    _bygg([_bild(BILD_ID, crop=BESKARNING)], cache)
    ny = _bild(BILD_ID, crop=NY_BESKARNING)

    _bygg([ny], cache)

    assert _namnen(cache) == {ny.namn}


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.usefixtures("api")
def test_us4_s3_bildcachen_tar_bort_en_gammal_nyckel_under_ett_namn_som_anvands(
    cache: Path,
) -> None:
    bild = _bild(BILD_ID)
    gammal = _gammal_variant(cache, bild)

    _bygg([bild], cache)

    assert not gammal.exists()
    assert _katalogerna(cache) == _bildernas_kataloger(bild)


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.usefixtures("api")
def test_us4_s3_bildcachen_tar_bort_ett_namn_som_blir_tomt(cache: Path) -> None:
    """Bilden används inte längre, och dess enda katalog har en gammal nyckel."""
    _gammal_variant(cache, _bild(ANDRA_ID))
    bild = _bild(BILD_ID)

    _bygg([bild], cache)

    assert _namnen(cache) == {bild.namn}


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_bildcachen_behaller_bilderna_som_anvands(api: LatsatBildApi, cache: Path) -> None:
    """En bild som finns kvar i bildlistan hämtas inte igen efter rensningen."""
    kvar = _bild(BILD_ID)
    _bygg([kvar, _bild(ANDRA_ID)], cache)
    _bygg([kvar], cache)
    api.anrop.clear()

    _bygg([kvar], cache)

    assert api.anrop == []


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_bildcachen_behaller_bredder_som_vantar_pa_avif(
    api: LatsatBildApi, cache: Path
) -> None:
    """Sanity gav AVIF bara i 640 px, så bilden byggs utan AVIF. AVIF i 640 px ligger kvar i
    cachen till nästa bygge, också efter ett bygge till där Sanity inte ger någon AVIF."""
    bild = _bild(BILD_ID)
    api.avif_i = (640,)
    _bygg([bild], cache)
    api.avif_i = ()

    _bygg([bild], cache)

    avif = cache / bild.namn / bild.nyckel() / f"{bild.namn}-640.avif"
    assert avif.read_bytes() == b"avif-640"
