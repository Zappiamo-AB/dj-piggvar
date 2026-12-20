"""Source maps bara i testbygget (T288, research R43 punkt 3, ägarens beslut 2026-12-20).

TypeScript-täckningen under e2e räknas om till `frontend/src/*.ts` med source maps från
`tsc`. Den driftsatta `dist/` får inga `.map`-filer och ingen `sourceMappingURL`.

Gränssnittet som testerna förutsätter:

- `kor_bygget(..., source_maps: bool = False)` i `djpiggvar.ingangar.bygg`. Med
  `source_maps=True` skriver `tsc` en `.map`-fil bredvid varje skript i `js/` och en
  `sourceMappingURL` i skriptet. Fixturen `dist` i `tests/e2e/conftest.py` bygger så.
- Kommandot `python -m djpiggvar.ingangar.bygg`, som driftsättningen kör, bygger med
  förvalet och får inga source maps. `frontend/tsconfig.json` har då `sourceMap: false`,
  eller så sätter bygget flaggan för `tsc`.
"""

import json
import sys
from pathlib import Path

import pytest

from djpiggvar.ingangar import bygg

ROT = Path(__file__).resolve().parents[2]
FORETAG = ROT / "tests" / "data" / "foretag.toml"
SOURCE_MAP_ADRESSEN = "sourceMappingURL"


def _skripten(dist: Path) -> list[Path]:
    skripten = sorted((dist / "js").glob("*.js"))
    assert skripten, f"bygget har inga skript i {dist / 'js'}"
    return skripten


@pytest.fixture(scope="module")
def driftsatt_dist(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """`dist/` byggd med kommandot som driftsättningen kör."""
    utkatalog = tmp_path_factory.mktemp("driftsatt") / "dist"
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setenv("DJPIGGVAR_FORETAG", str(FORETAG))
        monkeypatch.setattr(sys, "argv", ["bygg", "--ut", str(utkatalog)])
        bygg.main()
    return utkatalog


@pytest.fixture(scope="module")
def testbygget(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """`dist/` byggd som fixturen `dist` i `tests/e2e/conftest.py` bygger den."""
    utkatalog = tmp_path_factory.mktemp("testbygget") / "dist"
    bygg.kor_bygget(
        utkatalog=utkatalog,
        innehall_katalog=ROT / "tests" / "data" / "innehall",
        foretag_fil=FORETAG,
        source_maps=True,
    )
    return utkatalog


def test_driftsatta_bygget_har_inga_map_filer(driftsatt_dist: Path) -> None:
    _skripten(driftsatt_dist)

    assert sorted(driftsatt_dist.rglob("*.map")) == []


def test_driftsatta_skripten_pekar_inte_pa_source_maps(driftsatt_dist: Path) -> None:
    med_adressen = [
        skriptet.name
        for skriptet in _skripten(driftsatt_dist)
        if SOURCE_MAP_ADRESSEN in skriptet.read_text(encoding="utf-8")
    ]

    assert med_adressen == []


def test_testbygget_har_en_source_map_per_skript(testbygget: Path) -> None:
    utan_map = [
        skriptet.name
        for skriptet in _skripten(testbygget)
        if not skriptet.with_name(skriptet.name + ".map").is_file()
    ]

    assert utan_map == []


def test_testbyggets_skript_pekar_pa_sin_source_map(testbygget: Path) -> None:
    utan_adressen = [
        skriptet.name
        for skriptet in _skripten(testbygget)
        if f"{SOURCE_MAP_ADRESSEN}={skriptet.name}.map" not in skriptet.read_text(encoding="utf-8")
    ]

    assert utan_adressen == []


def test_testbyggets_source_maps_pekar_pa_typescript_i_frontend(testbygget: Path) -> None:
    kallorna = [
        kalla
        for karta in sorted((testbygget / "js").glob("*.js.map"))
        for kalla in json.loads(karta.read_text(encoding="utf-8"))["sources"]
    ]

    assert kallorna, "testbygget har inga source maps"
    assert all(kalla.endswith(".ts") and "frontend/src/" in kalla for kalla in kallorna), kallorna


def test_ett_okant_nyckelord_for_skripten_ger_ett_fel_som_namnger_det(tmp_path: Path) -> None:
    """Ett stavfel som `source_map=True` får inte ge ett bygge utan source maps i tysthet.
    Felet kommer innan bygget läser något, så katalogerna behöver inte finnas."""
    with pytest.raises(TypeError, match="source_map"):
        bygg.kor_bygget(
            utkatalog=tmp_path / "dist",
            innehall_katalog=tmp_path / "finns-inte",
            foretag_fil=tmp_path / "finns-inte.toml",
            source_map=True,
        )
