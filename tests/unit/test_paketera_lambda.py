"""Skriptet som paketerar Lambda-koden till build/lambda.zip (research R4, T186).

Paketet ska ha förkompilerade .pyc-filer för Python 3.13, Lambdans körmiljö, så att Python inte
kompilerar om vid varje kall start (/var/task är skrivskyddad). Filerna ska vara hash-baserade
utan kontroll (PEP 552), så att tidsstämplarna i zip-filen inte spelar roll.

Skriptet körs på en kopia av repots filer i en tillfällig katalog, så att repots build/ inte rörs.
Det hämtar körberoendena med `uv pip install`, som tar ungefär en sekund när uv:s cache är varm.
"""

import shutil
import subprocess
import zipfile
from pathlib import Path, PurePosixPath

import pytest

ROT = Path(__file__).resolve().parents[2]
KATALOGER = ["src/djpiggvar", "content", "config", "data", "templates"]
FILER = ["scripts/paketera_lambda.sh", "pyproject.toml", "uv.lock"]

# Python 3.13:s magiska nummer (3571) följt av \r\n, de fyra första byten i en .pyc-fil.
MAGISKT_NUMMER_3_13 = b"\xf3\r\r\n"
# Flaggfältet i .pyc-huvudet (PEP 552): bit 0 betyder hash-baserad, bit 1 att källan kontrolleras.
HASH_UTAN_KONTROLL = 0b01

PROVADE_FILER = [
    "djpiggvar/ingangar/lambda_api.py",
    "jinja2/__init__.py",
    "pydantic/__init__.py",
]


def _kopiera_repot(mal: Path) -> None:
    for katalog in KATALOGER:
        shutil.copytree(ROT / katalog, mal / katalog)
    for fil in FILER:
        (mal / fil).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROT / fil, mal / fil)


@pytest.fixture(scope="module")
def paketet(tmp_path_factory: pytest.TempPathFactory) -> zipfile.ZipFile:
    kopia = tmp_path_factory.mktemp("repo")
    _kopiera_repot(kopia)
    subprocess.run(["bash", "scripts/paketera_lambda.sh"], cwd=kopia, check=True)
    return zipfile.ZipFile(kopia / "build" / "lambda.zip")


def _pyc_for(py_fil: str) -> str:
    """Sökvägen där Python 3.13 letar efter den förkompilerade filen till en .py-fil."""
    fil = PurePosixPath(py_fil)
    return str(fil.parent / "__pycache__" / f"{fil.stem}.cpython-313.pyc")


def _py_filer_utan_pyc(paket: zipfile.ZipFile) -> list[str]:
    namn = set(paket.namelist())
    py_filer = [n for n in namn if n.endswith(".py")]
    return sorted(py for py in py_filer if _pyc_for(py) not in namn)


def _pyc_huvud(paket: zipfile.ZipFile, py_fil: str) -> bytes:
    """De 16 första byten i .pyc-filen, eller inget om filen saknas i paketet."""
    pyc = _pyc_for(py_fil)
    if pyc not in paket.namelist():
        return b""
    return paket.read(pyc)[:16]


def _flaggor(pyc_huvud: bytes) -> int:
    """Flaggfältet: byte 4–7 i .pyc-huvudet, little-endian."""
    return int.from_bytes(pyc_huvud[4:8], "little")


def test_paketet_har_en_pyc_for_python_3_13_till_varje_py_fil(paketet: zipfile.ZipFile) -> None:
    assert _py_filer_utan_pyc(paketet) == []


@pytest.mark.parametrize("py_fil", PROVADE_FILER)
def test_paketet_har_pyc_for_python_3_13(paketet: zipfile.ZipFile, py_fil: str) -> None:
    assert _pyc_for(py_fil) in paketet.namelist()


@pytest.mark.parametrize("py_fil", PROVADE_FILER)
def test_pyc_filen_ar_kompilerad_for_python_3_13(paketet: zipfile.ZipFile, py_fil: str) -> None:
    huvud = _pyc_huvud(paketet, py_fil)
    assert huvud[:4] == MAGISKT_NUMMER_3_13


@pytest.mark.parametrize("py_fil", PROVADE_FILER)
def test_pyc_filen_ar_hash_baserad_utan_kontroll(paketet: zipfile.ZipFile, py_fil: str) -> None:
    huvud = _pyc_huvud(paketet, py_fil)
    assert _flaggor(huvud) == HASH_UTAN_KONTROLL
