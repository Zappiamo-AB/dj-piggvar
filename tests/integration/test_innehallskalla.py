"""Bygget och den lokala servern säger vilken innehållskälla sajten byggdes från (T380).

Annars syns det inte när sajten byggs från ögonblicksbilden fast avsikten var Sanity. Bygget
nämner källan i sin utskrift och skriver den till `build/innehallskalla.txt` i arbetskatalogen,
och servern, som är en egen process, läser filen när den startar. Filen ligger inte i `dist/`,
eftersom `dist/` publiceras. Bygget från Sanity prövas i `test_bygg_fran_sanity.py`, och ett
bygge som fallerar i `test_bygg_innehallsfel.py`.

Serverns `main` körs med en låtsad server, så att ingen port öppnas.
"""

import re
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

from djpiggvar.ingangar import bygg, dev_server

ROT = Path(__file__).resolve().parents[2]
FORETAG = ROT / "tests" / "data" / "foretag.toml"
KALLFILEN = Path("build") / "innehallskalla.txt"


def test_bygget_sager_att_innehallet_kom_fran_ogonblicksbilden(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dist = tmp_path / "dist"
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DJPIGGVAR_FORETAG", str(FORETAG))
    monkeypatch.setattr(sys, "argv", ["bygg", "--ut", str(dist)])

    bygg.main()

    raden = rf"^Byggde \d+ sidor till {re.escape(str(dist))} från ögonblicksbilden$"
    assert re.search(raden, capsys.readouterr().out, re.MULTILINE)
    assert (tmp_path / KALLFILEN).read_text(encoding="utf-8").strip() == "ögonblicksbilden"
    assert list(dist.rglob("*innehallskalla*")) == []


@dataclass
class LatsadServer:
    """Sparar det som `main` har skrivit ut när servern börjar svara, och avslutas direkt."""

    capsys: pytest.CaptureFixture[str]
    utskrift: str | None = None

    def serve_forever(self) -> None:
        self.utskrift = self.capsys.readouterr().out
        raise KeyboardInterrupt

    def shutdown(self) -> None:
        return None


@pytest.fixture
def server(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> LatsadServer:
    """Den låtsade servern, med en egen arbetskatalog för `main`."""
    latsad = LatsadServer(capsys)
    argumenten = ["--dist", str(tmp_path / "dist"), "--utkorg", str(tmp_path / "utkorg")]
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["dev_server", *argumenten])
    monkeypatch.setattr(dev_server, "skapa_server", lambda *_: latsad)
    return latsad


def _raderna_vid_starten(server: LatsadServer) -> list[str]:
    dev_server.main()
    assert server.utskrift is not None, "servern startade inte"
    return server.utskrift.splitlines()


@pytest.mark.parametrize(
    "kallan", ["ögonblicksbilden", "Sanity-projektet abc123xy"], ids=["ogonblicksbild", "sanity"]
)
def test_servern_skriver_ut_kallan_nar_den_startar(
    kallan: str, server: LatsadServer, tmp_path: Path
) -> None:
    (tmp_path / "build").mkdir()
    (tmp_path / KALLFILEN).write_text(f"{kallan}\n", encoding="utf-8")

    assert f"Innehållet kommer från {kallan}" in _raderna_vid_starten(server)


def test_servern_startar_utan_uppgift_om_kallan(server: LatsadServer) -> None:
    raden = "Innehållskällan är okänd: build/innehallskalla.txt saknas"

    assert raden in _raderna_vid_starten(server)
