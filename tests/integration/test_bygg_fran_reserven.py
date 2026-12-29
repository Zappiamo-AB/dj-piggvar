"""Bygget sparar svaren från Sanity och kan bygga från dem (T409, FR-029, research R61 punkt 4).

`--innehall sanity` sparar svaren som de kom i `build/sanity-svaret.json`. `--innehall reserv
--reserv <fil>` bygger från en sådan fil utan att fråga Sanity om dokument, genom samma tolkning
som ett vanligt bygge, så att den nya kodens regler gäller. Bilderna hämtas från bildcachen
eller Sanity.

Först byggs sajten från det låtsade Sanity i `test_bygg_fran_sanity.py`. Sedan byggs den från
reserven i samma arbetskatalog, när Sanity inte svarar alls, så att bilderna kommer ur cachen.
"""

import filecmp
import json
import shutil
import sys
import urllib.error
import urllib.request
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.ingangar import bygg
from djpiggvar.innehall import las_ogonblicksbild

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "tests" / "integration"))

import test_bygg_fran_sanity as fran_sanity  # noqa: E402

SVARET = Path("build") / "sanity-svaret.json"
INNEHALLSFELET = Path("build") / "innehallsfel.txt"
RESERVEN = "reserven.json"

Dokument = dict[str, Any]


@dataclass
class SanitySvararInte:
    """Byter ut `urllib.request.urlopen`. Varje anrop sparas och fallerar."""

    adresser: list[str] = field(default_factory=list)

    def __call__(self, forfragan: str | urllib.request.Request, **_: Any) -> None:
        adress = forfragan if isinstance(forfragan, str) else forfragan.full_url
        self.adresser.append(adress)
        raise urllib.error.URLError("Sanity svarar inte")

    def fragor(self) -> list[str]:
        return [adress for adress in self.adresser if "/data/query/" in adress]


@dataclass(frozen=True)
class Byggena:
    """Arbetskatalogen efter båda byggena, med sajten från Sanity i `dist/` och den från reserven
    i `dist-reserv/`, och anropen som bygget från reserven gjorde."""

    arbetskatalog: Path
    anropen: SanitySvararInte


def _dokumenten_i(varde: Any) -> Iterator[Dokument]:
    """Varje objekt med `_id` i svaren, oavsett hur filen grupperar dem."""
    if isinstance(varde, dict) and "_id" in varde:
        yield varde
    delar = varde.values() if isinstance(varde, dict) else varde
    if isinstance(varde, dict | list):
        for del_ in delar:
            yield from _dokumenten_i(del_)


def _kor_bygget(miljo: pytest.MonkeyPatch, *argument: str) -> None:
    miljo.setattr(sys, "argv", ["bygg", *argument])
    bygg.main()


def _satt_miljon(miljo: pytest.MonkeyPatch, arbetskatalog: Path) -> None:
    miljo.chdir(arbetskatalog)
    miljo.setenv("SANITY_PROJEKT_ID", fran_sanity.PROJEKT)
    miljo.setenv("DJPIGGVAR_FORETAG", str(fran_sanity.FORETAG))


@pytest.fixture(scope="module")
def efter_sanity(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Arbetskatalogen efter bygget från Sanity."""
    katalog = tmp_path_factory.mktemp("reserv")
    with pytest.MonkeyPatch.context() as miljo:
        _satt_miljon(miljo, katalog)
        natet = fran_sanity.LatsatSanity(fran_sanity._dokumenten())
        miljo.setattr(urllib.request, "urlopen", natet)
        _kor_bygget(miljo, "--innehall", "sanity", "--ut", str(katalog / "dist"))
    return katalog


@pytest.fixture(scope="module")
def byggena(efter_sanity: Path) -> Byggena:
    """Bygget från reserven, utan det sparade innehållet från det första bygget."""
    shutil.copy(efter_sanity / SVARET, efter_sanity / RESERVEN)
    shutil.rmtree(efter_sanity / "build" / "innehall")
    anropen = SanitySvararInte()
    ut = str(efter_sanity / "dist-reserv")
    with pytest.MonkeyPatch.context() as miljo:
        _satt_miljon(miljo, efter_sanity)
        miljo.setattr(urllib.request, "urlopen", anropen)
        _kor_bygget(miljo, "--innehall", "reserv", "--reserv", RESERVEN, "--ut", ut)
    return Byggena(efter_sanity, anropen)


def test_bygget_fran_sanity_sparar_svaren_som_de_kom(efter_sanity: Path) -> None:
    """Dokumenten har Sanitys form, med `_updatedAt` och rik text som block."""
    svaren = json.loads((efter_sanity / SVARET).read_text(encoding="utf-8"))
    sparade = {dokument["_id"]: dokument for dokument in _dokumenten_i(svaren)}

    assert sparade == {d["_id"]: d for d in fran_sanity._dokumenten()}


def test_reserven_byggs_utan_att_fraga_sanity_om_dokument(byggena: Byggena) -> None:
    assert (byggena.arbetskatalog / "dist-reserv" / "index.html").is_file()
    assert byggena.anropen.fragor() == []


def _filerna(katalog: Path) -> list[str]:
    return sorted(str(f.relative_to(katalog)) for f in katalog.rglob("*") if f.is_file())


def test_sajten_fran_reserven_ar_densamma_som_fran_sanity(byggena: Byggena) -> None:
    """Samma tolkning, och bilderna ur bildcachen."""
    fran_reserven = byggena.arbetskatalog / "dist-reserv"
    fran_svaren = byggena.arbetskatalog / "dist"
    filerna = _filerna(fran_svaren)

    assert _filerna(fran_reserven) == filerna
    assert filecmp.cmpfiles(fran_svaren, fran_reserven, filerna, shallow=False)[1:] == ([], [])


def test_bygget_fran_reserven_sparar_innehallet_for_sajttesterna(byggena: Byggena) -> None:
    innehallet = las_ogonblicksbild(byggena.arbetskatalog / "build" / "innehall")

    assert innehallet.sidor()["start"].uppdaterad == fran_sanity.SANITYS_DATUM


def _skriv_reserv_dar_djn_saknar_namn(svaret: Path, reserven: Path) -> None:
    svaren = json.loads(svaret.read_text(encoding="utf-8"))
    (djn,) = [d for d in _dokumenten_i(svaren) if d["_type"] == "dj"]
    del djn["namn"]
    reserven.write_text(json.dumps(svaren), encoding="utf-8")


def test_ett_innehallsfel_i_reserven_stoppar_bygget(
    efter_sanity: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Reserven prövas av den nya koden, med samma fel som ett vanligt bygge."""
    _skriv_reserv_dar_djn_saknar_namn(efter_sanity / SVARET, tmp_path / RESERVEN)
    _satt_miljon(monkeypatch, tmp_path)
    monkeypatch.setattr(urllib.request, "urlopen", SanitySvararInte())
    argumenten = ("--innehall", "reserv", "--reserv", RESERVEN, "--ut", str(tmp_path / "dist"))

    with pytest.raises(SystemExit) as utgangen:
        _kor_bygget(monkeypatch, *argumenten)

    assert utgangen.value.code not in (0, None)
    felet = (tmp_path / INNEHALLSFELET).read_text(encoding="utf-8").strip()
    assert felet == "DJ:n med slug 'stig': Namn saknas."


def test_innehallet_reserv_kraver_filen(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _satt_miljon(monkeypatch, tmp_path)

    with pytest.raises(SystemExit) as utgangen:
        _kor_bygget(monkeypatch, "--innehall", "reserv", "--ut", str(tmp_path / "dist"))

    assert utgangen.value.code not in (0, None)
    assert "--reserv" in f"{utgangen.value.code}{capsys.readouterr().err}"
