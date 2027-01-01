"""Ingången som driftsättningen kör före synken för att räkna ut omdirigeringarna (T113, T445,
US4-7, research R63, *Omdirigeringarna*, och R21, ändringen 2026-12-26 punkt 1 och 2).

    uv run python -m djpiggvar.ingangar.omdirigeringar \\
        build/driftsatt-sitemap.xml dist/sitemap.xml build/befintliga.json build/omdirigeringar.json

Argumenten är i tur och ordning:

1. den föregående sitemapen, som `indexnow.py hamta` har sparat före synken. Filen saknas vid
   den första driftsättningen, och då läggs ingen omdirigering till.
2. den nya sitemapen i `dist/`.
3. de befintliga omdirigeringarna, alltså `omdirigeringar.json` ur bucketen: ett JSON-objekt från
   den försvunna sidans sökväg till målet, som `{"/dj/stig/": "/om-oss/"}`. Driftsättningen skriver
   `{}` när listan saknas i bucketen, så en fil som saknas här är ett fel.
4. filen som ingången skriver: den nya listan över alla omdirigeringar, i samma form.

Indata som inte går att tolka ger ett tydligt fel: kod 1, ett besked som nämner filen, och
ingen utdatafil, så att driftsättningen avbryts.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.ingangar import omdirigeringar
from djpiggvar.ingangar.sokvagar import BAS_URL

OM_OSS = "/om-oss/"
STIG = "/dj/stig/"
TURE = "/dj/ture-exempel/"


@dataclass(frozen=True)
class Filer:
    """Ingångens fyra filer i en temporär katalog."""

    foregaende: Path
    ny: Path
    befintliga: Path
    ut: Path

    def argument(self) -> list[str]:
        return [str(self.foregaende), str(self.ny), str(self.befintliga), str(self.ut)]


def _sitemap(*sokvagar: str) -> str:
    """En sitemap med adresserna, som den bygget skriver (contracts/sajt.md)."""
    rader = [
        f"  <url><loc>{BAS_URL}{sokvag}</loc><lastmod>2026-12-26</lastmod></url>"
        for sokvag in sokvagar
    ]
    return "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
            *rader,
            "</urlset>",
        ]
    )


def _listan(*sokvagar: str) -> str:
    """`omdirigeringar.json` med sökvägarna."""
    return json.dumps(dict.fromkeys(sokvagar, OM_OSS))


@pytest.fixture
def filer(tmp_path: Path) -> Filer:
    return Filer(
        foregaende=tmp_path / "driftsatt-sitemap.xml",
        ny=tmp_path / "sitemap.xml",
        befintliga=tmp_path / "befintliga.json",
        ut=tmp_path / "omdirigeringar.json",
    )


def _forbered(filer: Filer, *, foregaende: str | None, ny: str, befintliga: str) -> None:
    """Skriver indatafilerna. Den föregående sitemapen skrivs bara när den är satt."""
    if foregaende is not None:
        filer.foregaende.write_text(foregaende, encoding="utf-8")
    filer.ny.write_text(ny, encoding="utf-8")
    filer.befintliga.write_text(befintliga, encoding="utf-8")


def _kor(filer: Filer, *, foregaende: str | None, ny: str, befintliga: str) -> dict[str, Any]:
    """Kör ingången och returnerar JSON-filen den skrev."""
    _forbered(filer, foregaende=foregaende, ny=ny, befintliga=befintliga)
    assert omdirigeringar.main(filer.argument()) == 0
    return json.loads(filer.ut.read_text(encoding="utf-8"))


def test_utan_omdirigeringar_ar_listan_tom(filer: Filer) -> None:
    listan = _kor(
        filer, foregaende=_sitemap("/", STIG), ny=_sitemap("/", STIG), befintliga=_listan()
    )

    assert listan == {}


@pytest.mark.scenario("001", "us4_s7")
def test_us4_s7_en_forsvunnen_dj_sida_leds_till_om_oss(filer: Filer) -> None:
    listan = _kor(
        filer,
        foregaende=_sitemap("/", STIG, TURE),
        ny=_sitemap("/", STIG),
        befintliga=_listan(),
    )

    assert listan == {TURE: OM_OSS}


def test_en_aterpublicerad_dj_sida_tas_bort_ur_listan(filer: Filer) -> None:
    listan = _kor(filer, foregaende=_sitemap("/"), ny=_sitemap("/", TURE), befintliga=_listan(TURE))

    assert listan == {}


def test_en_befintlig_omdirigering_ligger_kvar(filer: Filer) -> None:
    """Omdirigeringar läggs bara till (research R21, ändringen 2026-12-26 punkt 2)."""
    listan = _kor(filer, foregaende=_sitemap("/"), ny=_sitemap("/"), befintliga=_listan(TURE))

    assert listan == {TURE: OM_OSS}


def test_utan_foregaende_sitemap_laggs_ingen_omdirigering_till(filer: Filer) -> None:
    listan = _kor(filer, foregaende=None, ny=_sitemap("/", STIG), befintliga=_listan())

    assert not filer.foregaende.exists()
    assert listan == {}


def test_utan_foregaende_sitemap_skrivs_en_varning(
    filer: Filer, capsys: pytest.CaptureFixture[str]
) -> None:
    """En omdirigering som missas nu missas för gott, så loggen får en varning som när den
    föregående sitemapen inte går att tolka."""
    _kor(filer, foregaende=None, ny=_sitemap("/", STIG), befintliga=_listan())

    assert "::warning::" in capsys.readouterr().out


def test_utan_foregaende_sitemap_tas_en_aterpublicerad_omdirigering_bort(filer: Filer) -> None:
    listan = _kor(filer, foregaende=None, ny=_sitemap("/", TURE), befintliga=_listan(TURE))

    assert listan == {}


def test_en_foregaende_sitemap_som_inte_gar_att_tolka_raknas_som_saknad(
    filer: Filer, capsys: pytest.CaptureFixture[str]
) -> None:
    """Som i `scripts/indexnow.py`: ingen omdirigering läggs till, och loggen får en varning."""
    listan = _kor(filer, foregaende="<urlset", ny=_sitemap("/", TURE), befintliga=_listan(TURE))

    assert listan == {}
    assert "::warning::" in capsys.readouterr().out


def test_listan_ar_sorterad(filer: Filer) -> None:
    """Ordningen är sorterad, så att samma indata alltid ger samma fil."""
    listan = _kor(filer, foregaende=_sitemap("/", STIG), ny=_sitemap("/"), befintliga=_listan(TURE))

    assert list(listan.items()) == [(STIG, OM_OSS), (TURE, OM_OSS)]


@dataclass(frozen=True)
class Felfall:
    """Indata där en fil är fel: vilken fil, den nya sitemapen och listan."""

    fel_fil: str
    ny: str
    befintliga: str


FELAKTIG_INDATA = {
    "ny sitemap som inte är XML": Felfall("ny", "<urlset", _listan()),
    "lista som inte är JSON": Felfall("befintliga", _sitemap("/"), "{inte json"),
    "lista som inte är ett objekt": Felfall("befintliga", _sitemap("/"), json.dumps([TURE])),
}


@pytest.mark.parametrize("fall", FELAKTIG_INDATA.values(), ids=FELAKTIG_INDATA.keys())
def test_felaktig_indata_ger_ett_tydligt_fel(
    filer: Filer, capsys: pytest.CaptureFixture[str], fall: Felfall
) -> None:
    _forbered(filer, foregaende=_sitemap("/", STIG), ny=fall.ny, befintliga=fall.befintliga)

    assert omdirigeringar.main(filer.argument()) == 1

    assert str(getattr(filer, fall.fel_fil)) in capsys.readouterr().err
    assert not filer.ut.exists()


def test_saknad_lista_ger_ett_tydligt_fel(filer: Filer, capsys: pytest.CaptureFixture[str]) -> None:
    """Annars hade en lista som inte gick att hämta räknats som tom."""
    filer.ny.write_text(_sitemap("/"), encoding="utf-8")

    assert omdirigeringar.main(filer.argument()) == 1

    assert str(filer.befintliga) in capsys.readouterr().err
    assert not filer.ut.exists()


def test_saknad_ny_sitemap_ger_ett_tydligt_fel(
    filer: Filer, capsys: pytest.CaptureFixture[str]
) -> None:
    filer.befintliga.write_text(_listan(), encoding="utf-8")

    assert omdirigeringar.main(filer.argument()) == 1

    assert str(filer.ny) in capsys.readouterr().err
    assert not filer.ut.exists()
