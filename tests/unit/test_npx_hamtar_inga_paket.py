"""`npx` i Makefile och CI hämtar inga paket (T228, research R34, *Provkörningen*, fynd 1).

I en worktree utan `node_modules` hämtade `npx biome` npm-paketet `biome`, som är ett annat
paket än `@biomejs/biome`, och körde det. Målen `lint` och `typecheck` ska i stället fallera
med ett fel som säger att `npm ci` saknas, och likaså `arkitekturmatt` och `arkitekturgrind`,
som kör jscpd (T276).

Testerna kör målen i en kopia av repots Makefile, `scripts/` och `frontend/` i `tmp_path`,
utan `node_modules`. `uv` byts mot ett skript som lyckas, så att bara Node-stegen prövas.
npm får en egen tom cache och ett register på en port där ingen lyssnar, så inget nås utanför
datorn.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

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
