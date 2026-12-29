"""Bygget skriver innehållsfelet till `build/innehallsfel.txt` och avslutar med felkod (T115,
US4-5, FR-029).

Vid ett innehållsfel (`FelIInnehall`) skriver kommandot `python -m djpiggvar.ingangar.bygg`
meddelandet, som redan har dokumentets namn och fältets etikett, till
`build/innehallsfel.txt` och avslutar med en felkod. `scripts/publiceringsfel.py` skickar sedan
meddelandet i felmejlet. Filen skrivs i arbetskatalogen, som i `publicera.yml` är repots rot.

Testet kör kommandots `main` med en kopia av ögonblicksbilden där DJ:n saknar ett obligatoriskt
fält: presentationen, namnet (T404) eller ordningen (T405). Studio kräver fälten, men de kan saknas
i innehåll som skapats via API:t.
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


def _innehall_dar_djn_saknar(falt: str, katalog: Path) -> Path:
    """En kopia av ögonblicksbilden där DJ:n saknar fältet."""
    shutil.copytree(INNEHALL, katalog)
    fil = katalog / "dj.json"
    djar = json.loads(fil.read_text(encoding="utf-8"))
    for dj in djar:
        dj.pop(falt, None)
    fil.write_text(json.dumps(djar), encoding="utf-8")
    return katalog


def _kor_bygget(
    monkeypatch: pytest.MonkeyPatch, arbetskatalog: Path, saknat_falt: str = "presentation"
) -> int | str | None:
    """Kör kommandot i arbetskatalogen med den trasiga ögonblicksbilden och ger utgångskoden."""
    trasigt = _innehall_dar_djn_saknar(saknat_falt, arbetskatalog / "innehall")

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


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize(
    ("saknat_falt", "felet"),
    [
        ("namn", "DJ:n med slug 'stig': Namn saknas."),
        ("ordning", "DJ:n 'DJ Stig': Ordning saknas."),
    ],
    ids=["namn", "ordning"],
)
def test_us4_s5_en_dj_utan_namn_eller_ordning_nar_innehallsfel_txt(
    saknat_falt: str, felet: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert _kor_bygget(monkeypatch, tmp_path, saknat_falt) not in (0, None)

    assert _innehallsfelet(tmp_path).strip() == felet


def test_ett_bygge_som_fallerar_lamnar_ingen_innehallskalla(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Källan skrivs först när bygget har lyckats (T380)."""
    _kor_bygget(monkeypatch, tmp_path)

    assert not (tmp_path / "build" / "innehallskalla.txt").exists()
