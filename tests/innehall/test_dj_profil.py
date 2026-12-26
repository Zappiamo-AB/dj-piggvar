"""DJ-profilerna i ögonblicksbilden och reglerna för `dj` (T112, FR-034, FR-035).

Fälten och gränserna står i contracts/innehallsmodell.md, avsnittet `dj`. Mixarna hör till US5
och prövas inte här. Ett fel nämner DJ:ns namn och fältets svenska etikett (FR-029).
"""

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.innehall import DjProfil, FelIInnehall, las_ogonblicksbild

DATA = Path(__file__).resolve().parents[1] / "data" / "innehall"
STIG = "DJ Stig"


def _stig() -> DjProfil:
    (dj,) = las_ogonblicksbild(DATA).djar()
    return dj


def _dokument(**andring: Any) -> dict[str, Any]:
    """Stigs dokument i ögonblicksbilden med fälten i `andring` ändrade."""
    (dokument,) = json.loads((DATA / "dj.json").read_text(encoding="utf-8"))
    return {**dokument, **andring}


def _skriv_djar(tmp_path: Path, dokument: list[dict[str, Any]]) -> Path:
    (tmp_path / "dj.json").write_text(json.dumps(dokument), encoding="utf-8")
    return tmp_path


def _las_en(tmp_path: Path, **andring: Any) -> DjProfil:
    (dj,) = las_ogonblicksbild(_skriv_djar(tmp_path, [_dokument(**andring)])).djar()
    return dj


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_djns_profil_lases_ur_ogonblicksbilden() -> None:
    dj = _stig()

    assert dj.namn == STIG
    assert dj.slug == "stig"
    assert dj.uppdaterad == date(2026, 12, 26)
    assert dj.kort_presentation.sv.startswith("Göteborgsbaserad DJ")
    assert dj.presentation.sv.startswith("<p>Stig har bakgrund inom både livemusik")


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_eventtyper_och_genrer_lases_i_ordning() -> None:
    dj = _stig()

    assert dj.eventtyper == (
        "brollop",
        "foretagsfest",
        "fodelsedag",
        "student",
        "klubb",
        "privatfest",
    )
    assert dj.genrer == ("Open format", "Klassisk house", "Pop", "Partydängor")


def test_stigs_foto_ar_jogghjulet_med_en_alternativtext_om_motivet() -> None:
    """Ägarens beslut 2026-12-26: fotot är `static/bilder/arkiv/img-1477.jpg`, varianterna
    heter `dj-stig-<bredd>.<format>`. Alternativtexten beskriver motivet (US4-3)."""
    dj = _stig()

    assert dj.foto is not None
    assert dj.foto.fil == "dj-stig"
    assert dj.foto.alt.sv.startswith("En hand på jogghjulet")


def test_stig_har_inget_artal_och_inga_sociala_lankar() -> None:
    """Utan årtal visas inte "DJ sedan"."""
    dj = _stig()

    assert dj.spelar_sedan is None
    assert dj.sociala_lankar == ()


def test_foto_spelar_sedan_och_sociala_lankar_lases(tmp_path: Path) -> None:
    dj = _las_en(
        tmp_path,
        foto={"fil": "stig", "alt": {"sv": "DJ Stig bakom DJ-bordet"}},
        spelar_sedan=2020,
        sociala_lankar=[{"tjanst": "soundcloud", "url": "https://soundcloud.com/exempel"}],
    )

    assert dj.foto is not None
    assert dj.foto.fil == "stig"
    assert dj.spelar_sedan == 2020
    assert [(lank.tjanst, lank.url) for lank in dj.sociala_lankar] == [
        ("soundcloud", "https://soundcloud.com/exempel")
    ]


def test_djarna_sorteras_efter_ordning(tmp_path: Path) -> None:
    """Om oss visar DJ:arna i den ordning redigerarna har valt (contracts/sajt.md)."""
    andra = _dokument(namn="Ture Exempel", slug="ture-exempel", ordning=1)
    forsta = _dokument(ordning=2)
    katalog = _skriv_djar(tmp_path, [forsta, andra])

    assert [dj.slug for dj in las_ogonblicksbild(katalog).djar()] == [
        "ture-exempel",
        "stig",
    ]


def test_utan_djar_ar_listan_tom(tmp_path: Path) -> None:
    assert las_ogonblicksbild(_skriv_djar(tmp_path, [])).djar() == ()


@pytest.mark.parametrize(
    ("andring", "etikett"),
    [
        pytest.param({"kort_presentation": {"sv": "x" * 161}}, "Kort presentation", id="lang"),
        pytest.param({"kort_presentation": {"sv": " "}}, "Kort presentation", id="tom"),
        pytest.param({"presentation": {"sv": " "}}, "Presentation", id="presentation"),
        pytest.param({"slug": "DJ_Stig"}, "Slug", id="slug"),
        pytest.param({"genrer": [f"Genre {n}" for n in range(11)]}, "Genrer", id="elva"),
        pytest.param({"genrer": ["x" * 31]}, "Genrer", id="lang_genre"),
        pytest.param(
            {"foto": {"fil": "stig", "alt": {"sv": " "}}}, "Alternativtext", id="alternativtext"
        ),
    ],
)
def test_fel_i_djns_falt_ger_fel_med_namnet_och_etiketten(
    tmp_path: Path, andring: dict[str, Any], etikett: str
) -> None:
    with pytest.raises(FelIInnehall, match=f"{STIG}.*{etikett}"):
        _las_en(tmp_path, **andring)


@pytest.mark.parametrize("namn", ["", "x" * 61], ids=["tomt", "for_langt"])
def test_namnet_ska_vara_1_till_60_tecken(tmp_path: Path, namn: str) -> None:
    with pytest.raises(FelIInnehall, match="Namn"):
        _las_en(tmp_path, namn=namn)


def test_tva_djar_far_inte_ha_samma_slug(tmp_path: Path) -> None:
    katalog = _skriv_djar(tmp_path, [_dokument(), _dokument(namn="Ture Exempel", ordning=2)])

    with pytest.raises(FelIInnehall, match="stig"):
        las_ogonblicksbild(katalog).djar()


@pytest.mark.parametrize("genrer", [[f"Genre {n}" for n in range(10)], ["x" * 30]])
def test_tio_genrer_med_30_tecken_ar_tillatet(tmp_path: Path, genrer: list[str]) -> None:
    assert len(_las_en(tmp_path, genrer=genrer).genrer) == len(genrer)
