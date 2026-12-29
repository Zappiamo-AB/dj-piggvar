"""Kör ett jobbs `run`-steg lokalt, med låtsade kommandon i stället för nätet (T117).

Stegen körs i ordning i en tom arbetskatalog, som GitHub gör: i sin `working-directory`, med
`env` från arbetsflödet, jobbet och steget, och tills ett steg fallerar. Ett steg kan lämna
värden till nästa med `GITHUB_ENV` och `GITHUB_OUTPUT`, en rad per värde. Uttrycken `${{ ... }}`
fylls i av `uttryck.py` ur kontexten som testet anger.

Steg med `uses:` körs inte, och ett `if:` på ett steg prövas inte. Kommandon som når nätet
byts mot skript i `kommandon`, som ligger först i `PATH`. Miljön ärver bara `PATH`, så inga
riktiga inloggningar följer med.
"""

import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "tests" / "unit"))

import uttryck  # noqa: E402

GRANS_SEKUNDER = 60
# GitHubs skal: utan `shell` saknas pipefail, och med `shell: bash` finns det.
SKALEN = {
    "": ["bash", "-e"],
    "bash": ["bash", "--noprofile", "--norc", "-e", "-o", "pipefail"],
}
RUNNERNS_FILER = ("GITHUB_ENV", "GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY")
# Det i kontexten `github` som GitHub inte sätter som miljövariabel.
INTE_I_MILJON = "token"

Data = dict[str, Any]


@dataclass(frozen=True)
class Verkstad:
    """Katalogerna för en körning: arbetskatalogen, de låtsade kommandona och runnerns filer."""

    arbetskatalog: Path
    kommandon: Path
    runner: Path

    def lagg_till_kommando(self, namn: str, skript: str) -> None:
        """Ett låtsat kommando, skrivet i Python."""
        fil = self.kommandon / namn
        fil.write_text(f"#!{sys.executable}\n{skript}", encoding="utf-8")
        fil.chmod(0o755)


def skapa_verkstad(rot: Path) -> Verkstad:
    verkstad = Verkstad(rot / "arbetskatalog", rot / "kommandon", rot / "runner")
    for katalog in (verkstad.arbetskatalog, verkstad.kommandon, verkstad.runner):
        katalog.mkdir()
    for namn in RUNNERNS_FILER:
        (verkstad.runner / namn).touch()
    return verkstad


def _par(fil: Path) -> dict[str, str]:
    """Raderna `namn=värde` i en av runnerns filer."""
    rader = fil.read_text(encoding="utf-8").splitlines()
    return dict(rad.split("=", 1) for rad in rader if "=" in rad)


def _runnerns_miljo(verkstad: Verkstad, github: Data) -> dict[str, str]:
    """Variablerna som GitHub alltid sätter och som ett skript kan använda."""
    return {
        "PATH": f"{verkstad.kommandon}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(verkstad.runner),
        "RUNNER_TEMP": str(verkstad.runner),
        "GITHUB_WORKSPACE": str(verkstad.arbetskatalog),
        **{f"GITHUB_{n.upper()}": str(v) for n, v in github.items() if n != INTE_I_MILJON},
        **{namn: str(verkstad.runner / namn) for namn in RUNNERNS_FILER},
    }


@dataclass
class Jobbkorning:
    """Ett jobb i arbetsflödet, med kontexten som uttrycken läser."""

    flodet: Data
    jobbet: Data
    kontext: Data
    verkstad: Verkstad

    def kor(self) -> bool:
        """Kör stegen i ordning och slutar vid det första som fallerar. Sant om alla lyckas."""
        self.kontext.update(steps={}, env={}, runner={"temp": str(self.verkstad.runner)})
        for niva in (self.flodet, self.jobbet):
            self.kontext["env"].update(self._ifylld_env(niva))
        return all(self._kor_steget(steg) for steg in self.jobbet["steps"] if "run" in steg)

    def _ifylld_env(self, niva: Data) -> dict[str, str]:
        env = niva.get("env") or {}
        return {namn: uttryck.fyll_i(varde, self.kontext) for namn, varde in env.items()}

    def _installning(self, steg: Data, namn: str) -> str:
        """`shell` eller `working-directory` ur steget, annars jobbets eller flödets `defaults`."""
        forval = [
            (niva.get("defaults") or {}).get("run") or {} for niva in (self.jobbet, self.flodet)
        ]
        varden = [niva[namn] for niva in (steg, *forval) if namn in niva]
        return uttryck.fyll_i(varden[0], self.kontext) if varden else ""

    def _kor_steget(self, steg: Data) -> bool:
        miljo = {
            **_runnerns_miljo(self.verkstad, self.kontext["github"]),
            **self.kontext["env"],
            **self._ifylld_env(steg),
        }
        skript = self.verkstad.runner / "steget.sh"
        skript.write_text(uttryck.fyll_i(steg["run"], self.kontext), encoding="utf-8")
        svar = subprocess.run(
            [*SKALEN[self._installning(steg, "shell")], str(skript)],
            cwd=self.verkstad.arbetskatalog / self._installning(steg, "working-directory"),
            env=miljo,
            stdin=subprocess.DEVNULL,
            timeout=GRANS_SEKUNDER,
            check=False,
        )
        self._spara_stegets_varden(steg)
        return svar.returncode == 0

    def _spara_stegets_varden(self, steg: Data) -> None:
        utdata = self.verkstad.runner / "GITHUB_OUTPUT"
        self.kontext["env"].update(_par(self.verkstad.runner / "GITHUB_ENV"))
        self.kontext["steps"][steg.get("id", "")] = {"outputs": _par(utdata)}
        utdata.write_text("", encoding="utf-8")
