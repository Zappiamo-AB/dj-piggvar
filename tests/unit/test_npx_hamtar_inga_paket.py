"""`npx` i Makefile och CI hämtar inga paket (T228, research R34, *Provkörningen*, fynd 1).

I en worktree utan `node_modules` hämtade `npx biome` npm-paketet `biome`, som är ett annat
paket än `@biomejs/biome`, och körde det. Målen `lint` och `typecheck` ska i stället fallera
med ett fel som säger att `npm ci` saknas, och likaså `arkitekturmatt` och `arkitekturgrind`,
som kör jscpd (T276).

Testerna kör målen i en kopia av repots Makefile, `scripts/` och `frontend/` i `tmp_path`,
utan `node_modules`. `uv` byts mot ett skript som lyckas, så att bara Node-stegen prövas.
npm får en egen tom cache och ett register på en port där ingen lyssnar, så inget nås utanför
datorn.

Kontrollen av Studios schema (T376) och bygget (T377) prövas med ett `npx` som bara skriver upp
katalogen och argumenten, så att testet ser vad som körs och var.
"""

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
import yaml

from djpiggvar.ingangar import bygg

ROT = Path(__file__).resolve().parents[2]
MAKEFILE = ROT / "Makefile"
CI = ROT / ".github" / "workflows" / "ci.yml"
REGISTER_SOM_INTE_SVARAR = "http://127.0.0.1:9/"
MALEN = ["lint", "typecheck", "arkitekturmatt", "arkitekturgrind"]  # jscpd (T276)
ANROPEN = [
    (MAKEFILE, "biome"),
    (MAKEFILE, "tsc"),
    (CI, "biome"),
    (CI, "tsc"),
]

pytestmark = pytest.mark.skipif(
    shutil.which("npx") is None or shutil.which("make") is None,
    reason="npx och make behövs",
)


def _worktree_utan_node_modules(tmp_path: Path) -> Path:
    worktree = tmp_path / "worktree"
    worktree.mkdir()
    shutil.copy(MAKEFILE, worktree / "Makefile")
    shutil.copytree(ROT / "scripts", worktree / "scripts")
    shutil.copytree(ROT / "frontend", worktree / "frontend")
    return worktree


def _uv_som_lyckas(tmp_path: Path) -> Path:
    katalog = tmp_path / "bin"
    katalog.mkdir()
    uv = katalog / "uv"
    uv.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    uv.chmod(0o755)
    return katalog


def _miljo_utan_natet(tmp_path: Path, cache: Path) -> dict[str, str]:
    anvandarkonfig = tmp_path / "npmrc"
    anvandarkonfig.write_text("", encoding="utf-8")
    miljo = dict(os.environ)
    miljo.update(
        {
            "PATH": f"{_uv_som_lyckas(tmp_path)}{os.pathsep}{os.environ['PATH']}",
            "npm_config_userconfig": str(anvandarkonfig),
            "npm_config_cache": str(cache),
            "npm_config_registry": REGISTER_SOM_INTE_SVARAR,
            "npm_config_fetch_retries": "0",
            "npm_config_update_notifier": "false",
        }
    )
    return miljo


def _kor_malet(malet: str, tmp_path: Path, cache: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["make", malet],
        cwd=_worktree_utan_node_modules(tmp_path),
        env=_miljo_utan_natet(tmp_path, cache),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def _anrop_till_registret(cache: Path) -> list[str]:
    """Raderna i npm:s loggar där npm har försökt hämta något från registret."""
    loggar = sorted((cache / "_logs").glob("*.log"))
    rader = [rad for logg in loggar for rad in logg.read_text(encoding="utf-8").splitlines()]
    return [rad for rad in rader if "http fetch" in rad]


def _rader_med_npx(fil: Path, verktyg: str) -> list[str]:
    rader = fil.read_text(encoding="utf-8").splitlines()
    return [rad for rad in rader if "npx" in rad.split() and verktyg in rad.split()]


@pytest.mark.parametrize("malet", MALEN)
def test_malet_utan_node_modules_fallerar_och_sager_att_npm_ci_saknas(
    malet: str, tmp_path: Path
) -> None:
    resultat = _kor_malet(malet, tmp_path, tmp_path / "npm-cache")

    assert resultat.returncode != 0
    assert "npm ci" in resultat.stdout + resultat.stderr


@pytest.mark.parametrize("malet", MALEN)
def test_malet_utan_node_modules_hamtar_inget_paket(malet: str, tmp_path: Path) -> None:
    cache = tmp_path / "npm-cache"

    _kor_malet(malet, tmp_path, cache)

    assert _anrop_till_registret(cache) == []


@pytest.mark.parametrize(
    ("fil", "verktyg"), ANROPEN, ids=lambda varde: getattr(varde, "name", varde)
)
def test_npx_for_biome_och_tsc_kors_med_no_install(fil: Path, verktyg: str) -> None:
    rader = _rader_med_npx(fil, verktyg)

    assert rader, f"inget anrop av npx {verktyg} i {fil.name}"
    assert all("--no-install" in rad.split() for rad in rader), rader


# --- Ett npx som skriver upp anropen (T376, T377) ------------------------------------------------

SCHEMAKONTROLLEN = "--no-install sanity schema validate"


@dataclass(frozen=True)
class Anrop:
    """Katalogen där `npx` kördes, och argumenten."""

    katalog: Path
    argument: str


@dataclass(frozen=True)
class UppskrivandeNpx:
    """Ett `npx` i katalogen `bin` som lyckas och skriver upp varje anrop i `logg`."""

    bin: Path
    logg: Path

    def anropen(self) -> list[Anrop]:
        if not self.logg.exists():
            return []
        rader = self.logg.read_text(encoding="utf-8").splitlines()
        return [Anrop(Path(katalog), arg) for katalog, arg in (rad.split("\t") for rad in rader)]


@pytest.fixture
def npx(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> UppskrivandeNpx:
    """Det uppskrivande `npx`, först i `PATH` tillsammans med ett `uv` som lyckas."""
    katalog = _uv_som_lyckas(tmp_path)
    logg = tmp_path / "npx.logg"
    skript = katalog / "npx"
    skript.write_text(
        f"#!/bin/sh\nprintf '%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> '{logg}'\n", encoding="utf-8"
    )
    skript.chmod(0o755)
    monkeypatch.setenv("PATH", f"{katalog}{os.pathsep}{os.environ['PATH']}")
    return UppskrivandeNpx(katalog, logg)


def _worktree_med_paketen(tmp_path: Path) -> Path:
    """Worktreen med tomma `node_modules`, som räcker när `npx` bara skriver upp anropen."""
    worktree = _worktree_utan_node_modules(tmp_path)
    (worktree / "node_modules").mkdir()
    (worktree / "cms" / "node_modules").mkdir(parents=True)
    return worktree.resolve()


def _ci_stegen_med(kommando: str) -> list[dict[str, Any]]:
    """Stegen i jobbet `kvalitet` som kör kommandot."""
    stegen = yaml.safe_load(CI.read_text(encoding="utf-8"))["jobs"]["kvalitet"]["steps"]
    return [steg for steg in stegen if kommando in steg.get("run", "")]


def test_typecheck_kontrollerar_studios_schema_i_cms(npx: UppskrivandeNpx, tmp_path: Path) -> None:
    worktree = _worktree_med_paketen(tmp_path)

    subprocess.run(["make", "typecheck"], cwd=worktree, capture_output=True, check=True)

    assert Anrop(worktree / "cms", SCHEMAKONTROLLEN) in npx.anropen()


def test_ci_kontrollerar_studios_schema_i_cms(npx: UppskrivandeNpx, tmp_path: Path) -> None:
    """Steget körs som i CI, i sin `working-directory` och med `bash -e`."""
    worktree = _worktree_med_paketen(tmp_path)
    stegen = _ci_stegen_med("sanity schema validate")
    assert len(stegen) == 1, "jobbet kvalitet ska köra sanity schema validate i ett steg"
    katalog = worktree / stegen[0].get("working-directory", ".")

    subprocess.run(["bash", "-e", "-c", stegen[0]["run"]], cwd=katalog, check=True)

    assert Anrop(worktree / "cms", SCHEMAKONTROLLEN) in npx.anropen()


def test_bygget_kor_tsc_med_no_install(npx: UppskrivandeNpx, tmp_path: Path) -> None:
    """`--no-install` står före `tsc`, annars blir det ett argument till `tsc` (T377)."""
    bygg.kor_bygget(
        utkatalog=tmp_path / "dist",
        innehall_katalog=ROT / "tests" / "data" / "innehall",
        foretag_fil=ROT / "tests" / "data" / "foretag.toml",
    )

    (anropet,) = npx.anropen()
    assert anropet.argument.startswith("--no-install tsc ")
