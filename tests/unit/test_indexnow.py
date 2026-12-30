"""`scripts/indexnow.py` ger sökmotorerna besked om ändrade sidor vid varje driftsättning
(US3-8, FR-053, T099, research R26 och R57).

Ändrade adresser är nya adresser och adresser med ett annat `<lastmod>` än i den driftsatta
sitemapen (research R57 punkt 1). Saknas den driftsatta sitemapen räknas alla adresser som
nya. Nyckeln står i `config/indexnow.toml` (research R57 punkt 2).

Skriptet har två steg, eftersom den driftsatta sitemapen måste hämtas före synken och
IndexNow ska få besked först när de nya sidorna finns:

- `indexnow.py hamta <fil>` sparar den driftsatta `/sitemap.xml` i filen. Finns den inte
  skrivs ingen fil.
- `indexnow.py skicka <ny sitemap> <driftsatt sitemap>` skickar de ändrade adresserna.

Ett fel från IndexNow syns i loggen men stoppar inte driftsättningen: `main` returnerar 0.
Skriptet anropar `urllib.request.urlopen`, som testerna byter mot ett låtsat anrop, så inget
nås utanför datorn.
"""

import http.client
import json
import sys
import tomllib
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from email.message import Message
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest

from djpiggvar.ingangar.sokvagar import BAS_URL

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "scripts"))

import indexnow as skript  # noqa: E402

sys.path.insert(0, str(ROT / "tests" / "unit"))

import arbetsfloden  # noqa: E402

VARD = urlsplit(BAS_URL).netloc
SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
DEPLOY = ROT / ".github" / "workflows" / "deploy.yml"

DRIFTSATT = {
    "/": "2026-12-20",
    "/brollop/": "2026-12-20",
    "/kontakt/": "2026-12-20",
}
NY = {
    "/": "2026-12-20",
    "/brollop/": "2026-12-24",
    "/kontakt/": "2026-12-20",
    "/dj-goteborg/": "2026-12-24",
}
"""Startsidan och Kontakt är oförändrade, Bröllop har ett nytt `<lastmod>` och
områdessidan för Göteborg är ny."""
ANDRADE = [f"{BAS_URL}/brollop/", f"{BAS_URL}/dj-goteborg/"]
OANDRADE = [f"{BAS_URL}/", f"{BAS_URL}/kontakt/"]


def _nyckel() -> str:
    """IndexNow-nyckeln i config/ (research R57 punkt 2)."""
    with (ROT / "config" / "indexnow.toml").open("rb") as fil:
        return str(tomllib.load(fil)["nyckel"])


def _sitemap(sidor: dict[str, str]) -> str:
    rader = [
        f"<url><loc>{BAS_URL}{adress}</loc><lastmod>{lastmod}</lastmod></url>"
        for adress, lastmod in sidor.items()
    ]
    urlset = f'<urlset xmlns="{SITEMAP_NS}">{"".join(rader)}</urlset>'
    return f'<?xml version="1.0" encoding="UTF-8"?>\n{urlset}\n'


@dataclass
class Svar:
    """Svaret från det låtsade anropet, med det som `urlopen` brukar ge."""

    status: int = 200
    innehall: bytes = b""
    fel_vid_lasning: Exception | None = None

    def getcode(self) -> int:
        return self.status

    def read(self) -> bytes:
        if self.fel_vid_lasning is not None:
            raise self.fel_vid_lasning
        return self.innehall

    def __enter__(self) -> "Svar":
        return self

    def __exit__(self, *_: object) -> None:
        return None


@dataclass
class LatsatNat:
    """Byter ut `urllib.request.urlopen`: sparar varje anrop och svarar med `svar`, eller
    kastar `fel` när det är satt."""

    svar: Svar = field(default_factory=Svar)
    fel: Exception | None = None
    anrop: list[urllib.request.Request] = field(default_factory=list)

    def __call__(self, forfragan: str | urllib.request.Request, **_: Any) -> Svar:
        if isinstance(forfragan, str):
            forfragan = urllib.request.Request(forfragan)
        self.anrop.append(forfragan)
        if self.fel is not None:
            raise self.fel
        return self.svar

    def skickade_kroppar(self) -> list[dict[str, Any]]:
        """Kropparna i anropen som skickade adresser (POST) till IndexNow."""
        return [json.loads(_data(anrop)) for anrop in self.anrop if anrop.get_method() == "POST"]


def _data(anrop: urllib.request.Request) -> bytes:
    assert isinstance(anrop.data, bytes), "anropet till IndexNow saknar en kropp"
    return anrop.data


@pytest.fixture
def nat(monkeypatch: pytest.MonkeyPatch) -> LatsatNat:
    latsat = LatsatNat()
    monkeypatch.setattr(urllib.request, "urlopen", latsat)
    return latsat


def _http_fel(kod: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(f"{BAS_URL}/", kod, "fel", Message(), None)


def _skriv_sitemaps(katalog: Path, driftsatt: dict[str, str] | None) -> tuple[Path, Path]:
    """Den nya sitemapen och, när `driftsatt` är satt, den driftsatta, som filer."""
    ny = katalog / "sitemap.xml"
    ny.write_text(_sitemap(NY), encoding="utf-8")
    gammal = katalog / "driftsatt-sitemap.xml"
    if driftsatt is not None:
        gammal.write_text(_sitemap(driftsatt), encoding="utf-8")
    return ny, gammal


def _skicka(katalog: Path, driftsatt: dict[str, str] | None = DRIFTSATT) -> int:
    ny, gammal = _skriv_sitemaps(katalog, driftsatt)
    return skript.main(["skicka", str(ny), str(gammal)])


def _loggen(capsys: pytest.CaptureFixture[str]) -> str:
    utdata = capsys.readouterr()
    return utdata.out + utdata.err


def _skickade_adresser(nat: LatsatNat) -> list[str]:
    kroppar = nat.skickade_kroppar()
    assert len(kroppar) == 1, f"väntade ett anrop till IndexNow, fick {len(kroppar)}"
    return sorted(kroppar[0]["urlList"])


@pytest.mark.scenario("001", "us3_s8")
def test_us3_s8_sokmotorer_far_besked(
    tmp_path: Path, nat: LatsatNat, capsys: pytest.CaptureFixture[str]
) -> None:
    """De ändrade adresserna skickas, och loggen visar att IndexNow svarade (quickstart)."""
    nat.svar = Svar(status=202)

    assert _skicka(tmp_path) == 0

    assert _skickade_adresser(nat) == ANDRADE
    loggen = _loggen(capsys)
    assert "202" in loggen
    assert [adress for adress in ANDRADE if adress not in loggen] == []


@pytest.mark.scenario("001", "us3_s8")
def test_us3_s8_anropet_har_nyckeln_och_nyckelfilens_adress(tmp_path: Path, nat: LatsatNat) -> None:
    _skicka(tmp_path)

    kropp = nat.skickade_kroppar()[0]
    assert kropp["host"] == VARD
    assert kropp["key"] == _nyckel()
    assert kropp["keyLocation"] == f"{BAS_URL}/{_nyckel()}.txt"


@pytest.mark.scenario("001", "us3_s8")
def test_us3_s8_ny_adress_och_andrat_lastmod_raknas_som_andrade() -> None:
    assert sorted(skript.andrade_adresser(_sitemap(NY), _sitemap(DRIFTSATT))) == ANDRADE


@pytest.mark.scenario("001", "us3_s8")
@pytest.mark.parametrize("adress", OANDRADE)
def test_us3_s8_oforandrad_adress_skickas_inte(adress: str) -> None:
    assert adress not in skript.andrade_adresser(_sitemap(NY), _sitemap(DRIFTSATT))


@pytest.mark.scenario("001", "us3_s8")
def test_us3_s8_utan_driftsatt_sitemap_raknas_alla_adresser_som_nya() -> None:
    alla = sorted(f"{BAS_URL}{adress}" for adress in NY)

    assert sorted(skript.andrade_adresser(_sitemap(NY), None)) == alla


@pytest.mark.scenario("001", "us3_s8")
def test_us3_s8_saknas_den_driftsatta_filen_skickas_alla_adresser(
    tmp_path: Path, nat: LatsatNat
) -> None:
    """Till exempel vid den första driftsättningen (research R57 punkt 1)."""
    assert _skicka(tmp_path, driftsatt=None) == 0

    assert _skickade_adresser(nat) == sorted(f"{BAS_URL}{adress}" for adress in NY)


@pytest.mark.scenario("001", "us3_s8")
def test_us3_s8_inga_andringar_ger_inget_anrop(tmp_path: Path, nat: LatsatNat) -> None:
    """IndexNow avråder från att skicka oförändrade sidor (research R57 punkt 1)."""
    assert _skicka(tmp_path, driftsatt=NY) == 0

    assert nat.skickade_kroppar() == []


@pytest.mark.scenario("001", "us3_s8")
@pytest.mark.parametrize("kod", [400, 403, 422, 429, 500])
def test_us3_s8_fel_fran_indexnow_syns_i_loggen_utan_att_stoppa(
    kod: int, tmp_path: Path, nat: LatsatNat, capsys: pytest.CaptureFixture[str]
) -> None:
    nat.fel = _http_fel(kod)

    assert _skicka(tmp_path) == 0

    assert str(kod) in _loggen(capsys)


@pytest.mark.scenario("001", "us3_s8")
def test_us3_s8_indexnow_som_inte_gar_att_na_syns_i_loggen_utan_att_stoppa(
    tmp_path: Path, nat: LatsatNat, capsys: pytest.CaptureFixture[str]
) -> None:
    nat.fel = urllib.error.URLError("ingen anslutning")

    assert _skicka(tmp_path) == 0

    assert "IndexNow" in _loggen(capsys)


@pytest.mark.scenario("001", "us3_s8")
def test_us3_s8_hamta_sparar_den_driftsatta_sitemapen(tmp_path: Path, nat: LatsatNat) -> None:
    fil = tmp_path / "driftsatt-sitemap.xml"
    nat.svar = Svar(innehall=_sitemap(DRIFTSATT).encode())

    assert skript.main(["hamta", str(fil)]) == 0

    assert [anrop.full_url for anrop in nat.anrop] == [f"{BAS_URL}/sitemap.xml"]
    assert fil.read_text(encoding="utf-8") == _sitemap(DRIFTSATT)


@pytest.mark.scenario("001", "us3_s8")
def test_us3_s8_hamta_utan_driftsatt_sitemap_skriver_ingen_fil(
    tmp_path: Path, nat: LatsatNat
) -> None:
    fil = tmp_path / "driftsatt-sitemap.xml"
    nat.fel = _http_fel(404)

    assert skript.main(["hamta", str(fil)]) == 0

    assert not fil.exists()


TESTMILJON = "https://d111111abcdef8.cloudfront.net"
"""En adress till testmiljöns distribution, som teststeget i `deploy.yml` hämtar sin egen
sitemap från (T113, research R21, ändringen 2026-12-26 punkt 1)."""


def test_hamta_med_bas_adress_hamtar_sitemapen_fran_den(tmp_path: Path, nat: LatsatNat) -> None:
    fil = tmp_path / "driftsatt-sitemap.xml"
    nat.svar = Svar(innehall=_sitemap(DRIFTSATT).encode())

    assert skript.main(["hamta", str(fil), "--bas", TESTMILJON]) == 0

    assert [anrop.full_url for anrop in nat.anrop] == [f"{TESTMILJON}/sitemap.xml"]
    assert fil.read_text(encoding="utf-8") == _sitemap(DRIFTSATT)


def test_hamta_med_bas_adress_utan_sitemap_skriver_ingen_fil(
    tmp_path: Path, nat: LatsatNat
) -> None:
    fil = tmp_path / "driftsatt-sitemap.xml"
    nat.fel = _http_fel(404)

    assert skript.main(["hamta", str(fil), "--bas", TESTMILJON]) == 0

    assert [anrop.full_url for anrop in nat.anrop] == [f"{TESTMILJON}/sitemap.xml"]
    assert not fil.exists()


FEL_FRAN_HTTP_CLIENT = [
    http.client.BadStatusLine("HTTP/9 ???"),
    http.client.IncompleteRead(b"<urlset", 100),
]
"""Fel från `http.client` som inte är `OSError` eller `HTTPError`."""


def _hamta(katalog: Path) -> tuple[int, Path]:
    fil = katalog / "driftsatt-sitemap.xml"
    return skript.main(["hamta", str(fil)]), fil


@pytest.mark.scenario("001", "us3_s8")
@pytest.mark.parametrize("kod", [500, 503])
def test_us3_s8_hamta_med_annat_fel_an_404_varnar_i_loggen(
    kod: int, tmp_path: Path, nat: LatsatNat, capsys: pytest.CaptureFixture[str]
) -> None:
    """Bara 404 betyder att sitemapen saknas (CloudFront gör 403 till 404)."""
    nat.fel = _http_fel(kod)

    kod_ut, fil = _hamta(tmp_path)

    assert kod_ut == 0
    assert not fil.exists()
    loggen = _loggen(capsys)
    assert "::warning::" in loggen
    assert str(kod) in loggen


@pytest.mark.scenario("001", "us3_s8")
def test_us3_s8_hamta_utan_driftsatt_sitemap_varnar_inte(
    tmp_path: Path, nat: LatsatNat, capsys: pytest.CaptureFixture[str]
) -> None:
    nat.fel = _http_fel(404)

    assert _hamta(tmp_path)[0] == 0

    assert "::warning::" not in _loggen(capsys)


@pytest.mark.scenario("001", "us3_s8")
@pytest.mark.parametrize("fel", FEL_FRAN_HTTP_CLIENT, ids=lambda fel: type(fel).__name__)
def test_us3_s8_hamta_med_fel_i_anslutningen_syns_i_loggen_utan_att_stoppa(
    fel: Exception, tmp_path: Path, nat: LatsatNat, capsys: pytest.CaptureFixture[str]
) -> None:
    nat.fel = fel

    kod_ut, fil = _hamta(tmp_path)

    assert kod_ut == 0
    assert not fil.exists()
    assert "::warning::" in _loggen(capsys)


@pytest.mark.scenario("001", "us3_s8")
def test_us3_s8_hamta_med_avbrutet_svar_syns_i_loggen_utan_att_stoppa(
    tmp_path: Path, nat: LatsatNat, capsys: pytest.CaptureFixture[str]
) -> None:
    """Svaret bryts medan det läses (`IncompleteRead` i `svar.read()`)."""
    nat.svar = Svar(fel_vid_lasning=http.client.IncompleteRead(b"<urlset", 100))

    kod_ut, fil = _hamta(tmp_path)

    assert kod_ut == 0
    assert not fil.exists()
    assert "::warning::" in _loggen(capsys)


@pytest.mark.scenario("001", "us3_s8")
@pytest.mark.parametrize("fel", FEL_FRAN_HTTP_CLIENT, ids=lambda fel: type(fel).__name__)
def test_us3_s8_indexnow_med_fel_i_anslutningen_syns_i_loggen_utan_att_stoppa(
    fel: Exception, tmp_path: Path, nat: LatsatNat, capsys: pytest.CaptureFixture[str]
) -> None:
    nat.fel = fel

    assert _skicka(tmp_path) == 0

    loggen = _loggen(capsys)
    assert "::warning::" in loggen
    assert "IndexNow" in loggen


def _skriv_trasig_driftsatt(katalog: Path) -> tuple[Path, Path]:
    ny, gammal = _skriv_sitemaps(katalog, driftsatt=None)
    gammal.write_text("<html>Inte en sitemap", encoding="utf-8")
    return ny, gammal


@pytest.mark.scenario("001", "us3_s8")
def test_us3_s8_driftsatt_sitemap_som_inte_gar_att_tolka_raknas_som_saknad(
    tmp_path: Path, nat: LatsatNat, capsys: pytest.CaptureFixture[str]
) -> None:
    """Alla adresser skickas, med en varning i loggen."""
    ny, gammal = _skriv_trasig_driftsatt(tmp_path)

    assert skript.main(["skicka", str(ny), str(gammal)]) == 0

    assert _skickade_adresser(nat) == sorted(f"{BAS_URL}{adress}" for adress in NY)
    assert "::warning::" in _loggen(capsys)


@pytest.mark.scenario("001", "us3_s8")
def test_us3_s8_ny_sitemap_som_inte_gar_att_tolka_syns_i_loggen_utan_att_stoppa(
    tmp_path: Path, nat: LatsatNat, capsys: pytest.CaptureFixture[str]
) -> None:
    ny, gammal = _skriv_sitemaps(tmp_path, DRIFTSATT)
    ny.write_text("<html>Inte en sitemap", encoding="utf-8")

    assert skript.main(["skicka", str(ny), str(gammal)]) == 0

    assert "::warning::" in _loggen(capsys)


@pytest.mark.scenario("001", "us6_s4")
def test_us6_s4_anmalan_vid_bytet_har_bara_adresser_pa_djpiggvar_se(
    tmp_path: Path, nat: LatsatNat
) -> None:
    """Den driftsatta sitemapen har de gamla adresserna vid bytet. Alla sidor har då en ny adress
    och anmäls, också de med samma `<lastmod>`, och ingen gammal adress följer med."""
    ny, gammal = _skriv_sitemaps(tmp_path, NY)
    for fil, adress in ((ny, "https://djpiggvar.se"), (gammal, "https://djpiggvar.zappiamo.se")):
        fil.write_text(fil.read_text(encoding="utf-8").replace(BAS_URL, adress), encoding="utf-8")

    assert skript.main(["skicka", str(ny), str(gammal)]) == 0

    assert _skickade_adresser(nat) == sorted(f"https://djpiggvar.se{sida}" for sida in NY)
    kropp = nat.skickade_kroppar()[0]
    assert kropp["host"] == "djpiggvar.se"
    assert kropp["keyLocation"] == f"https://djpiggvar.se/{_nyckel()}.txt"


@pytest.mark.scenario("001", "us6_s4")
def test_us6_s4_den_driftsatta_sitemapen_hamtas_fran_djpiggvar_se(
    tmp_path: Path, nat: LatsatNat
) -> None:
    nat.svar = Svar(innehall=_sitemap(DRIFTSATT).encode())

    _hamta(tmp_path)

    assert [anrop.full_url for anrop in nat.anrop] == ["https://djpiggvar.se/sitemap.xml"]


def _stegens_kommandon() -> list[str]:
    """Kommandona i deploy.yml, med synken i den gemensamma composite actionen utskriven (T114)."""
    return arbetsfloden.kommandon(DEPLOY)


def _forsta_steget_med(text: str) -> int:
    kommandon = _stegens_kommandon()
    traffar = [plats for plats, kommando in enumerate(kommandon) if text in kommando]
    assert traffar, f"inget steg i deploy.yml kör {text!r}"
    return traffar[0]


@pytest.mark.scenario("001", "us3_s8")
def test_us3_s8_driftsattningen_hamtar_fore_synken_och_skickar_efter() -> None:
    """Den driftsatta sitemapen hämtas innan produktionen synkas, och IndexNow får besked
    när de nya sidorna finns (research R57 punkt 1)."""
    synken = _forsta_steget_med("synka_sajt.sh build/cdk-produktion.json")

    assert _forsta_steget_med("indexnow.py hamta") < synken
    assert _forsta_steget_med("indexnow.py skicka") > synken
