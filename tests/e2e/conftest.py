"""Bygger sajten med skript och startar den lokala servern för Playwright."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from djpiggvar.ingangar.bygg import kor_bygget
from djpiggvar.ingangar.dev_server import starta_i_bakgrunden

ROT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def bas_url(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    dist = tmp_path_factory.mktemp("dist")
    kor_bygget(
        utkatalog=dist,
        innehall_katalog=ROT / "tests" / "data" / "innehall",
        foretag_fil=ROT / "tests" / "data" / "foretag.toml",
    )
    server = starta_i_bakgrunden(dist)
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
