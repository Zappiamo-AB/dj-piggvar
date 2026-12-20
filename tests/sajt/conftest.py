"""Bygger dist/ från ögonblicksbilden en gång per testkörning (research R15)."""

from pathlib import Path

import pytest

from djpiggvar.ingangar.bygg import Skripten, kor_bygget

ROT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def dist(tmp_path_factory: pytest.TempPathFactory) -> Path:
    utkatalog = tmp_path_factory.mktemp("dist")
    kor_bygget(
        utkatalog=utkatalog,
        innehall_katalog=ROT / "tests" / "data" / "innehall",
        foretag_fil=ROT / "tests" / "data" / "foretag.toml",
        skripten=Skripten(kompilera_js=False),
    )
    return utkatalog


@pytest.fixture(scope="session")
def html_sidor(dist: Path) -> dict[str, str]:
    return {
        str(fil.relative_to(dist)): fil.read_text(encoding="utf-8")
        for fil in sorted(dist.rglob("*.html"))
    }
