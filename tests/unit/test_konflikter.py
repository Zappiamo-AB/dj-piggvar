"""Skriptet som märker PR:er med konflikt mot main (research R33, T171)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import konflikter as skript

ETIKETT = skript.ETIKETT


def _pr(nummer: int, mergeable: str, etiketter: tuple[str, ...] = ()) -> skript.Pr:
    return skript.Pr(nummer=nummer, mergeable=mergeable, etiketter=frozenset(etiketter))


def test_konflikt_utan_etikett_far_etikett_och_kommentar() -> None:
    assert skript.atgard(_pr(1, "CONFLICTING")) == skript.Atgard.MARK


def test_konflikt_med_etikett_lamnas_ifred() -> None:
    assert skript.atgard(_pr(1, "CONFLICTING", (ETIKETT,))) == skript.Atgard.INGEN


def test_lost_konflikt_tar_bort_etiketten() -> None:
    assert skript.atgard(_pr(1, "MERGEABLE", (ETIKETT, "annan"))) == skript.Atgard.AVMARK


def test_utan_konflikt_och_etikett_gors_inget() -> None:
    assert skript.atgard(_pr(1, "MERGEABLE")) == skript.Atgard.INGEN


def test_okant_lage_vantar() -> None:
    assert skript.atgard(_pr(1, "UNKNOWN")) == skript.Atgard.INGEN
    assert skript.atgard(_pr(1, "UNKNOWN", (ETIKETT,))) == skript.Atgard.INGEN


def test_las_pr_tolkar_gh_json() -> None:
    data = '[{"number": 28, "mergeable": "CONFLICTING", "labels": [{"name": "konflikt"}]}]'
    assert skript.las_pr(data) == [_pr(28, "CONFLICTING", (ETIKETT,))]


def test_kommentaren_forklarar_varfor_ci_saknas() -> None:
    assert "kör inte" in skript.KOMMENTAR
    assert "git rebase origin/main" in skript.KOMMENTAR


def test_kommentaren_har_receptet_for_en_squash_mergad_bas() -> None:
    assert "git rebase --onto origin/main" in skript.KOMMENTAR
