"""`scripts/innehallsreserv.sh hamta|spara <miljö> <fil>` hämtar och sparar innehållsreserven
(T409, research R61 punkt 5).

En uppladdning som fallerar blir en varning i körningens logg, och skriptet lyckas ändå, så att
en sajt som redan är synkad inte ger en röd körning. Att jobben fortsätter prövas i
`test_driftsattning_med_reserv.py`. Skriptet körs med en låtsad `aws` där stacken har en bucket
men S3 fallerar.
"""

import os
import subprocess
from pathlib import Path

ROT = Path(__file__).resolve().parents[2]
SKRIPTET = ROT / "scripts" / "innehallsreserv.sh"
GRANS_SEKUNDER = 60
AWS_DAR_S3_FALLERAR = """#!/usr/bin/env bash
if [ "$1" = s3 ]; then exit 1; fi
echo exempel-reserv
"""


def _kor(katalog: Path, kommandot: str) -> subprocess.CompletedProcess[str]:
    aws = katalog / "aws"
    aws.write_text(AWS_DAR_S3_FALLERAR, encoding="utf-8")
    aws.chmod(0o755)
    return subprocess.run(
        ["bash", str(SKRIPTET), kommandot, "test", "build/sanity-svaret.json"],
        cwd=katalog,
        env={"PATH": f"{katalog}{os.pathsep}{os.environ['PATH']}"},
        capture_output=True,
        text=True,
        timeout=GRANS_SEKUNDER,
        check=False,
    )


def test_en_uppladdning_som_fallerar_blir_en_varning(tmp_path: Path) -> None:
    svar = _kor(tmp_path, "spara")

    assert svar.returncode == 0
    assert "::warning::" in svar.stdout


def test_ett_okant_kommando_avslutas_med_2(tmp_path: Path) -> None:
    assert _kor(tmp_path, "radera").returncode == 2
