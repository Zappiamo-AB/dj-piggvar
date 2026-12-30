"""Ingången som `deploy.yml` kör efter synken för att uppdatera omdirigeringarna (T113,
US4-7, research R21, ändringen 2026-12-26 punkt 1 och 2).

    uv run python -m djpiggvar.ingangar.omdirigeringar \\
        build/driftsatt-sitemap.xml dist/sitemap.xml build/kvs-nycklar.json build/kvs-andring.json

Argumenten är i tur och ordning:

1. den föregående sitemapen, som `indexnow.py hamta` har sparat före synken. Filen saknas vid
   den första driftsättningen, och då läggs ingen omdirigering till.
2. den nya sitemapen i `dist/`.
3. de befintliga nycklarna i KeyValueStore, som utdata från
   `aws cloudfront-keyvaluestore list-keys`: JSON med `Items: [{Key, Value}]`.
4. filen som ingången skriver: JSON för `aws cloudfront-keyvaluestore update-keys` med
   `Puts: [{Key, Value}]` och `Deletes: [{Key}]`. Värdet är `/om-oss/`.

Indata som inte går att tolka ger ett tydligt fel: kod 1, ett besked som nämner filen, och
ingen utdatafil, så att driftsättningen inte skriver något i KeyValueStore.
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


def _nycklar(*sokvagar: str) -> str:
    """Utdata från `aws cloudfront-keyvaluestore list-keys` med nycklarna."""
    return json.dumps({"Items": [{"Key": sokvag, "Value": OM_OSS} for sokvag in sokvagar]})


@pytest.fixture
def filer(tmp_path: Path) -> Filer:
    return Filer(
        foregaende=tmp_path / "driftsatt-sitemap.xml",
        ny=tmp_path / "sitemap.xml",
        befintliga=tmp_path / "kvs-nycklar.json",
        ut=tmp_path / "kvs-andring.json",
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


def test_inga_andringar_ger_tomma_listor(filer: Filer) -> None:
    andring = _kor(
        filer, foregaende=_sitemap("/", STIG), ny=_sitemap("/", STIG), befintliga=_nycklar()
    )

    assert andring == {"Puts": [], "Deletes": []}


@pytest.mark.scenario("001", "us4_s7")
def test_us4_s7_en_forsvunnen_dj_sida_ger_en_put_till_om_oss(filer: Filer) -> None:
    andring = _kor(
        filer,
        foregaende=_sitemap("/", STIG, TURE),
        ny=_sitemap("/", STIG),
        befintliga=_nycklar(),
    )

    assert andring == {"Puts": [{"Key": TURE, "Value": OM_OSS}], "Deletes": []}


def test_en_aterpublicerad_dj_sida_ger_en_delete(filer: Filer) -> None:
    andring = _kor(
        filer, foregaende=_sitemap("/"), ny=_sitemap("/", TURE), befintliga=_nycklar(TURE)
    )

    assert andring == {"Puts": [], "Deletes": [{"Key": TURE}]}


def test_en_befintlig_omdirigering_ligger_kvar(filer: Filer) -> None:
    """Omdirigeringar läggs bara till (research R21, ändringen 2026-12-26 punkt 2)."""
    andring = _kor(filer, foregaende=_sitemap("/"), ny=_sitemap("/"), befintliga=_nycklar(TURE))

    assert andring == {"Puts": [], "Deletes": []}


def test_utan_foregaende_sitemap_laggs_ingen_omdirigering_till(filer: Filer) -> None:
    andring = _kor(filer, foregaende=None, ny=_sitemap("/", STIG), befintliga=_nycklar())

    assert not filer.foregaende.exists()
    assert andring == {"Puts": [], "Deletes": []}


def test_utan_foregaende_sitemap_skrivs_en_varning(
    filer: Filer, capsys: pytest.CaptureFixture[str]
) -> None:
    """En omdirigering som missas nu missas för gott, så loggen får en varning som när den
    föregående sitemapen inte går att tolka."""
    _kor(filer, foregaende=None, ny=_sitemap("/", STIG), befintliga=_nycklar())

    assert "::warning::" in capsys.readouterr().out


def test_utan_foregaende_sitemap_tas_en_aterpublicerad_omdirigering_bort(filer: Filer) -> None:
    andring = _kor(filer, foregaende=None, ny=_sitemap("/", TURE), befintliga=_nycklar(TURE))

    assert andring == {"Puts": [], "Deletes": [{"Key": TURE}]}


def test_en_foregaende_sitemap_som_inte_gar_att_tolka_raknas_som_saknad(
    filer: Filer, capsys: pytest.CaptureFixture[str]
) -> None:
    """Som i `scripts/indexnow.py`: ingen omdirigering läggs till, och loggen får en varning."""
    andring = _kor(filer, foregaende="<urlset", ny=_sitemap("/", TURE), befintliga=_nycklar(TURE))

    assert andring == {"Puts": [], "Deletes": [{"Key": TURE}]}
    assert "::warning::" in capsys.readouterr().out


def test_flera_forsvunna_dj_sidor_ger_en_put_var_i_ordning(filer: Filer) -> None:
    """Ordningen är sorterad, så att samma indata alltid ger samma fil."""
    andring = _kor(
        filer, foregaende=_sitemap("/", TURE, STIG), ny=_sitemap("/"), befintliga=_nycklar()
    )

    assert andring["Puts"] == [
        {"Key": STIG, "Value": OM_OSS},
        {"Key": TURE, "Value": OM_OSS},
    ]


@dataclass(frozen=True)
class Felfall:
    """Indata där en fil är fel: vilken fil, den nya sitemapen och nycklarna."""

    fel_fil: str
    ny: str
    befintliga: str


FELAKTIG_INDATA = {
    "ny sitemap som inte är XML": Felfall("ny", "<urlset", _nycklar()),
    "nycklar som inte är JSON": Felfall("befintliga", _sitemap("/"), "{inte json"),
    "nycklar utan Items": Felfall("befintliga", _sitemap("/"), json.dumps({"Nycklar": []})),
    "nyckel utan Key": Felfall(
        "befintliga", _sitemap("/"), json.dumps({"Items": [{"Value": OM_OSS}]})
    ),
}


@pytest.mark.parametrize("fall", FELAKTIG_INDATA.values(), ids=FELAKTIG_INDATA.keys())
def test_felaktig_indata_ger_ett_tydligt_fel(
    filer: Filer, capsys: pytest.CaptureFixture[str], fall: Felfall
) -> None:
    _forbered(filer, foregaende=_sitemap("/", STIG), ny=fall.ny, befintliga=fall.befintliga)

    assert omdirigeringar.main(filer.argument()) == 1

    assert str(getattr(filer, fall.fel_fil)) in capsys.readouterr().err
    assert not filer.ut.exists()


def test_saknad_ny_sitemap_ger_ett_tydligt_fel(
    filer: Filer, capsys: pytest.CaptureFixture[str]
) -> None:
    filer.befintliga.write_text(_nycklar(), encoding="utf-8")

    assert omdirigeringar.main(filer.argument()) == 1

    assert str(filer.ny) in capsys.readouterr().err
    assert not filer.ut.exists()
