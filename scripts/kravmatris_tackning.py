"""Täckningen per scenario i kravmatrisen (T289, research R43 punkt 8).

`make test` sparar vilket test som körde varje rad (`--cov-context=test`). Kontexten är testets
nod-id följt av `|setup`, `|run` eller `|teardown`. Här grupperas raderna efter testernas
märkningar: vilka filer i `src/djpiggvar/` varje scenarios tester kör, och vilka rader inget
scenariotest kör. Underprocesserna har ingen kontext och räknas inte här. Rapporten fäller
inte grinden.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

from kravmatris_data import Markning, Specen, Testet
from tackning import NIVAERNA, datafilerna, json_rapporten, relativ_sokvag

KALLAN = "src/djpiggvar"
SAKNAS = "Täckning per scenario: saknas, eftersom inga täckningsdata finns. Kör make test först."


def _nodeid_i_kontexten(kontext: str) -> str:
    """Testets nod-id utan fas och parametrar: `tests/x.py::test_a[chromium]|run` blir
    `tests/x.py::test_a`."""
    nodeid = kontext.partition("|")[0]
    return nodeid.partition("[")[0]


def _intervallen(rader: list[int]) -> str:
    """Raderna som `3-5, 8`, med följande nummer ihopslagna."""
    intervall: list[list[int]] = []
    for rad in sorted(rader):
        if intervall and rad == intervall[-1][1] + 1:
            intervall[-1][1] = rad
        else:
            intervall.append([rad, rad])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in intervall)


class Scenariotackningen:
    """Filerna per scenario och raderna per fil som scenariotesterna kör."""

    def __init__(self, testerna: list[Testet]) -> None:
        self.markningarna = {testet.nodeid: testet.markningar for testet in testerna}
        self.filerna: defaultdict[Markning, set[str]] = defaultdict(set)
        self.raderna: defaultdict[str, set[int]] = defaultdict(set)

    def las_filen(self, fil: str, kontexter_per_rad: dict[str, list[str]]) -> None:
        for rad, kontexterna in kontexter_per_rad.items():
            for kontext in kontexterna:
                self._las_kontexten(fil, int(rad), kontext)

    def _las_kontexten(self, fil: str, rad: int, kontext: str) -> None:
        for markning in self.markningarna.get(_nodeid_i_kontexten(kontext), ()):
            self.filerna[markning].add(fil)
            self.raderna[fil].add(rad)


def _filerna_i_kallan(rot: Path, rapporten: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Filerna i `src/djpiggvar/` i coverage.py:s JSON-rapport, efter sökvägen från roten."""
    filerna = {relativ_sokvag(rot, namn): fil for namn, fil in rapporten.items()}
    return {fil: data for fil, data in sorted(filerna.items()) if fil.startswith(f"{KALLAN}/")}


def _scenariernas_rader(specarna: list[Specen], tackningen: Scenariotackningen) -> list[str]:
    rader = []
    for specen in specarna:
        for scenario in specen.scenarier:
            filerna = tackningen.filerna.get((scenario.spec, scenario.id))
            if filerna:
                rader.append(f"{scenario.spec} {scenario.id}  {', '.join(sorted(filerna))}")
    return rader


def _okorda_rader(filerna: dict[str, dict[str, Any]], tackningen: Scenariotackningen) -> list[str]:
    """En rad per fil med raderna som inget scenariotest kör."""
    rader = []
    for fil, data in filerna.items():
        satserna = set(data["executed_lines"]) | set(data["missing_lines"])
        okorda = satserna - tackningen.raderna[fil]
        if okorda:
            rader.append(f"  {fil}: {_intervallen(sorted(okorda))}")
    return rader


def tackningens_rader(
    rot: Path, data: Path, specarna: list[Specen], testerna: list[Testet]
) -> list[str]:
    """Rapportens del om täckningen per scenario, eller att täckningsdata saknas."""
    datafiler = datafilerna(data, NIVAERNA)
    if not datafiler:
        return [SAKNAS]
    filerna = _filerna_i_kallan(rot, json_rapporten(rot, datafiler, "--show-contexts"))
    tackningen = Scenariotackningen(testerna)
    for fil, fildata in filerna.items():
        tackningen.las_filen(fil, fildata.get("contexts", {}))
    return [
        f"Täckning per scenario: filerna i {KALLAN}/ som scenariots tester kör (R43 punkt 8):",
        *_scenariernas_rader(specarna, tackningen),
        "",
        "Raderna som inget scenariotest kör:",
        *_okorda_rader(filerna, tackningen),
    ]
