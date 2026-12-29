"""Skriptet som avgör om en PR kan ändra sajten (research R30, T191)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import pytest

import sajtandring as skript

UNDANTAG = ["docs/**", "**/*.md", ".github/workflows/ci.yml"]


def test_bara_dokument_paverkar_inte_sajten() -> None:
    filer = ["docs/drift.md", "specs/001/tasks.md", "README.md"]
    assert not skript.paverkar_sajten(filer, UNDANTAG)


def test_en_mall_bland_dokumenten_paverkar_sajten() -> None:
    filer = ["docs/drift.md", "src/djpiggvar/mallar/bas.html"]
    assert skript.paverkar_sajten(filer, UNDANTAG)


def test_inga_filer_raknas_som_en_andring() -> None:
    assert skript.paverkar_sajten([], UNDANTAG)


def test_andrad_ci_kor_jobbet_fast_granskningen_hoppar_over() -> None:
    assert skript.paverkar_sajten([".github/workflows/ci.yml"], UNDANTAG)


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


def test_granskningens_arbetsflode_har_en_lista() -> None:
    undantag = skript.las_undantag(skript.ARBETSFLODE.read_text(encoding="utf-8"))
    assert "docs/**" in undantag
    # Den sista posten läses, så att en felaktig rad mitt i listan inte avbryter läsningen tyst.
    assert undantag[-1] == "scripts/sajtandring.py"


# --- Studio (T378), prövat mot den verkliga listan ------------------------------------------------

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


def _granskningens_undantag() -> list[str]:
    return skript.las_undantag(skript.ARBETSFLODE.read_text(encoding="utf-8"))


@pytest.mark.parametrize("fil", STUDIO)
def test_en_fil_i_studio_eller_dess_tester_bygger_inte_sajten(fil: str) -> None:
    assert not skript.paverkar_sajten([fil], _granskningens_undantag())


def test_en_pr_med_bara_studio_bygger_inte_sajten() -> None:
    assert not skript.paverkar_sajten(STUDIO, _granskningens_undantag())


@pytest.mark.parametrize("fil", SAJTEN)
def test_en_pr_som_andrar_studio_och_sajten_bygger_sajten(fil: str) -> None:
    assert skript.paverkar_sajten([*STUDIO, fil], _granskningens_undantag())
