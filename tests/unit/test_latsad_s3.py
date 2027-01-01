"""Den låtsade `aws` beter sig som AWS CLI (`latsad_s3.py`, T445), så att testerna av
driftsättningen går att lita på."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import latsad_s3
from latsad_s3 import Bucket, Objekt

ADRESSEN = "s3://exempel"
METADATA = {"omdirigering": "/om-oss/"}


@pytest.fixture
def bucket(tmp_path: Path) -> Bucket:
    return Bucket(tmp_path / "bucket")


@pytest.fixture
def katalogen(tmp_path: Path) -> Path:
    """En lokal katalog med en sida och en CSS-fil."""
    dist = tmp_path / "dist"
    (dist / "a").mkdir(parents=True)
    (dist / "a" / "index.html").write_text("sidan", encoding="utf-8")
    (dist / "sajt.css").write_text("css", encoding="utf-8")
    return dist


def _aws(bucket: Bucket, *argument: str) -> int:
    return latsad_s3.kor(bucket.katalog, list(argument))


def test_synken_ror_bara_det_som_filtren_tar_med(bucket: Bucket, katalogen: Path) -> None:
    for nyckel in ("gammal.css", "gammal.html", "undantagen.css"):
        bucket.lagg_in(nyckel, Objekt("förra"))
    filtren = ("--exclude", "*", "--include", "*.css", "--exclude", "undantagen.css")

    assert _aws(bucket, "s3", "sync", f"{katalogen}/", f"{ADRESSEN}/", "--delete", *filtren) == 0

    assert bucket.handelserna() == ["PUT sajt.css", "DELETE gammal.css"]


def test_synken_laddar_inte_upp_en_fil_som_ar_oandrad(bucket: Bucket, katalogen: Path) -> None:
    for _ in range(2):
        assert _aws(bucket, "s3", "sync", str(katalogen), ADRESSEN) == 0

    assert bucket.handelserna() == ["PUT a/index.html", "PUT sajt.css"]


def test_synken_fallerar_men_fortsatter_nar_en_fil_nekas(bucket: Bucket, katalogen: Path) -> None:
    bucket.neka("PUT", "a/index.html")

    assert _aws(bucket, "s3", "sync", str(katalogen), ADRESSEN) == 1
    assert bucket.handelserna() == ["PUT sajt.css"]


def test_en_nekad_fil_gar_att_ladda_upp_nar_den_tillats_igen(
    bucket: Bucket, katalogen: Path
) -> None:
    bucket.neka("PUT", "sajt.css")
    bucket.tillat("PUT", "sajt.css")

    assert _aws(bucket, "s3", "sync", str(katalogen), ADRESSEN) == 0
    assert "sajt.css" in bucket.objekten()


@pytest.mark.parametrize("metadata", ["omdirigering=/om-oss/", '{"Omdirigering": "/om-oss/"}'])
@pytest.mark.parametrize(
    "kommandot",
    [
        ("s3", "cp", "{fil}", f"{ADRESSEN}/a/index.html"),
        ("s3", "cp", "{fil}", f"{ADRESSEN}/a/"),
        ("s3", "cp", "--recursive", "{katalog}", f"{ADRESSEN}/"),
        ("s3", "sync", "{katalog}", ADRESSEN),
        ("s3api", "put-object", "--bucket", "exempel", "--key", "a/index.html", "--body", "{fil}"),
    ],
    ids=["cp", "cp_till_katalog", "cp_recursive", "sync", "put_object"],
)
def test_metadatat_foljer_med(
    kommandot: tuple[str, ...], metadata: str, bucket: Bucket, katalogen: Path
) -> None:
    fil = katalogen / "a" / "index.html"
    argument = [del_.format(fil=fil, katalog=katalogen) for del_ in kommandot]

    assert _aws(bucket, *argument, "--metadata", metadata, "--cache-control", "no-cache") == 0

    objektet = bucket.objekten()["a/index.html"]
    assert (objektet.innehall, objektet.metadata) == ("sidan", METADATA)
    assert objektet.cache_control == "no-cache"


def test_cp_laser_fran_standard_in(bucket: Bucket) -> None:
    kod = "import latsad_s3, pathlib, sys; latsad_s3.kor(pathlib.Path(sys.argv[1]), sys.argv[2:])"
    subprocess.run(
        [sys.executable, "-c", kod, str(bucket.katalog), "s3", "cp", "-", f"{ADRESSEN}/lista.json"],
        input="{}",
        text=True,
        check=True,
        env={**os.environ, "PYTHONPATH": str(Path(__file__).parent)},
    )

    assert bucket.objekten()["lista.json"].innehall == "{}"


LASNINGARNA = {
    "cp": ("s3", "cp", f"{ADRESSEN}/lista.json", "-"),
    "get_object": ("s3api", "get-object", "--bucket", "exempel", "--key", "lista.json", "-"),
    "head_object": ("s3api", "head-object", "--bucket", "exempel", "--key", "lista.json"),
}


@pytest.mark.parametrize(
    ("lasningen", "felet"),
    [
        ("cp", (1, "(404)")),
        ("get_object", (254, "(NoSuchKey)")),
        ("head_object", (254, "(404)")),
    ],
)
def test_ett_objekt_som_saknas_ger_felet_fran_aws_cli(
    lasningen: str, felet: tuple[int, str], bucket: Bucket, capsys: pytest.CaptureFixture[str]
) -> None:
    koden, texten = felet

    assert _aws(bucket, *LASNINGARNA[lasningen]) == koden
    assert texten in capsys.readouterr().err


@pytest.mark.parametrize(
    ("lasningen", "felet"),
    [
        ("cp", (1, "(403)")),
        ("get_object", (254, "(AccessDenied)")),
        ("head_object", (254, "(403)")),
    ],
)
def test_ett_objekt_som_nekas_ger_ett_annat_fel(
    lasningen: str, felet: tuple[int, str], bucket: Bucket, capsys: pytest.CaptureFixture[str]
) -> None:
    koden, texten = felet
    bucket.neka("GET", "lista.json")

    assert _aws(bucket, *LASNINGARNA[lasningen]) == koden
    assert texten in capsys.readouterr().err


@pytest.mark.parametrize("lasningen", ["cp", "get_object"])
def test_innehallet_gar_att_lasa(
    lasningen: str, bucket: Bucket, capsys: pytest.CaptureFixture[str]
) -> None:
    bucket.lagg_in("lista.json", Objekt("{}"))

    assert _aws(bucket, *LASNINGARNA[lasningen]) == 0
    assert capsys.readouterr().out == "{}"


def test_listan_over_objekt_foljer_prefixet(
    bucket: Bucket, capsys: pytest.CaptureFixture[str]
) -> None:
    for nyckel in ("dj/stig/index.html", "index.html"):
        bucket.lagg_in(nyckel, Objekt("sidan"))

    lista = ("s3api", "list-objects-v2", "--bucket", "exempel", "--prefix", "dj/")
    assert _aws(bucket, *lista, "--query", "Contents[].Key") == 0
    assert capsys.readouterr().out.strip() == '["dj/stig/index.html"]'


def test_keyvaluestore_finns_inte(bucket: Bucket) -> None:
    """Den ingår inte i CloudFronts plan Free (research R63)."""
    assert _aws(bucket, "cloudfront-keyvaluestore", "list-keys") == latsad_s3.OKANT_KOMMANDO
