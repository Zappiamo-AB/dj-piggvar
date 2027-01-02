"""Händelserna på en PR, och vilka arbetsflöden och `concurrency`-grupper de ger (T463, T465).

En `Handelse` blir kontexten `github`. `startar` säger om ett arbetsflöde startar vid händelsen:
typen ska stå under `types`, och minst en ändrad fil ska stå utanför `paths-ignore`.

En körning håller arbetsflödets grupp, och ett jobb håller också sin egen. Ett jobb i ett
återanvändbart arbetsflöde håller grupperna hela vägen från arbetsflödet som anropar det.
En ny körning i samma grupp avbryter en som pågår när `cancel-in-progress` är sant, och ersätter
alltid en som väntar. Så gör GitHub Actions.
"""

import sys
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path
from typing import Any

ROT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROT / "tests" / "unit"), str(ROT / "scripts")]

import arbetsfloden  # noqa: E402
import uttryck  # noqa: E402

import sajtandring  # noqa: E402

Data = dict[str, Any]

CI = arbetsfloden.ARBETSFLODEN / "ci.yml"
GRANSKNING = arbetsfloden.ARBETSFLODEN / "granskning.yml"
UNDERLAG = arbetsfloden.ARBETSFLODEN / "underlag.yml"
FLODENA = (CI, GRANSKNING)

REPOT = "exempel/repo"
SKARMBILDER = "skärmbilder"
COMMITEN = "a" * 40
EN_ANNAN_COMMIT = "b" * 40
PR_ENS_GREN = "gren"
# Typerna som `pull_request` har när arbetsflödet inte anger några.
FORVALDA_TYPER = ["opened", "synchronize", "reopened"]


@dataclass(frozen=True)
class Handelse:
    """En händelse på PR:en. `etiketter` är de som sitter på PR:en när händelsen sker, och
    `etikett` är den som händelsen gäller. `fran_repo` är repot där PR:ens gren ligger, `actor`
    den som utlöste händelsen och `bas` commiten på `main` som PR:en jämförs med. `forsok` är 2
    när någon har startat om körningen."""

    action: str
    utkast: bool
    etiketter: tuple[str, ...] = ()
    etikett: str = ""
    pr: int = 272
    commit: str = COMMITEN
    fran_repo: str = REPOT
    actor: str = "hangvar"
    bas: str = "main"
    forsok: int = 1

    def grenen(self) -> str:
        """Grenen som körningen hör till."""
        return PR_ENS_GREN

    def pull_request(self) -> Data:
        return {
            "number": self.pr,
            "state": "closed" if self.action == "closed" else "open",
            "draft": self.utkast,
            "labels": [{"name": namn} for namn in self.etiketter],
            "head": {"sha": self.commit, "ref": PR_ENS_GREN, "repo": {"full_name": self.fran_repo}},
            "base": {"ref": "main", "sha": self.bas, "repo": {"full_name": REPOT}},
        }

    def github(self, korning: str = "1") -> Data:
        event = {
            "action": self.action,
            "number": self.pr,
            "label": {"name": self.etikett},
            "pull_request": self.pull_request(),
            "repository": {"default_branch": "main", "full_name": REPOT},
        }
        return {
            "event_name": "pull_request",
            "workflow": "arbetsflödet",
            "ref": f"refs/pull/{self.pr}/merge",
            "head_ref": PR_ENS_GREN,
            "base_ref": "main",
            "sha": "c" * 40,
            "actor": self.actor,
            "repository": REPOT,
            "server_url": "https://github.com",
            "token": "jobbets-token",
            "run_id": korning,
            "run_attempt": str(self.forsok),
            "event": event,
        }


@dataclass(frozen=True)
class PushTillMain(Handelse):
    """En push till `main`. PR:en saknas i händelsen. I GitHub är `null == false` sant, så
    `draft` är falskt här, som ett villkor på det räknas ut där."""

    def grenen(self) -> str:
        return "main"

    def github(self, korning: str = "1") -> Data:
        event = {"pull_request": {"number": "", "draft": False, "labels": []}}
        kontexten = super().github(korning)
        return {**kontexten, "event_name": "push", "ref": "refs/heads/main", "event": event}


def etiketten_satts(etikett: str, fore: Handelse) -> Handelse:
    """Etiketten sätts på PR:en så som den var vid händelsen `fore`."""
    etiketter = (*fore.etiketter, etikett)
    return replace(fore, action="labeled", etiketter=etiketter, etikett=etikett)


PUSH_I_UTKAST = Handelse("synchronize", utkast=True)
PUSH_I_UTKAST_MED_ETIKETTEN = Handelse("synchronize", utkast=True, etiketter=(SKARMBILDER,))
PUSH_I_KLAR = Handelse("synchronize", utkast=False)
MARKERAD_SOM_KLAR = Handelse("ready_for_review", utkast=False)
SKARMBILDER_I_UTKAST = etiketten_satts(SKARMBILDER, PUSH_I_UTKAST)
STANGD = Handelse("closed", utkast=False)
PUSH_TILL_MAIN = PushTillMain("", utkast=False)


# --- Arbetsflödena ---


@cache
def flodet(fil: Path) -> Data:
    """Arbetsflödet, inläst en gång, eftersom proven läser det många gånger."""
    return arbetsfloden.las_yaml(fil)


def jobben(fil: Path) -> dict[str, Data]:
    data: dict[str, Data] = flodet(fil)["jobs"]
    return data


# --- Vilka arbetsflöden startar ---------------------------------------------------------


def _alla_ignoreras(filer: list[str], monster: list[str]) -> bool:
    regler = [sajtandring.som_regex(m) for m in monster]
    return all(any(regel.fullmatch(fil) for regel in regler) for fil in filer)


@cache
def _utlosarna(fil: Path) -> Data:
    return arbetsfloden.utlosarna(fil)


def startar(fil: Path, handelse: Handelse, andrade: tuple[str, ...]) -> bool:
    """Om arbetsflödet startar när händelsen sker på en PR som ändrar filerna."""
    utlosarna = _utlosarna(fil)
    if isinstance(handelse, PushTillMain):
        return "push" in utlosarna
    installningar = utlosarna.get("pull_request") or {}
    if handelse.action not in installningar.get("types", FORVALDA_TYPER):
        return False
    return not _alla_ignoreras(list(andrade), installningar.get("paths-ignore", []))


def anropar_underlaget(jobb: Data) -> bool:
    return str(jobb.get("uses", "")) == f"./.github/workflows/{UNDERLAG.name}"


def anropen(fil: Path) -> dict[str, Data]:
    """Jobben i arbetsflödet som anropar `underlag.yml`."""
    return {namn: j for namn, j in jobben(fil).items() if anropar_underlaget(j)}


def indata(jobb: Data, kontext: Data) -> Data:
    """Indatan till det återanvändbara arbetsflödet: värdet under `with`, annars `default`."""
    utlosaren = _utlosarna(UNDERLAG).get("workflow_call") or {}
    deklarerad = utlosaren.get("inputs") or {}
    forval = {namn: data.get("default", "") for namn, data in deklarerad.items()}
    givna = {namn: _vardet(varde, kontext) for namn, varde in (jobb.get("with") or {}).items()}
    return {**forval, **givna}


def _vardet(varde: Any, kontext: Data) -> Any:
    """Värdet som text, utom `true` och `false`, som förblir booleska i `inputs`."""
    if isinstance(varde, bool):
        return varde
    text = uttryck.fyll_i(varde, kontext)
    return text == "true" if text in ("true", "false") else text


# --- `concurrency` ----------------------------------------------------------------------


@dataclass(frozen=True)
class Grupp:
    namn: str
    avbryter: bool


def _gruppen(niva: Data, kontext: Data) -> list[Grupp]:
    if "concurrency" not in niva:
        return []
    concurrency = niva["concurrency"]
    data = concurrency if isinstance(concurrency, dict) else {"group": concurrency}
    avbryter = uttryck.fyll_i(data.get("cancel-in-progress", False), kontext).lower()
    return [Grupp(uttryck.fyll_i(data["group"], kontext), avbryter == "true")]


def flodets_grupper(fil: Path, handelse: Handelse) -> list[Grupp]:
    """Gruppen som körningen håller, också när inget jobb startar."""
    return _gruppen(flodet(fil), {"github": handelse.github(f"1{fil.stem}")})


def stadningens_grupper(handelse: Handelse) -> list[Grupp]:
    kontext = {"github": handelse.github()}
    jobbet = jobben(GRANSKNING)["stadning"]
    return [*flodets_grupper(GRANSKNING, handelse), *_gruppen(jobbet, kontext)]


def publiceringens_grupper(fil: Path, handelse: Handelse) -> list[Grupp]:
    """Grupperna som jobbet `publicera` håller när arbetsflödet `fil` anropar `underlag.yml`."""
    kontext: Data = {"github": handelse.github(), "needs": {}}
    hittade = list(anropen(fil).values())
    assert len(hittade) == 1, f"{fil.name} ska anropa {UNDERLAG.name} i ett jobb"
    anropet = hittade[0]
    inne = {**kontext, "inputs": indata(anropet, kontext)}
    return [
        *flodets_grupper(fil, handelse),
        *_gruppen(anropet, kontext),
        *_gruppen(flodet(UNDERLAG), inne),
        *_gruppen(jobben(UNDERLAG)["publicera"], inne),
    ]


def stoppar(nya: list[Grupp], tidigare: list[Grupp], *, tidigare_vantar: bool = False) -> bool:
    """Om den nya körningen stoppar den tidigare, som pågår eller väntar i en gemensam grupp."""
    namnen = {grupp.namn.lower() for grupp in tidigare}
    gemensamma = [grupp for grupp in nya if grupp.namn.lower() in namnen]
    return any(tidigare_vantar or grupp.avbryter for grupp in gemensamma)


def delar_grupp(ena: list[Grupp], andra: list[Grupp]) -> bool:
    return stoppar(ena, andra, tidigare_vantar=True)
