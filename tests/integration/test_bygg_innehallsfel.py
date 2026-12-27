"""Bygget skriver innehållsfelet till `build/innehallsfel.txt` och avslutar med felkod (T115,
US4-5, FR-029).

Vid ett innehållsfel (`FelIInnehall`) skriver kommandot `python -m djpiggvar.ingangar.bygg`
meddelandet, som redan har dokumentets namn och fältets etikett, till
`build/innehallsfel.txt` och avslutar med en felkod. `scripts/publiceringsfel.py` skickar sedan
meddelandet i felmejlet. Filen skrivs i arbetskatalogen, som i `publicera.yml` är repots rot.

Testet kör kommandots `main` med en kopia av ögonblicksbilden där DJ:n saknar presentation, ett
obligatoriskt fält som Studio kräver men som kan saknas i innehåll som skapats via API:t.
"""

import json
import shutil
import sys
from pathlib import Path

import pytest

from djpiggvar.ingangar import bygg
from djpiggvar.innehall import InnehallsKalla, las_ogonblicksbild

ROT = Path(__file__).resolve().parents[2]
INNEHALL = ROT / "tests" / "data" / "innehall"
FORETAG = ROT / "tests" / "data" / "foretag.toml"
DOKUMENTET = "DJ:n 'DJ Stig'"
FALTET = "Presentation saknas"


def _innehall_utan_presentation(katalog: Path) -> Path:
    """En kopia av ögonblicksbilden där DJ:n saknar fältet presentation."""
    shutil.copytree(INNEHALL, katalog)
    fil = katalog / "dj.json"
    djar = json.loads(fil.read_text(encoding="utf-8"))
    for dj in djar:
        dj.pop("presentation", None)
    fil.write_text(json.dumps(djar), encoding="utf-8")
    return katalog


def _kor_bygget(monkeypatch: pytest.MonkeyPatch, arbetskatalog: Path) -> int | str | None:
    """Kör kommandot i arbetskatalogen med den trasiga ögonblicksbilden och ger utgångskoden."""
    trasigt = _innehall_utan_presentation(arbetskatalog / "innehall")

    def las_trasigt(_katalog: Path) -> InnehallsKalla:
        return las_ogonblicksbild(trasigt)

    monkeypatch.chdir(arbetskatalog)
    monkeypatch.setenv("DJPIGGVAR_FORETAG", str(FORETAG))
    monkeypatch.setattr(bygg, "las_ogonblicksbild", las_trasigt)
    monkeypatch.setattr(sys, "argv", ["bygg", "--ut", str(arbetskatalog / "dist")])
    try:
        return bygg.main()
    except SystemExit as utgang:
        return utgang.code


def _innehallsfelet(arbetskatalog: Path) -> str:
    return (arbetskatalog / "build" / "innehallsfel.txt").read_text(encoding="utf-8")


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_bygget_avslutar_med_felkod_vid_innehallsfel(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert _kor_bygget(monkeypatch, tmp_path) not in (0, None)


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_bygget_skriver_sida_och_falt_till_innehallsfel_txt(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _kor_bygget(monkeypatch, tmp_path)

    innehallsfelet = _innehallsfelet(tmp_path)
    assert DOKUMENTET in innehallsfelet
    assert FALTET in innehallsfelet
