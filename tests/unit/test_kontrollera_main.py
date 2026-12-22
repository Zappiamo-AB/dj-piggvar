"""Kontrollen av historiken på `main` (T333, research R53 punkt 5 och 6).

Deploy keys släpps förbi rulesetet med kravet på PR, eftersom *Bocka av* pushar till `main`
med en deploy key. En commit på `main` som inte är mergen av en PR får därför bara ändra de
filer som *Bocka av* skriver: `specs/*/tasks.md` och `docs/matt/historik.json`. Kontrollen
körs efter varje push till `main` och på schema, eftersom en commit med `[skip ci]` inte
startar några körningar vid push. Den har bara läsrätt: den upptäcker, men hindrar inte.
"""

import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import kontrollera_main as skript

ROT = Path(__file__).resolve().parents[2]
ARBETSFLODET = ROT / ".github" / "workflows" / "kontrollera-main.yml"

# --- Skriptet ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "filer",
    [
        ["specs/001-webbplats-pris-bokning/tasks.md"],
        ["docs/matt/historik.json"],
        ["specs/001-webbplats-pris-bokning/tasks.md", "specs/002-arbetssatt/tasks.md"],
        ["specs/002-arbetssatt/tasks.md", "docs/matt/historik.json"],
    ],
)
def test_en_commit_med_bara_bocka_avs_filer_ar_tillaten(filer: list[str]) -> None:
    assert skript.otillatna_filer(filer, ar_pr_merge=False) == []


def test_en_otillaten_fil_utanfor_en_pr_raknas_upp() -> None:
    filer = ["specs/001-webbplats-pris-bokning/tasks.md", "src/djpiggvar/__init__.py"]

    assert skript.otillatna_filer(filer, ar_pr_merge=False) == ["src/djpiggvar/__init__.py"]


@pytest.mark.parametrize(
    "fil",
    [
        "specs/001-webbplats-pris-bokning/spec.md",
        "docs/matt/annat.json",
        "tasks.md",
        ".github/workflows/kontrollera-main.yml",
        "scripts/kontrollera_main.py",
    ],
)
def test_varje_annan_fil_ar_otillaten_utanfor_en_pr(fil: str) -> None:
    assert skript.otillatna_filer([fil], ar_pr_merge=False) == [fil]


def test_alla_otillatna_filer_raknas_upp() -> None:
    filer = ["infra/app.py", "docs/matt/historik.json", "config/prisregler.toml"]

    resultat = skript.otillatna_filer(filer, ar_pr_merge=False)

    assert sorted(resultat) == ["config/prisregler.toml", "infra/app.py"]


def test_mergen_av_en_pr_far_andra_vilka_filer_som_helst() -> None:
    filer = ["src/djpiggvar/__init__.py", ".github/workflows/ci.yml", "infra/app.py"]

    assert skript.otillatna_filer(filer, ar_pr_merge=True) == []


# --- Arbetsflödet -----------------------------------------------------------------------


def _flodet() -> dict[Any, Any]:
    flodet: dict[Any, Any] = yaml.safe_load(ARBETSFLODET.read_text(encoding="utf-8"))
    return flodet


def _utlosarna() -> dict[str, Any]:
    """Blocket `on:`. PyYAML läser nyckeln `on` som True."""
    flodet = _flodet()
    utlosarna: dict[str, Any] = flodet.get("on", flodet.get(True))
    return utlosarna


def _ratterna(jobb: dict[str, Any]) -> Any:
    return jobb.get("permissions", _flodet().get("permissions"))


def _jobben() -> list[dict[str, Any]]:
    return list(_flodet()["jobs"].values())


def _kommandona() -> str:
    return "\n".join(str(steg.get("run", "")) for jobb in _jobben() for steg in jobb["steps"])


def test_arbetsflodet_kors_efter_push_till_main() -> None:
    assert _utlosarna()["push"]["branches"] == ["main"]


def test_arbetsflodet_kors_pa_schema() -> None:
    schemat = _utlosarna()["schedule"]

    assert schemat
    assert all(rad.get("cron") for rad in schemat), schemat


def test_arbetsflodet_har_bara_lasratt() -> None:
    for jobb in _jobben():
        ratter = _ratterna(jobb)

        assert ratter is not None, "rätterna ska stå i arbetsflödet, inte vara GitHubs standard"
        assert ratter == "read-all" or set(ratter.values()) <= {"read", "none"}, ratter


def test_arbetsflodet_kor_skriptet() -> None:
    assert "scripts/kontrollera_main.py" in _kommandona()
