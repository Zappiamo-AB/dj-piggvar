"""Skriptet som avgör om en PR kan ändra sajten (research R30, T191, T465)."""

import subprocess
import sys
from pathlib import Path

ROT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROT / "tests" / "unit"), str(ROT / "scripts")]

import prhandelser  # noqa: E402
import pytest  # noqa: E402

import sajtandring as skript  # noqa: E402

UNDANTAG = ["docs/**", "**/*.md"]


def test_bara_dokument_paverkar_inte_sajten() -> None:
    filer = ["docs/drift.md", "specs/001/tasks.md", "README.md"]
    assert not skript.paverkar_sajten(filer, UNDANTAG)


def test_en_mall_bland_dokumenten_paverkar_sajten() -> None:
    filer = ["docs/drift.md", "src/djpiggvar/mallar/bas.html"]
    assert skript.paverkar_sajten(filer, UNDANTAG)


def test_inga_filer_raknas_som_en_andring() -> None:
    assert skript.paverkar_sajten([], UNDANTAG)


def test_enkel_stjarna_stannar_vid_snedstreck() -> None:
    assert skript.som_regex("docs/*").fullmatch("docs/drift.md")
    assert not skript.som_regex("docs/*").fullmatch("docs/doman/ordlista.md")


def test_dubbel_stjarna_matchar_flera_nivaer() -> None:
    assert skript.som_regex("docs/**").fullmatch("docs/doman/ordlista.md")


def test_punkt_i_monstret_ar_ingen_jokertecken() -> None:
    assert not skript.som_regex(".mcp.json").fullmatch("xmcpxjson")


def test_lasning_av_paths_ignore_stannar_vid_listans_slut() -> None:
    yaml_text = """\
on:
  pull_request:
    # kommentar
    paths-ignore:
      # också en kommentar
      - "docs/**"
      - "**/*.md"

permissions:
  contents: write
"""
    assert skript.las_undantag(yaml_text) == ["docs/**", "**/*.md"]


# --- Prövat mot den verkliga listan ---------------------------------------------------------------


def _granskningens_undantag() -> list[str]:
    return skript.las_undantag(skript.ARBETSFLODE.read_text(encoding="utf-8"))


def test_hela_listan_i_granskningens_arbetsflode_lases() -> None:
    """En rad i fel form mitt i listan avbryter läsningen tyst, så listan jämförs med YAML:en."""
    utlosaren = prhandelser.arbetsfloden.utlosarna(prhandelser.GRANSKNING)["pull_request"]

    assert "docs/**" in _granskningens_undantag()
    assert _granskningens_undantag() == utlosaren["paths-ignore"]


@pytest.mark.parametrize("fil", [".github/workflows/ci.yml", "scripts/sajtandring.py"])
def test_en_andring_av_ci_eller_skriptet_provas_av_jobbet(fil: str) -> None:
    assert skript.paverkar_sajten([fil], _granskningens_undantag())


def _filerna_i_repot() -> list[str]:
    svar = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROT, capture_output=True, text=True, check=True
    )
    return [fil for fil in svar.stdout.split("\0") if fil]


def _granskningen_startar(fil: str) -> bool:
    return prhandelser.startar(
        prhandelser.GRANSKNING, prhandelser.MARKERAD_SOM_KLAR, andrade=(fil,)
    )


@pytest.mark.scenario("002", "us1_s9")
def test_002_us1_s9_granskningen_startar_for_varje_fil_som_far_ci_att_kora_end_to_end() -> None:
    """Annars publiceras underlaget inte när PR:en blir klar, och städas inte när den stängs."""
    undantag = _granskningens_undantag()
    provas_av_ci = [f for f in _filerna_i_repot() if skript.paverkar_sajten([f], undantag)]

    assert provas_av_ci
    assert [fil for fil in provas_av_ci if not _granskningen_startar(fil)] == []


# --- Studio (T378) --------------------------------------------------------------------------------

STUDIO = [
    "cms/schemas/dj.ts",
    "cms/package-lock.json",
    "tests/sanity/test_us4_innehall.py",
    "tests/innehall/test_studioregler.py",
    "tests/data/sanity/ogiltiga.ndjson",
    ".github/workflows/sanity.yml",
]
SAJTEN = [
    "src/djpiggvar/innehall/adaptrar/sanity.py",
    "templates/delar/sektioner.html.j2",
    "content/sv/ui.toml",
    "tests/data/innehall/dj.json",
    "tests/sajt/test_us3_sidor.py",
]


@pytest.mark.parametrize("fil", STUDIO)
def test_en_fil_i_studio_eller_dess_tester_bygger_inte_sajten(fil: str) -> None:
    assert not skript.paverkar_sajten([fil], _granskningens_undantag())


def test_en_pr_med_bara_studio_bygger_inte_sajten() -> None:
    assert not skript.paverkar_sajten(STUDIO, _granskningens_undantag())


@pytest.mark.parametrize("fil", SAJTEN)
def test_en_pr_som_andrar_studio_och_sajten_bygger_sajten(fil: str) -> None:
    assert skript.paverkar_sajten([*STUDIO, fil], _granskningens_undantag())
