"""Specarna och testerna som kravmatrisen läser (T289, research R43 punkt 5 och 6).

`las_specarna` läser acceptansscenarierna och FR-kraven i varje `specs/*/spec.md`.
`samla_testerna` samlar in testerna under `tests/` med pytest i samma process, med en plugin
som läser märkningarna `@pytest.mark.scenario("<spec>", "<id>")` och anropen till
`bevis(page, ...)` i testfunktionens kod.
"""

from __future__ import annotations

import ast
import contextlib
import functools
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

SPECKATALOGEN = re.compile(r"^(\d{3})-")
USER_STORY = re.compile(r"^###\s+User Story\s+(\d+)\b")
SCENARIERNAS_RUBRIK = "**Acceptance Scenarios**"
PUNKT = re.compile(r"^(\d+)\.\s+(.*)")
FR_RAD = re.compile(r"^-\s+\*\*(FR-\d+[a-z]?)\*\*")
FR_ID = re.compile(r"\bFR-\d+[a-z]?\b")
MANUELLT = re.compile(r"kontrolleras\s+för\s+hand", flags=re.IGNORECASE)
ID_I_NAMNET = re.compile(r"(?<![a-z0-9])(?:(\d{3})_)?(us\d+_s\d+)(?![0-9])")
SLUT_PA_AVSNITTET = ("#", "---", "**")
BEVIS = "bevis"

Markning = tuple[str, str]


# --- Specarna ----------------------------------------------------------------------


@dataclass(frozen=True)
class Scenario:
    """Ett acceptansscenario: specens nummer, user story, numret och texten."""

    spec: str
    user_story: int
    nummer: int
    text: str

    @property
    def id(self) -> str:
        return f"us{self.user_story}_s{self.nummer}"

    @property
    def manuellt(self) -> bool:
        return MANUELLT.search(self.text) is not None

    @property
    def krav(self) -> set[str]:
        return set(FR_ID.findall(self.text))


@dataclass(frozen=True)
class Specen:
    nummer: str
    scenarier: list[Scenario]
    krav: list[str]


def _avsnittet_efter(rader: list[str], start: int) -> list[str]:
    """Raderna efter `start` fram till nästa rubrik, linje eller fetstilta stycke."""
    slut = start + 1
    while slut < len(rader) and not rader[slut].startswith(SLUT_PA_AVSNITTET):
        slut += 1
    return rader[start + 1 : slut]


def _punkterna(rader: list[str]) -> list[tuple[int, str]]:
    """De numrerade punkterna med sin text. Indragna rader hör till punkten före."""
    punkter: list[tuple[int, list[str]]] = []
    for rad in rader:
        traff = PUNKT.match(rad)
        if traff:
            punkter.append((int(traff.group(1)), [traff.group(2)]))
        elif rad.startswith(" ") and punkter:
            punkter[-1][1].append(rad.strip())
    return [(nummer, " ".join(text)) for nummer, text in punkter]


def _scenarierna_i_user_storyn(spec: str, user_story: int, rader: list[str]) -> list[Scenario]:
    if SCENARIERNAS_RUBRIK not in "\n".join(rader):
        return []
    start = next(i for i, rad in enumerate(rader) if rad.startswith(SCENARIERNAS_RUBRIK))
    return [
        Scenario(spec, user_story, nummer, text)
        for nummer, text in _punkterna(_avsnittet_efter(rader, start))
    ]


def _scenarierna(spec: str, rader: list[str]) -> list[Scenario]:
    scenarier = []
    for i, rad in enumerate(rader):
        traff = USER_STORY.match(rad)
        if traff:
            avsnittet = _user_storyns_rader(rader, i)
            scenarier += _scenarierna_i_user_storyn(spec, int(traff.group(1)), avsnittet)
    return scenarier


def _user_storyns_rader(rader: list[str], start: int) -> list[str]:
    """Raderna i en user story, fram till nästa rubrik på nivå två eller tre."""
    slut = start + 1
    while slut < len(rader) and not rader[slut].startswith(("## ", "### ")):
        slut += 1
    return rader[start:slut]


def las_specen(fil: Path) -> Specen | None:
    traff = SPECKATALOGEN.match(fil.parent.name)
    if traff is None:
        return None
    rader = fil.read_text(encoding="utf-8").splitlines()
    krav = [traff_fr.group(1) for rad in rader if (traff_fr := FR_RAD.match(rad))]
    return Specen(traff.group(1), _scenarierna(traff.group(1), rader), krav)


def las_specarna(rot: Path) -> list[Specen]:
    """Specarna i `specs/*/spec.md`, i nummerordning."""
    specarna = (las_specen(fil) for fil in sorted((rot / "specs").glob("*/spec.md")))
    return [specen for specen in specarna if specen is not None]


# --- Testerna --------------------------------------------------------------------


@dataclass(frozen=True)
class Testet:
    """En testfunktion: nod-id utan parametrar, nivån, märkningarna och bevisen."""

    nodeid: str
    niva: str
    namn: str
    markningar: tuple[Markning, ...]
    bevis: tuple[str, ...]
    bevis_utan_strang: bool

    @property
    def id_i_namnet(self) -> list[tuple[str | None, str]]:
        """Scenariernas id i namnet, med specens nummer när namnet har det (`test_002_us5_s1`)."""
        return [(traff.group(1), traff.group(2)) for traff in ID_I_NAMNET.finditer(self.namn)]

    def namnet_stammer(self) -> bool:
        """Varje id i namnet har en märkning, med samma spec när namnet har specens nummer."""
        return all(
            any(
                id_ == markt_id and spec in (None, markt_spec)
                for markt_spec, markt_id in self.markningar
            )
            for spec, id_ in self.id_i_namnet
        )


@functools.cache
def _testfilens_trad(fil: Path) -> ast.Module:
    return ast.parse(fil.read_text(encoding="utf-8"))


def _anropen_till_bevis(fil: Path, funktionen: str) -> list[ast.Call]:
    """Anropen `bevis(page, id)` i testfunktionens kod."""
    return [
        nod
        for definition in ast.walk(_testfilens_trad(fil))
        if isinstance(definition, (ast.FunctionDef, ast.AsyncFunctionDef))
        and definition.name == funktionen
        for nod in ast.walk(definition)
        if isinstance(nod, ast.Call) and _ar_bevis(nod)
    ]


def _ar_bevis(anropet: ast.Call) -> bool:
    funktionen = anropet.func
    namn = funktionen.id if isinstance(funktionen, ast.Name) else getattr(funktionen, "attr", "")
    return namn == BEVIS and len(anropet.args) >= 2


def _bevis_id(anropet: ast.Call) -> str | None:
    """Id:t när det är en sträng i koden, annars None."""
    argumentet = anropet.args[1]
    if isinstance(argumentet, ast.Constant) and isinstance(argumentet.value, str):
        return argumentet.value
    return None


def _testet(rot: Path, test: pytest.Item) -> Testet:
    namn = getattr(test, "originalname", test.name)
    delar = test.path.relative_to(rot / "tests").parts
    anropen = _anropen_till_bevis(test.path, namn)
    bevis_id = [_bevis_id(anropet) for anropet in anropen]
    markningar = sorted({(str(m.args[0]), str(m.args[1])) for m in test.iter_markers("scenario")})
    return Testet(
        nodeid=test.nodeid.split("[")[0],
        niva=delar[0] if len(delar) > 1 else "tests",
        namn=namn,
        markningar=tuple(markningar),
        bevis=tuple(sorted(i for i in bevis_id if i is not None)),
        bevis_utan_strang=None in bevis_id,
    )


class Insamlingen:
    """Pytest-pluginen: sparar testerna och filerna som inte gick att samla in."""

    def __init__(self) -> None:
        self.testerna: list[pytest.Item] = []
        self.fel: list[str] = []

    def pytest_collectreport(self, report: pytest.CollectReport) -> None:
        if report.failed:
            self.fel.append(report.nodeid)

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        self.testerna = list(session.items)


@dataclass(frozen=True)
class Insamlade:
    """Testfunktionerna, och filerna som pytest inte kunde samla in."""

    testerna: list[Testet]
    fel: list[str]


def samla_testerna(rot: Path) -> Insamlade:
    """Testfunktionerna under `<rot>/tests`, en per funktion också när den är parametriserad.

    En fil som inte går att samla in hindrar inte de andra, men står bland felen."""
    insamlingen = Insamlingen()
    argumenten = [str(rot / "tests"), "--collect-only", "-q", "--rootdir", str(rot)]
    argumenten += ["--continue-on-collection-errors", "-p", "no:cacheprovider"]
    with contextlib.redirect_stdout(sys.stderr):
        pytest.main(argumenten, plugins=[insamlingen])
    testerna = {t.nodeid: t for t in (_testet(rot, test) for test in insamlingen.testerna)}
    return Insamlade([testerna[nodeid] for nodeid in sorted(testerna)], sorted(insamlingen.fel))
