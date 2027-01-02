"""Kör jobben för granskningsunderlaget från händelse till publicering (T465, R66 punkt 2).

`Github` är ett låtsat GitHub: ett repo med `main` och en PR, körningarna av CI, artefakterna och
kommentarerna. `skicka` startar arbetsflödena som lyssnar på händelsen och kör deras jobb, också
jobben i `underlag.yml`. Testerna ser vad som hände: hur många gånger end-to-end-testerna kördes,
och vad som hamnade på grenen `granskning` och i kommentaren.

Git är riktigt och pushar till ett repo i testets katalog. `gh`, `uv` och några till är låtsade
(`latsad_github.py`). `actions/checkout`, `upload-artifact` och `download-artifact` görs här, och
andra actions hoppas över. Jobben i `FRISTAENDE` rör inte underlaget och körs inte, utom i
`dokumentpushar.py`, som bygger på `Github` och kör hela CI med riktiga commits.

En utcheckning utan `fetch-depth: 0` får bara den sista commiten, och ett jobb får bara läsa
körningarna och hämta andra körningars artefakter med `actions: read`, som hos GitHub.
"""

import os
import shutil
import subprocess
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType
from typing import Any

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "tests" / "unit"))

import arbetsfloden  # noqa: E402
import latsad_github  # noqa: E402
import prhandelser  # noqa: E402
import uttryck  # noqa: E402
from arbetsflodeskorning import Verkstad, skapa_verkstad  # noqa: E402
from driftsattningskorning import Driftsattningsjobb, villkoret_galler  # noqa: E402
from prhandelser import Handelse  # noqa: E402

Data = dict[str, Any]

FRISTAENDE = ("kvalitet", "tackning", "matt_kommentar", "infra")
"""Jobben i `ci.yml` som inte rör underlaget."""
EN_MALL = "src/djpiggvar/mallar/bas.html.j2"
INFRA = "infra/app.py"
CI_FLODET = ".github/workflows/ci.yml"
GREN_MED_BILDER = "granskning"
PR_ENS_GREN = "pr"
REFERENSER_TILL_MAIN = ("main", "refs/heads/main")
# Länken i runnerns katalog till det låtsade GitHub, så att alla jobb delar kommandona.
VARLDEN = "varlden"
# Varje kommando skrivs upp med körningens id. Det som bara ska lyckas når inte Python, så att
# provet går fort: `tests/[aisu]` är alla testkataloger utom end-to-end.
# Börjar kommandot som raden i filen FALLERANDE fallerar det.
FALLERANDE = "fallerande.txt"
SKRIV_UPP = f"""VARLDEN="$RUNNER_TEMP/{VARLDEN}"
echo "$GITHUB_RUN_ID {{namn}} $*" >> "$VARLDEN/kommandon.txt"
if [ -s "$VARLDEN/{FALLERANDE}" ]; then
  read -r BORJAN < "$VARLDEN/{FALLERANDE}"
  case "{{namn}} $*" in "$BORJAN"*) exit 1 ;; esac
fi"""
LATSAT_KOMMANDO = f"""#!/bin/sh
{SKRIV_UPP}
case "{{namn}} $*" in
  "uv sync"*|*" -m djpiggvar."*|*" python -c "*) exit 0 ;;
  "uv run ruff"*|"uv run mypy"*|"uv run coverage"*|"uv run lint-imports"*) exit 0 ;;
  "uv run pytest tests/"[aisu]*) exit 0 ;;
esac
export {latsad_github.VARLDENS_KATALOG}="$RUNNER_TEMP/{VARLDEN}"
exec "{sys.executable}" -IS "{ROT / "tests" / "unit" / "latsad_github.py"}" {{namn}} "$@"
"""
# `npm ci` lämnar node_modules, och `make check-dok` behöver dem och hela historiken, som i
# Makefile och arkitekturgrinden.
NPM = f"""#!/bin/sh
{SKRIV_UPP}
[ "$*" != ci ] || mkdir -p node_modules
"""
MAKE = f"""#!/bin/sh
{SKRIV_UPP}
case " $* " in *" check-dok "*) ;; *) exit 0 ;; esac
[ -d node_modules ] || exit 2
[ "$(git rev-parse --is-shallow-repository)" = false ]
"""
# Kommandon som bara ska lyckas, och `sleep`, som räknas. De är skalskript, så att provet går fort.
ENKLA_KOMMANDON = {
    **dict.fromkeys(("npx", "sudo", "ffmpeg"), f"#!/bin/sh\n{SKRIV_UPP}\n"),
    "npm": NPM,
    "make": MAKE,
    "sleep": f'#!/bin/sh\nprintf . >> "$RUNNER_TEMP/{VARLDEN}/{latsad_github.VILORNA}"\n',
}
PLAYWRIGHT = "./.github/actions/playwright"
# Repot skriver upp varje push i händelserna.
HOOKEN = """#!/bin/sh
echo "push $1" >> '{handelserna}'
"""


# --- Repot ------------------------------------------------------------------------------


def git(katalog: Path, *argument: str) -> str:
    miljo = {
        "PATH": os.environ["PATH"],
        "HOME": str(katalog),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
    }
    vem = ["-c", "user.name=Test", "-c", "user.email=test@exempel.se"]
    svar = subprocess.run(
        ["git", *vem, *argument],
        cwd=katalog,
        env=miljo,
        capture_output=True,
        text=True,
        check=True,
    )
    return svar.stdout


@cache
def _repot_med_en_pr(andrad: str) -> TemporaryDirectory[str]:
    """Ett repo med skripten och arbetsflödena på `main`, och en PR som ändrar en fil."""
    katalog = TemporaryDirectory()
    repot = Path(katalog.name)
    git(repot, "init", "-q", "-b", "main")
    for del_ in ("scripts", ".github"):
        ignorera = shutil.ignore_patterns("__pycache__")
        shutil.copytree(ROT / del_, repot / del_, ignore=ignorera)
    git(repot, "add", "-A")
    git(repot, "commit", "-q", "-m", "main")
    git(repot, "switch", "-q", "-c", PR_ENS_GREN)
    (repot / andrad).parent.mkdir(parents=True, exist_ok=True)
    # Raden läggs till sist, så att ett skript eller arbetsflöde som PR:en ändrar fortfarande går.
    with (repot / andrad).open("a", encoding="utf-8") as fil:
        fil.write("# ändrad i PR:en\n")
    git(repot, "add", "-A")
    git(repot, "commit", "-q", "-m", "PR:en")
    return katalog


# --- Ett jobb ---------------------------------------------------------------------------


@dataclass
class Underlagsjobb(Driftsattningsjobb):
    """Ett jobb där utcheckningarna och artefakterna görs mot det låtsade GitHub."""

    github: "Github | None" = field(default=None)
    stegen: list[Data] = field(default_factory=list)

    def _spara_utfallet(self, steg: Data, utfallet: str) -> None:
        super()._spara_utfallet(steg, utfallet)
        self.stegen.append({"name": steg.get("name", ""), "conclusion": utfallet})

    def _kor_stegets_delar(self, steg: Data) -> bool:
        anvander = str(steg.get("uses", "")).split("@")[0]
        if anvander == PLAYWRIGHT:
            return True  # har egna tester i test_playwrights_systempaket.py
        if "run" in steg or arbetsfloden.ar_egen_action(steg):
            return super()._kor_stegets_delar(steg)
        assert self.github is not None
        gor = self._actions().get(anvander)
        if gor is None:
            return True
        med = {n: self._indatans_varde(v) for n, v in (steg.get("with") or {}).items()}
        return gor(steg, med)

    def _indatans_varde(self, varde: object) -> str:
        """Värdet som en action får det: `true` i YAML är texten `true`, inte Pythons `True`."""
        if isinstance(varde, bool):
            return str(varde).lower()
        return uttryck.fyll_i(varde, self.kontext)

    def _actions(self) -> dict[str, Callable[[Data, dict[str, str]], bool]]:
        return {
            "actions/checkout": self._checka_ut,
            "actions/upload-artifact": self._ladda_upp,
            "actions/download-artifact": self._ladda_ner,
        }

    def _plats(self, vagen: str) -> Path:
        return self.verkstad.arbetskatalog / vagen

    def _checka_ut(self, _steg: Data, med: dict[str, str]) -> bool:
        assert self.github is not None
        ref = med.get("ref", "")
        fran_main = ref in REFERENSER_TILL_MAIN
        gren = "main" if fran_main else self.github.grenen(ref, self.kontext["github"])
        djupet = med.get("fetch-depth", "1")
        historiken = [] if djupet == "0" else ["--depth", djupet]
        malet = self._plats(med.get("path", "."))
        malet.mkdir(parents=True, exist_ok=True)
        git(malet, "clone", "-q", "-b", gren, *historiken, f"file://{self.github.repot}", ".")
        # Som i actionen: en senare `git fetch` når alla grenar, också efter en ytlig hämtning.
        git(malet, "config", "remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*")
        return True

    def _ladda_upp(self, steg: Data, med: dict[str, str]) -> bool:
        assert self.github is not None
        kallan = self._plats(med["path"])
        if not kallan.exists():
            return med.get("if-no-files-found") != "error"
        namn = med["name"]
        if self.github.uppladdningen_fallerar(namn) or not self._namnet_ar_ledigt(namn, med):
            return False
        artefaktens_id = self.github.spara_artefakten(self._korningen(), namn, kallan)
        utdata = {"outputs": {"artifact-id": str(artefaktens_id)}}
        self.kontext["steps"][steg.get("id", "")] = utdata
        return True

    def _namnet_ar_ledigt(self, namn: str, med: dict[str, str]) -> bool:
        """Ett namn får bara finnas en gång i en körning. `overwrite` ersätter den som finns."""
        assert self.github is not None
        if med.get("overwrite") == "true":
            self.github.ta_bort_artefakten(self._korningen(), namn)
        katalogen = self.github.katalog
        return not latsad_github.artefaktens_katalog(katalogen, self._korningen(), namn).exists()

    def _ladda_ner(self, _steg: Data, med: dict[str, str]) -> bool:
        """En annan körnings artefakt kräver `run-id` och `github-token`, som i actionen."""
        assert self.github is not None
        korningen = med.get("run-id", self._korningen())
        token = med.get("github-token", "")
        if korningen != self._korningen() and not latsad_github.far_lasa_korningar(token):
            return False
        malet = self._plats(med.get("path", "."))
        katalog = self.github.katalog
        if med.get("name"):
            return latsad_github.packa_upp(katalog, korningen, med["name"], malet)
        tillsammans = med.get("merge-multiple") == "true"
        for namn in self.github.artefakter_som_matchar(korningen, med.get("pattern", "*")):
            latsad_github.packa_upp(
                katalog, korningen, namn, malet if tillsammans else malet / namn
            )
        return True

    def _korningen(self) -> str:
        return str(self.kontext["github"]["run_id"])


# --- En körning av ett arbetsflöde ------------------------------------------------------


def behover(jobb: Data) -> list[str]:
    """Jobben som jobbet väntar på."""
    namnen = jobb.get("needs", [])
    return [namnen] if isinstance(namnen, str) else list(namnen)


@dataclass
class Korning:
    """En körning av ett arbetsflöde, eller av `underlag.yml` inuti den."""

    github: "Github"
    fil: Path
    kontext: Data
    klara: Data = field(default_factory=dict)

    def kor(self) -> dict[str, str]:
        """Kör jobben i den ordning de väntar på varandra, och ger resultatet för varje jobb."""
        kvar = self._i_ordning()
        while kvar:
            redo = [namn for namn in kvar if self._ar_redo(namn)]
            assert redo, f"jobben väntar på varandra: {kvar}"
            self.klara[redo[0]] = self._kor_jobbet(redo[0])
            self.github.jobbet_klart(self, redo[0])
            kvar.remove(redo[0])
        return {namn: str(data["result"]) for namn, data in self.klara.items()}

    def _jobbet(self, namn: str) -> Data:
        return prhandelser.jobben(self.fil)[namn]

    def _i_ordning(self) -> list[str]:
        """Anropen av `underlag.yml` sist, så att sajtjobbet är klart när de börjar."""
        jobben = prhandelser.jobben(self.fil)
        return sorted(jobben, key=lambda namn: prhandelser.anropar_underlaget(jobben[namn]))

    def _ar_redo(self, namn: str) -> bool:
        return all(annat in self.klara for annat in behover(self._jobbet(namn)))

    def _jobbets_kontext(self, jobb: Data) -> Data:
        needs = {namn: self.klara[namn] for namn in behover(jobb)}
        return {**self.kontext, "needs": needs}

    def _ska_koras(self, jobb: Data, kontext: Data) -> bool:
        nagot_saknas = any(n["result"] != "success" for n in kontext["needs"].values())
        avbruten = any(klart["result"] == "cancelled" for klart in self.klara.values())
        return villkoret_galler(jobb, kontext, misslyckat=nagot_saknas, avbruten=avbruten)

    def _kor_jobbet(self, namn: str) -> Data:
        jobb = self._jobbet(namn)
        kontext = self._jobbets_kontext(jobb)
        if self.fil == prhandelser.CI and namn in self.github.bestamda_resultat:
            return {"result": self.github.bestamda_resultat[namn], "outputs": {}}
        if not self._ska_koras(jobb, kontext):
            return {"result": "skipped", "outputs": {}}
        if self.fil == prhandelser.CI and namn in self.github.hoppar_over:
            return {"result": "success", "outputs": {}}
        if prhandelser.anropar_underlaget(jobb):
            return self._kor_underlaget(jobb, kontext)
        return self._kor_stegen(jobb, kontext)

    def _kor_underlaget(self, jobb: Data, kontext: Data) -> Data:
        inne = {**self.kontext, "inputs": prhandelser.indata(jobb, kontext)}
        resultaten = Korning(self.github, prhandelser.UNDERLAG, inne).kor()
        return {"result": _sammanlagt(resultaten), "outputs": {}}

    def _kor_stegen(self, jobb: Data, kontext: Data) -> Data:
        flodet = prhandelser.flodet(self.fil)
        ratterna = jobb.get("permissions", flodet.get("permissions"))
        token = latsad_github.token_med(ratterna or {})
        korningen = Underlagsjobb(
            flodet,
            jobb,
            {**kontext, "github": {**kontext["github"], "token": token}},
            self.github.ny_verkstad(),
            github=self.github,
        )
        lyckades = korningen.kor()
        utdata = {
            namn: uttryck.fyll_i(varde, korningen.kontext)
            for namn, varde in (jobb.get("outputs") or {}).items()
        }
        resultatet = "success" if lyckades else "failure"
        return {"result": resultatet, "outputs": utdata, "steps": korningen.stegen}


def _sammanlagt(resultaten: dict[str, str]) -> str:
    return "failure" if "failure" in resultaten.values() else "success"


@cache
def _de_latsade() -> TemporaryDirectory[str]:
    """Katalogen med de låtsade kommandona, som alla körningar delar."""
    katalog = TemporaryDirectory()
    python = dict.fromkeys(latsad_github.KOMMANDONA, LATSAT_KOMMANDO)
    for namn, skript in {**python, **ENKLA_KOMMANDON}.items():
        fil = Path(katalog.name) / namn
        fil.write_text(skript.format(namn=namn), encoding="utf-8")
        fil.chmod(0o755)
    return katalog


# --- Det låtsade GitHub -----------------------------------------------------------------


@dataclass(frozen=True)
class Lage:
    """Det som gäller i provet, utöver händelserna."""

    andrad: str = EN_MALL
    e2e_fallerar: bool = False
    kommentaren_fallerar: bool = False


class Github:
    """Repot, PR:en, körningarna, artefakterna och kommentarerna."""

    hoppar_over: tuple[str, ...] = FRISTAENDE
    """Jobben i `ci.yml` som räknas som gröna utan att köras."""
    bestamda_resultat: Mapping[str, str] = MappingProxyType({})
    """Jobben i `ci.yml` som får ett bestämt resultat utan att köras. `cancelled` betyder att
    hela körningen avbryts medan jobbet pågår, så att `cancelled()` är sant för jobben efter."""

    def __init__(self, rot: Path, lage: Lage | None = None) -> None:
        self.rot = rot
        self.lage = lage or Lage()
        self.katalog = rot / "varlden"
        self.katalog.mkdir(parents=True)
        self._antal_korningar = 0
        self._stangd = False
        self._nasta_uppladdning_fallerar = ""
        self.repot = self._skapa_repot()
        varlden = {
            "pr": prhandelser.PUSH_I_UTKAST.pull_request(),
            "korningar": [],
            "kommentarer": [],
            "e2e_fallerar": self.lage.e2e_fallerar,
            "kommentaren_fallerar": self.lage.kommentaren_fallerar,
        }
        latsad_github.skriv_varlden(self.katalog, varlden)

    def _skapa_repot(self) -> Path:
        repot = self.rot / "repot.git"
        git(self.rot, "clone", "-q", "--bare", _repot_med_en_pr(self.lage.andrad).name, str(repot))
        self._installera_hooken(repot)
        return repot

    def _installera_hooken(self, repot: Path) -> None:
        hooken = repot / "hooks" / "update"
        hooken.parent.mkdir(exist_ok=True)
        handelserna = self.katalog / latsad_github.HANDELSERNA
        hooken.write_text(HOOKEN.format(handelserna=handelserna), encoding="utf-8")
        hooken.chmod(0o755)

    def grenen(self, _ref: str, _github: Data) -> str:
        """Grenen som en utcheckning hämtar när den inte hämtar `main`."""
        return PR_ENS_GREN

    def andrade_filer(self) -> tuple[str, ...]:
        """Filerna som PR:en ändrar jämfört med `main`."""
        return (self.lage.andrad,)

    def ny_verkstad(self) -> Verkstad:
        """En tom runner för ett jobb."""
        rot = self.rot / f"runner-{len(list(self.rot.glob('runner-*')))}"
        rot.mkdir()
        verkstad = replace(skapa_verkstad(rot), kommandon=Path(_de_latsade().name))
        (verkstad.runner / VARLDEN).symlink_to(self.katalog)
        return verkstad

    # --- Händelser ---

    def skicka(self, handelse: Handelse) -> dict[str, dict[str, str]]:
        """Startar arbetsflödena som lyssnar på händelsen och kör dem klart. Ger resultatet för
        varje jobb i varje arbetsflöde som startade."""
        self._andra(lambda varlden: varlden.update(pr=self._pr_en_vid(handelse)))
        startade = [
            fil
            for fil in prhandelser.FLODENA
            if prhandelser.startar(fil, handelse, self.andrade_filer())
        ]
        return {fil.name: self._kor(fil, handelse) for fil in startade}

    def stang_pr_en_under_tiden(self) -> None:
        """PR:en stängs efter att händelsen skickades, så händelsens PR är fortfarande öppen."""
        self._stangd = True

    def _pr_en_vid(self, handelse: Handelse) -> Data:
        pr = handelse.pull_request()
        return {**pr, "state": "closed"} if self._stangd else pr

    def _kor(self, fil: Path, handelse: Handelse) -> dict[str, str]:
        self._antal_korningar += 1
        korningens_id = 900 + self._antal_korningar
        if fil == prhandelser.CI:
            self._lagg_till_korningen(korningens_id, handelse)
        kontext = {"github": handelse.github(str(korningens_id)), "vars": {}, "secrets": {}}
        resultaten = Korning(self, fil, kontext).kor()
        if fil == prhandelser.CI:
            self._andra(lambda varlden: varlden["korningar"][-1].update(pagar=False))
        return resultaten

    # --- Körningarna av CI ---

    def _andra(self, andringen: Callable[[Data], None]) -> None:
        varlden = latsad_github.las_varlden(self.katalog)
        andringen(varlden)
        latsad_github.skriv_varlden(self.katalog, varlden)

    def _lagg_till_korningen(self, korningens_id: int, handelse: Handelse) -> None:
        korningen = {
            "id": korningens_id,
            "name": "CI",
            "path": ".github/workflows/ci.yml",
            "head_sha": handelse.commit,
            "head_branch": handelse.grenen(),
            "event": handelse.github()["event_name"],
            "conclusion": "success",
            "pagar": True,
            "jobs": [],
            "artifacts": [],
        }
        self._andra(lambda varlden: varlden["korningar"].append(korningen))

    def jobbet_klart(self, korningen: Korning, namn: str) -> None:
        """Jobbet syns i körningen hos GitHub, bara för CI."""
        if korningen.fil != prhandelser.CI:
            return
        slutsats = str(korningen.klara[namn]["result"])
        jobbet = {
            "id": len(korningen.klara),
            "name": prhandelser.jobben(korningen.fil)[namn].get("name", namn),
            "conclusion": slutsats,
            "steps": korningen.klara[namn].get("steps", []),
            "klar_efter": 0,
        }
        self._andra(lambda varlden: self._lagg_till_jobbet(varlden["korningar"][-1], jobbet))

    def _lagg_till_jobbet(self, korningen: Data, jobbet: Data) -> None:
        korningen["jobs"].append(jobbet)
        if jobbet["conclusion"] == "failure":
            korningen["conclusion"] = "failure"

    def andra_sajtjobbet(
        self, *, klar_efter: int = 0, slutsats: str = "", artefakterna_finns: bool = True
    ) -> None:
        """Ändrar sajtjobbet i den senaste körningen av CI. `klar_efter` är antalet `sleep` innan
        det är klart, och artefakterna finns först då."""
        tiden = latsad_github.vilorna(self.katalog) + klar_efter

        def andringen(varlden: Data) -> None:
            korningen = varlden["korningar"][-1]
            (jobbet,) = [j for j in korningen["jobs"] if j["name"] == sajtjobbets_namn()]
            jobbet.update(klar_efter=tiden, conclusion=slutsats or jobbet["conclusion"])
            artefakterna = korningen["artifacts"] if artefakterna_finns else []
            korningen["artifacts"] = [{**a, "klar_efter": tiden} for a in artefakterna]

        self._andra(andringen)

    def lagg_till_ett_jobb_som_pagar(self) -> None:
        """Ett annat jobb i den senaste körningen av CI, som inte blir klart under provet."""
        jobbet = {"id": 99, "name": "Ett annat jobb", "conclusion": None, "klar_efter": 10**9}
        self._andra(lambda varlden: varlden["korningar"][-1]["jobs"].append(jobbet))

    # --- Artefakterna ---

    def spara_artefakten(self, korningen: str, namn: str, kallan: Path) -> int:
        malet = latsad_github.artefaktens_katalog(self.katalog, korningen, namn)
        if kallan.is_dir():
            shutil.copytree(kallan, malet)
        else:
            malet.mkdir(parents=True)
            shutil.copy(kallan, malet)
        artefakten = {"id": 7000 + len(namn), "name": namn, "klar_efter": 0}
        self._andra(
            lambda varlden: _korningen_i(varlden, korningen)["artifacts"].append(artefakten)
        )
        return 7000 + len(namn)

    def ta_bort_artefakten(self, korningen: str, namn: str) -> None:
        malet = latsad_github.artefaktens_katalog(self.katalog, korningen, namn)
        shutil.rmtree(malet, ignore_errors=True)

        def andringen(varlden: Data) -> None:
            data = _korningen_i(varlden, korningen)
            data["artifacts"] = [a for a in data["artifacts"] if a["name"] != namn]

        self._andra(andringen)

    def lat_nasta_uppladdning_fallera(self, namn: str) -> None:
        self._nasta_uppladdning_fallerar = namn

    def uppladdningen_fallerar(self, namn: str) -> bool:
        """Om den här uppladdningen ska fallera. Nästa med samma namn lyckas."""
        fallerar = self._nasta_uppladdning_fallerar == namn
        if fallerar:
            self._nasta_uppladdning_fallerar = ""
        return fallerar

    def artefakter_som_matchar(self, korningen: str, monster: str) -> list[str]:
        namnen = latsad_github.artefakterna_nu(self.katalog, korningen)
        return [namn for namn in namnen if Path(namn).match(monster)]

    # --- Det som hände ---

    def handelserna(self) -> list[str]:
        fil = self.katalog / latsad_github.HANDELSERNA
        return fil.read_text(encoding="utf-8").splitlines() if fil.is_file() else []

    def antal(self, borjan: str) -> int:
        return sum(1 for rad in self.handelserna() if rad.startswith(borjan))

    def etiketterna(self) -> list[str]:
        return [str(e["name"]) for e in latsad_github.las_varlden(self.katalog)["pr"]["labels"]]

    def kommentarerna(self) -> list[str]:
        return [str(k["body"]) for k in latsad_github.las_varlden(self.katalog)["kommentarer"]]

    def kommentaren(self) -> str:
        """Kommentaren med granskningsunderlaget."""
        markoren = latsad_github.UNDERLAGETS_MARKOR
        underlagets = [text for text in self.kommentarerna() if text.startswith(markoren)]
        return underlagets[-1] if underlagets else ""

    def publicerade_filer(self) -> dict[str, str]:
        """Filerna på grenen `granskning`, med sökvägen och innehållet."""
        grenarna = git(self.repot, "branch", "--format=%(refname:short)").split()
        if GREN_MED_BILDER not in grenarna:
            return {}
        filer = git(self.repot, "ls-tree", "-r", "--name-only", GREN_MED_BILDER).splitlines()
        return {
            fil: git(self.repot, "show", f"{GREN_MED_BILDER}:{fil}")
            for fil in filer
            if fil.startswith("pr-")
        }

    def underlaget(self, commit: str) -> dict[str, str]:
        """Bilderna och videorna som är publicerade för commiten, utan kommentarens text."""
        katalogen = f"/{commit[:7]}/"
        filerna = {
            fil.split(katalogen, 1)[1]: text
            for fil, text in self.publicerade_filer().items()
            if katalogen in fil
        }
        return {fil: text for fil, text in filerna.items() if fil != "kommentar.md"}


def sajtjobbets_namn() -> str:
    return str(prhandelser.jobben(prhandelser.CI)["sajt"]["name"])


def _korningen_i(varlden: Data, korningen: str) -> Data:
    """Körningen med id:t. En körning av `granskning.yml` läggs till när den sparar något."""
    for data in varlden["korningar"]:
        if str(data["id"]) == korningen:
            hittad: Data = data
            return hittad
    ny = {
        "id": int(korningen),
        "name": "Granskning",
        "path": ".github/workflows/granskning.yml",
        "head_sha": prhandelser.COMMITEN,
        "head_branch": prhandelser.PR_ENS_GREN,
        "event": "pull_request",
        "conclusion": "success",
        "jobs": [],
        "artifacts": [],
    }
    varlden["korningar"].insert(0, ny)
    return ny
