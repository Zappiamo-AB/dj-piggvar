"""Spårningen: anropen mellan kontexterna när ett scenarios tester körs (T275, research R42).

Skriptet kör testerna för ett acceptansscenario (`us2_s1`) med pytest i samma process, med en
plugin som bara det här skriptet laddar (research R42 punkt 1 och 14). Pluginen väljer testerna
vars namn har scenariots id, men inte ett längre id (`us2_s12`), och räknar anropen till
funktionerna som kontexternas publicerade moduler (`<paket>.<kontext>`) exporterar med
`__all__`, och till metoderna i klasserna de exporterar (`<paket>.<kontext>.<Klass>.<metod>`):
vanliga metoder, `staticmethod` och `classmethod`. En funktion eller klass som kontexten
publicerar men inte själv äger räknas inte. Ett anrop räknas när anroparen ligger i en annan
kontext eller i kompositionsroten `ingangar`. Anrop direkt från ett test räknas inte.
Playwright-testerna i `tests/e2e/` körs inte.

Spåret skrivs till stdout som en rad per anroparen och funktion eller metod, med antalet anrop.
Pytests egen utskrift går till stderr.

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
class Anropbar:
    """En publicerad funktion, eller en metod i en publicerad klass: kontexten och namnet med
    den publicerade modulen (`<paket>.<kontext>.saldo` eller `<paket>.<kontext>.Lagret.oppna`)."""

    kontext: str
    namn: str


def _funktionen_bakom(attributet: object) -> object:
    """Funktionen bakom ett attribut i en klass: `staticmethod` och `classmethod` packas upp."""
    if isinstance(attributet, (staticmethod, classmethod)):
        return attributet.__func__
    return attributet


def _metoderna_i(klassen: type) -> dict[str, CodeType]:
    """Koden för metoderna som klassen själv definierar, också `staticmethod` och `classmethod`."""
    metoderna = {}
    for namn, attributet in vars(klassen).items():
        funktionen = inspect.unwrap(_funktionen_bakom(attributet))
        if inspect.isfunction(funktionen):
            metoderna[namn] = funktionen.__code__
    return metoderna


def _koden_for(namn: str, objektet: object) -> dict[str, CodeType]:
    """Koden för en publicerad funktion, eller för metoderna i en publicerad klass, efter namn."""
    if inspect.isfunction(objektet):
        return {namn: objektet.__code__}
    if inspect.isclass(objektet):
        return {f"{namn}.{metod}": kod for metod, kod in _metoderna_i(objektet).items()}
    return {}


def _anropbara_i(paket: str, kontext: str) -> dict[int, Anropbar]:
    """Funktionerna och metoderna som kontexten publicerar och själv äger, efter kodens `id`.

    Nyckeln är `id` och inte koden själv, eftersom kod jämförs på innehållet: två dataklasser
    med samma fält får lika `__init__` (`Referens` och `Organisationsnummer`)."""
    modulen = importlib.import_module(f"{paket}.{kontext}")
    anropbara = {}
    for namn in getattr(modulen, "__all__", []):
        objektet = inspect.unwrap(getattr(modulen, namn))
        if kontexten_for(getattr(objektet, "__module__", ""), paket) != kontext:
            continue
        for fullt_namn, kod in _koden_for(namn, objektet).items():
            anropbara[id(kod)] = Anropbar(kontext, f"{paket}.{kontext}.{fullt_namn}")
    return anropbara


def publicerade_anropbara(paket: str) -> dict[int, Anropbar]:
    """Funktionerna och metoderna i alla kontexters publicerade moduler, utan kompositionsroten."""
    rotpaketet = importlib.import_module(paket)
    anropbara: dict[int, Anropbar] = {}
    for modul in pkgutil.iter_modules(rotpaketet.__path__):
        if modul.ispkg and modul.name != KOMPOSITIONSROTEN:
            anropbara |= _anropbara_i(paket, modul.name)
    return anropbara


class Sparningen:
    """Pytest-pluginen: väljer scenariots tester och räknar anropen mellan kontexterna."""

    def __init__(self, paket: str, scenario: str) -> None:
        self.paket = paket
        self.scenariot = re.compile(rf"(?<![A-Za-z0-9]){re.escape(scenario)}(?![0-9])")
        self.anropbara: dict[int, Anropbar] = {}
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
        self.anropbara = publicerade_anropbara(self.paket)
        threading.setprofile_all_threads(self._rakna)
        try:
            return (yield)
        finally:
            threading.setprofile_all_threads(None)

    def _rakna(self, ram: FrameType, handelse: str, _argument: object) -> None:
        """Profilfunktionen: räknar ett anrop till en publicerad funktion eller metod från en annan
        kontext."""
        if handelse != "call" or ram.f_back is None:
            return
        anropade = self.anropbara.get(id(ram.f_code))
        if anropade is None:
            return
        anroparen = kontexten_for(ram.f_back.f_globals.get("__name__", ""), self.paket)
        if anroparen is not None and anroparen != anropade.kontext:
            self.anropen[(anroparen, anropade.namn)] += 1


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
    """Raderna i spåret, en per anroparen och funktion eller metod, i bokstavsordning."""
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
