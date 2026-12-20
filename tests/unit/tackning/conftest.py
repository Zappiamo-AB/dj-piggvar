"""Fixturerna för täckningen och kravmatrisen (T288, T289, spec 002 US5, research R43).

Projektet, datan och hur skripten körs står i `tackningsprojekt.py`.
"""

import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from tackningsprojekt import KorSkript, Projekt, kor, skapa_projektet


@pytest.fixture(scope="session")
def orort_projekt(tmp_path_factory: pytest.TempPathFactory) -> Projekt:
    """Projektet med täckningsdata för alla nivåer, som inget test ändrar i."""
    return skapa_projektet(tmp_path_factory.mktemp("tackning"))


@pytest.fixture
def projekt(orort_projekt: Projekt, tmp_path: Path) -> Projekt:
    """En kopia av projektet och datan, som testet får ändra i."""
    kopia = Projekt(rot=tmp_path / "projekt", data=tmp_path / "data")
    shutil.copytree(orort_projekt.rot, kopia.rot)
    shutil.copytree(orort_projekt.data, kopia.data)
    return kopia


@pytest.fixture(scope="session")
def kor_skript() -> KorSkript:
    """Kör `tackning`, `tackningsgrind` eller `kravmatris` mot ett projekt."""
    return kor
