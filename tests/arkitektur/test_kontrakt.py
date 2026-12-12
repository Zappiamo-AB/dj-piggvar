"""Arkitekturkontrollen i constitution VIII körs som ett vanligt test."""

import os
import shutil
import subprocess
from pathlib import Path

ROT = Path(__file__).resolve().parents[2]
FIXTUR = Path(__file__).parent / "fixtur"


def _kor_lint_imports(*argument: str, cwd: Path, extra_sokvag: Path | None = None) -> int:
    program = shutil.which("lint-imports")
    assert program is not None, "import-linter är inte installerat"
    miljo = dict(os.environ)
    if extra_sokvag is not None:
        miljo["PYTHONPATH"] = str(extra_sokvag)
    resultat = subprocess.run(
        [program, *argument], cwd=cwd, env=miljo, capture_output=True, text=True, check=False
    )
    return resultat.returncode


def test_projektets_kontrakt_haller() -> None:
    assert _kor_lint_imports(cwd=ROT) == 0


def test_kontrollen_fangar_ett_brott_mot_kontextgransen() -> None:
    kod = _kor_lint_imports(
        "--config", str(FIXTUR / "importlinter.toml"), cwd=FIXTUR, extra_sokvag=FIXTUR
    )
    assert kod != 0
