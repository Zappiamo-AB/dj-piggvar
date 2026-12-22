"""Valideringen av konfigurationen (T047): prisregler, företagsuppgifter och text-id."""

import shutil
from pathlib import Path

import pytest

from djpiggvar.ingangar.validera import main, validera

ROT = Path(__file__).resolve().parents[2]


@pytest.fixture
def kopia(tmp_path: Path) -> Path:
    """En kopia av konfigurationen och språkfilen som testet kan ändra i."""
    for katalog in ("config", "content"):
        shutil.copytree(ROT / katalog, tmp_path / katalog)
    return tmp_path


def test_repots_konfiguration_ar_giltig() -> None:
    assert validera(ROT, ROT / "config" / "foretag.toml") == []


def test_saknad_text_rapporteras(kopia: Path) -> None:
    ui = kopia / "content" / "sv" / "ui.toml"
    ui.write_text(
        ui.read_text(encoding="utf-8").replace('baslada = "Baslåda"\n', ""), encoding="utf-8"
    )
    ui.write_text(
        ui.read_text(encoding="utf-8").replace("zon_ovriga_sverige =", "zon_ovriga =", 1),
        encoding="utf-8",
    )
    assert validera(kopia, kopia / "config" / "foretag.toml") == [
        "Texten saknas i ui.toml: prismodell.zon_ovriga_sverige",
        "Texten saknas i ui.toml: prisrader.baslada",
        "Texten saknas i ui.toml: tillvalsnamn.baslada",
    ]


def _ta_bort_ur_mejl(ui: Path, nyckel: str) -> None:
    """Tar bort nyckeln ur avsnittet [mejl], inte ur [prismodell], där samma namn finns."""
    fore, mejl = ui.read_text(encoding="utf-8").split("\n[mejl]\n")
    utan = "\n".join(rad for rad in mejl.split("\n") if not rad.startswith(f"{nyckel} ="))
    ui.write_text(f"{fore}\n[mejl]\n{utan}", encoding="utf-8")


@pytest.mark.parametrize(
    "zon",
    [
        "linkoping",
        "ostergotland",
        "goteborgsregionen",
        "goteborg_och_molndal",
        "ovriga_sverige",
    ],
)
def test_zon_utan_text_i_mejlet_rapporteras(kopia: Path, zon: str) -> None:
    """T331: varje zon i prisreglerna, också eventtypreglernas, behöver mejl.zon_<id>."""
    _ta_bort_ur_mejl(kopia / "content" / "sv" / "ui.toml", f"zon_{zon}")

    assert validera(kopia, kopia / "config" / "foretag.toml") == [
        f"Texten saknas i ui.toml: mejl.zon_{zon}"
    ]


def test_fel_i_prisreglerna_rapporteras(kopia: Path) -> None:
    regler = kopia / "config" / "prisregler.toml"
    regler.write_text(
        regler.read_text(encoding="utf-8").replace("pris = 3200", "pris = 3201"), encoding="utf-8"
    )
    fel = validera(kopia, kopia / "config" / "foretag.toml")
    assert len(fel) == 1
    assert fel[0].startswith("Prisreglerna: ")


def test_foretagsuppgifter_som_saknas_rapporteras(kopia: Path) -> None:
    fel = validera(kopia, kopia / "finns-inte.toml")
    assert len(fel) == 1
    assert fel[0].startswith("Företagsuppgifterna: ")


def test_kommandot_avslutar_med_kod_1_vid_fel(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    monkeypatch.setenv("DJPIGGVAR_FORETAG", str(tmp_path / "finns-inte.toml"))
    with pytest.raises(SystemExit) as avslut:
        main()
    assert avslut.value.code == 1
    assert "Företagsuppgifterna" in capsys.readouterr().err


def test_kommandot_godkanner_repot(capsys: pytest.CaptureFixture[str]) -> None:
    main()
    assert "giltig" in capsys.readouterr().out
