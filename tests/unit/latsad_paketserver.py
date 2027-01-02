"""Låtsade kommandon för installationen av Playwrights systempaket (T464).

`test_playwrights_systempaket.py` kör stegen i `.github/actions/playwright/action.yml` med de
här kommandona först i `PATH`. Paketservern är långsam vid den första hämtningen, som i
körningen i research R66, och svarar direkt vid de följande. Tiden går `SNABBARE` gånger
fortare: två minuter blir två sekunder.

Varje hämtning skrivs i filen `HAMTNINGARNA` i `RUNNER_TEMP`: en rad när den startar, med
tidsgränsen den körs under, och en rad när den är klar. Kommandot `dpkg`, som avslutar en avbruten
installation, skrivs i samma fil med sina argument.
"""

import argparse
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

SNABBARE = 60
LANGSAM_HAMTNING_SEKUNDER = 630
"""Tiden för systempaketen i körningen 53276509088 (research R66)."""
HAMTNINGARNA = "hamtningarna.txt"
DPKG = "dpkg"
GRANSEN = "LATSAD_TIDSGRANS"
AVBRUTET = 124
"""Svaret från `timeout` när gränsen har passerats."""
ENHETERNA = {"s": 1, "m": 60, "h": 3600}


def _hamtningarnas_fil() -> Path:
    return Path(os.environ["RUNNER_TEMP"]) / HAMTNINGARNA


def _skriv(rad: str) -> None:
    with _hamtningarnas_fil().open("a", encoding="utf-8") as fil:
        fil.write(f"{rad}\n")


def _hamta_fran_paketservern() -> int:
    ar_forsta = not _hamtningarnas_fil().exists()
    _skriv(f"start {os.environ.get(GRANSEN, 'ingen')}")
    if ar_forsta:
        time.sleep(LANGSAM_HAMTNING_SEKUNDER / SNABBARE)
    _skriv("klar")
    return 0


def _playwright(argument: list[str]) -> int:
    """`uv run playwright ...` och `uv run python ...`, som läser Playwright-versionen."""
    if "python" in argument:
        print("1.0.0")
    hamtar = {"install-deps", "--with-deps"} & set(argument) and "--dry-run" not in argument
    return _hamta_fran_paketservern() if hamtar else 0


def _apt_get(argument: list[str]) -> int:
    hamtar = {"update", "install", "download"} & set(argument) and "--no-download" not in argument
    return _hamta_fran_paketservern() if hamtar else 0


def _dpkg(argument: list[str]) -> int:
    _skriv(f"{DPKG} {' '.join(argument)}")
    return 0


def _sudo(argument: list[str]) -> int:
    """Kör kommandot utan sudo. `env` klarar också `NAMN=värde` före kommandot."""
    while argument and argument[0].startswith("-"):
        argument = argument[1:]
    return subprocess.run(["env", *argument], check=False).returncode


def _sekunder(tid: str) -> float:
    if tid[-1] in ENHETERNA:
        return float(tid[:-1]) * ENHETERNA[tid[-1]]
    return float(tid)


def _timeout(argument: list[str]) -> int:
    """Som `timeout` i coreutils, men avbryter kommandot `SNABBARE` gånger fortare."""
    tolk = argparse.ArgumentParser()
    tolk.add_argument("-k", "--kill-after")
    tolk.add_argument("-s", "--signal")
    for flagga in ("--foreground", "--preserve-status", "--verbose"):
        tolk.add_argument(flagga, action="store_true")
    tolk.add_argument("tid", type=_sekunder)
    tolk.add_argument("kommando", nargs=argparse.REMAINDER)
    val = tolk.parse_args(argument)
    miljo = {**os.environ, GRANSEN: f"{val.tid:g}"}
    process = subprocess.Popen(val.kommando, env=miljo, start_new_session=True)
    try:
        return process.wait(timeout=val.tid / SNABBARE)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        return AVBRUTET


def _sleep(_argument: list[str]) -> int:
    """En paus mellan försöken tar ingen tid."""
    return 0


KOMMANDONA: dict[str, Callable[[list[str]], int]] = {
    "uv": _playwright,
    "npx": _playwright,
    "apt-get": _apt_get,
    "dpkg": _dpkg,
    "sudo": _sudo,
    "timeout": _timeout,
    "sleep": _sleep,
}


def kor(namn: str) -> int:
    return KOMMANDONA[namn](sys.argv[1:])
