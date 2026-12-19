"""Spårningen: anropen mellan kontexterna när ett scenarios tester körs (T275, research R42).

Skriptet kör testerna för ett acceptansscenario (`us2_s1`) med pytest i samma process, med en
plugin som bara det här skriptet laddar (research R42 punkt 1 och 14). Pluginen väljer testerna
vars namn har scenariots id, men inte ett längre id (`us2_s12`), och räknar anropen till
funktionerna som kontexternas publicerade moduler (`<paket>.<kontext>`) exporterar med
`__all__`. Ett anrop räknas när anroparen ligger i en annan kontext eller i kompositionsroten
`ingangar`. Anrop direkt från ett test räknas inte. Playwright-testerna i `tests/e2e/` körs inte.

Spåret skrivs till stdout som en rad per anroparen och funktion, med antalet anrop. Pytests
egen utskrift går till stderr.

    uv run python scripts/spar.py [--rot KATALOG] [--paket NAMN] <scenario>
    make spar us2_s1
"""

from __future__ import annotations

import contextlib
import importlib
import inspect
import pkgutil
import re
import sys
import threading
from collections import Counter
from collections.abc import Generator
from dataclasses import dataclass
from pathlib import Path
from types import CodeType, FrameType

import pytest

from arkitekturmatt import KOMPOSITIONSROTEN, kontexten_for, tolken

INGA_ANROP = "Inga anrop mellan kontexterna"
KATALOGEN_SOM_INTE_KORS = Path("tests") / "e2e"


@dataclass(frozen=True)
class Funktionen:
    """En funktion i en publicerad modul: kontexten och namnet med den publicerade modulen."""

    kontext: str
    namn: str


def _funktionerna_i(paket: str, kontext: str) -> dict[CodeType, Funktionen]:
    """Funktionerna som kontexten publicerar och själv äger, efter deras kod."""
    modulen = importlib.import_module(f"{paket}.{kontext}")
    funktionerna = {}
    for namn in getattr(modulen, "__all__", []):
        objektet = inspect.unwrap(getattr(modulen, namn))
        if inspect.isfunction(objektet) and kontexten_for(objektet.__module__, paket) == kontext:
            funktionerna[objektet.__code__] = Funktionen(kontext, f"{paket}.{kontext}.{namn}")
    return funktionerna


def publicerade_funktioner(paket: str) -> dict[CodeType, Funktionen]:
    """Funktionerna i alla kontexters publicerade moduler, utan kompositionsroten."""
    rotpaketet = importlib.import_module(paket)
    funktionerna: dict[CodeType, Funktionen] = {}
    for modul in pkgutil.iter_modules(rotpaketet.__path__):
        if modul.ispkg and modul.name != KOMPOSITIONSROTEN:
            funktionerna |= _funktionerna_i(paket, modul.name)
    return funktionerna


class Sparningen:
    """Pytest-pluginen: väljer scenariots tester och räknar anropen mellan kontexterna."""

    def __init__(self, paket: str, scenario: str) -> None:
        self.paket = paket
        self.scenariot = re.compile(rf"(?<![A-Za-z0-9]){re.escape(scenario)}(?![0-9])")
        self.funktionerna: dict[CodeType, Funktionen] = {}
        self.anropen: Counter[tuple[str, str]] = Counter()

    def pytest_collection_modifyitems(
        self, config: pytest.Config, items: list[pytest.Item]
    ) -> None:
        valda = [test for test in items if self.scenariot.search(test.name)]
        config.hook.pytest_deselected(items=[test for test in items if test not in valda])
        items[:] = valda

    @pytest.hookimpl(wrapper=True)
    def pytest_runtestloop(self, session: pytest.Session) -> Generator[None, object, object]:
        """Spårar under alla testerna, också fixturerna och trådarna som de startar."""
        self.funktionerna = publicerade_funktioner(self.paket)
        threading.setprofile_all_threads(self._rakna)
        try:
            return (yield)
        finally:
            threading.setprofile_all_threads(None)

    def _rakna(self, ram: FrameType, handelse: str, _argument: object) -> None:
        """Profilfunktionen: räknar ett anrop till en publicerad funktion från en annan kontext."""
        if handelse != "call" or ram.f_back is None:
            return
        funktionen = self.funktionerna.get(ram.f_code)
        if funktionen is None:
            return
        anroparen = kontexten_for(ram.f_back.f_globals.get("__name__", ""), self.paket)
        if anroparen is not None and anroparen != funktionen.kontext:
            self.anropen[(anroparen, funktionen.namn)] += 1


def testfilerna(rot: Path, scenario: str) -> list[Path]:
    """Testfilerna under `<rot>/tests` som nämner scenariot, utom Playwright-testerna."""
    utom = rot / KATALOGEN_SOM_INTE_KORS
    return [
        fil
        for fil in sorted((rot / "tests").rglob("test_*.py"))
        if not fil.is_relative_to(utom) and scenario in fil.read_text(encoding="utf-8")
    ]


def kor_testerna(rot: Path, filerna: list[Path], sparningen: Sparningen) -> int:
    """Kör testerna med pluginen. Pytests utskrift går till stderr."""
    argumenten = [*map(str, filerna), "--rootdir", str(rot), "-q", "-p", "no:cacheprovider"]
    with contextlib.redirect_stdout(sys.stderr):
        return int(pytest.main(argumenten, plugins=[sparningen]))


def sparet(anropen: Counter[tuple[str, str]]) -> list[str]:
    """Raderna i spåret, en per anroparen och funktion, i bokstavsordning."""
    if not anropen:
        return [INGA_ANROP]
    return [
        f"{anroparen} -> {funktionen}: {antal} anrop"
        for (anroparen, funktionen), antal in sorted(anropen.items())
    ]


def main() -> None:
    tolk = tolken("Skriver anropen mellan kontexterna när ett scenarios tester körs (R42).")
    tolk.add_argument("scenario", help="acceptansscenariots id, till exempel us2_s1")
    args = tolk.parse_args()
    filerna = testfilerna(args.rot, args.scenario)
    if not filerna:
        raise SystemExit(f"Inga tester under {args.rot / 'tests'} nämner {args.scenario}.")
    sys.path.insert(0, str(args.rot / "src"))
    sparningen = Sparningen(args.paket, args.scenario)
    returkoden = kor_testerna(args.rot, filerna, sparningen)
    print(f"Spåret för {args.scenario}:")
    for rad in sparet(sparningen.anropen):
        print(f"  {rad}")
    sys.exit(returkoden)


if __name__ == "__main__":
    main()
