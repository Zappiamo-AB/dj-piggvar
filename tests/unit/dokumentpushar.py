"""Pushar till en PR med riktiga commits, där varje push kör hela CI (T466, R66 punkt 3).

`Pushar` bygger på det låtsade GitHub i `underlagskorning.py`. PR:ens gren och `main` är riktiga
grenar, och utcheckningen av en PR är merge-commiten, som hos GitHub: `HEAD^1` är `main` och
`HEAD^2` är PR:ens sista commit. Alla jobb i `ci.yml` körs.

Varje push ger en `Korningen`, som säger vilka kontroller som kördes, vad de krävda jobben slutade
med, vad sammanfattningen säger och vilken körning måtten i artefakten `matt` kommer från.
"""

import copy
import json
import re
import shutil
import sys
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "tests" / "unit"))

import latsad_github  # noqa: E402
import prhandelser  # noqa: E402
import underlagskorning  # noqa: E402
from prhandelser import Handelse, PushTillMain  # noqa: E402
from underlagskorning import FALLERANDE, PR_ENS_GREN, Github, git  # noqa: E402

Data = dict[str, Any]

MERGE_COMMITEN = "merge"
"""Grenen med PR:ens merge-commit, som `refs/pull/<n>/merge` hos GitHub."""
MALLEN = "src/djpiggvar/mallar/bas.html.j2"
ETT_DOKUMENT = "docs/drift.md"
# Filerna på `main`, utöver skripten och arbetsflödena. Jobben har cms/ och infra/ som katalog.
FILERNA_PA_MAIN = (
    MALLEN,
    ETT_DOKUMENT,
    "specs/002-arbetssatt/tasks.md",
    "CLAUDE.md",
    "cms/package.json",
    "infra/app.py",
)
KRAVDA = (
    "Lint, typkontroll, arkitektur och tester",
    "Bygge, sajttester och end-to-end",
    "Syntes av infrastrukturen",
    "Täckning, kravmatris och måtten i PR:en",
)
"""Kontrollerna som grenskyddet kräver."""

DOKUMENTEN = "kontrollerna för dokument"
# Kontrollerna i CI och hur deras kommando börjar.
KONTROLLERNA = {
    DOKUMENTEN: "make check-dok",
    "mypy": "uv run mypy",
    "enhetstesterna": "uv run pytest tests/unit ",
    "integrationstesterna": "uv run pytest tests/integration ",
    "täckningsgrinden": "make tackningsgrind",
    "cdk synth": "npx --no-install cdk synth",
    "sajttesterna": "uv run pytest tests/sajt ",
    "Lighthouse": "npx --no-install lhci autorun",
    "end-to-end": "uv run pytest tests/e2e ",
    "skärmbilderna före": "uv run pytest tests/e2e/test_granskning.py ",
}
BARA_DOKUMENTEN = {DOKUMENTEN}
ALLT_UTOM_SAJTEN = {
    "mypy",
    "enhetstesterna",
    "integrationstesterna",
    "täckningsgrinden",
    "cdk synth",
}
"""Det som körs för en PR som inte kan ändra sajten (T191)."""
ALLT = ALLT_UTOM_SAJTEN | {"sajttesterna", "Lighthouse", "end-to-end"}

ROD, AVBRUTEN, PAGAR = "röd", "avbruten", "pågår"
SAKNAS, UTGANGEN, GAR_INTE_ATT_HAMTA = "saknas", "har gått ut", "går inte att hämta"


@dataclass(frozen=True)
class Korningen:
    """CI-körningen som en push gav."""

    id: str
    commit: str
    kravda: dict[str, str]
    kontrollerna: set[str]
    sammanfattningen: str
    matten_fran: str

    def ar_gron(self) -> bool:
        return self.kravda == dict.fromkeys(KRAVDA, "success")

    def korde_bara_dokumenten(self) -> bool:
        return self.kontrollerna == BARA_DOKUMENTEN and self.ar_gron()

    def korde(self, allt: set[str]) -> bool:
        return allt <= self.kontrollerna and self.ar_gron()

    def bygger_pa(self, annan: "Korningen") -> bool:
        """Om sammanfattningen säger att resultatet bygger på den andra körningens commit."""
        return annan.commit[:7] in self.sammanfattningen


def _kontrollerna_i(kommandona: list[str]) -> set[str]:
    return {
        namn
        for namn, borjan in KONTROLLERNA.items()
        if any(f"{kommandot} ".startswith(borjan) for kommandot in kommandona)
    }


@cache
def _repot_med_main() -> TemporaryDirectory[str]:
    """Ett repo med `main` och en gren för PR:en, som ännu inte ändrar något."""
    katalog = TemporaryDirectory()
    repot = Path(katalog.name)
    git(repot, "init", "-q", "-b", "main")
    for del_ in ("scripts", ".github"):
        ignorera = shutil.ignore_patterns("__pycache__")
        shutil.copytree(ROT / del_, repot / del_, ignore=ignorera)
    # Paketeringen behöver nätet och hela repot, och säger inget om vilka kontroller som körs.
    (repot / "scripts" / "paketera_lambda.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    for fil in FILERNA_PA_MAIN:
        _lagg_till_en_rad(repot / fil)
    historiken = repot / "docs" / "matt" / "historik.json"
    historiken.parent.mkdir()
    historiken.write_text("[]\n", encoding="utf-8")
    git(repot, "add", "-A")
    git(repot, "commit", "-q", "-m", "main")
    git(repot, "branch", PR_ENS_GREN)
    return katalog


def _lagg_till_en_rad(fil: Path) -> None:
    fil.parent.mkdir(parents=True, exist_ok=True)
    with fil.open("a", encoding="utf-8") as oppen:
        oppen.write("# en ny rad\n")


class Pushar(Github):
    """En PR utan commits, och det låtsade GitHub som den ligger i."""

    hoppar_over = ()

    def _skapa_repot(self) -> Path:
        repot = self.rot / "repot.git"
        mallen = _repot_med_main().name
        git(self.rot, "clone", "-q", "--bare", mallen, str(repot))
        git(self.rot, "clone", "-q", "-b", PR_ENS_GREN, mallen, "arbetet")
        git(self._arbetet(), "branch", "-q", "main", "origin/main")
        self._installera_hooken(repot)
        return repot

    def _arbetet(self) -> Path:
        """Utvecklarens utcheckning av PR:ens gren."""
        return self.rot / "arbetet"

    def kopian(self, rot: Path) -> "Pushar":
        """En egen kopia i en annan katalog, så att flera tester kan börja i samma läge."""
        ignorera = shutil.ignore_patterns("runner-*")
        shutil.copytree(self.rot, rot, ignore=ignorera, dirs_exist_ok=True)
        ny = copy.copy(self)
        ny.rot, ny.katalog, ny.repot = rot, rot / self.katalog.name, rot / self.repot.name
        ny._installera_hooken(ny.repot)
        return ny

    def grenen(self, ref: str, github: Data) -> str:
        if github["event_name"] == "push":
            return "main"
        return PR_ENS_GREN if ref else MERGE_COMMITEN

    def andrade_filer(self) -> tuple[str, ...]:
        svar = git(self._arbetet(), "diff", "--name-only", "--no-renames", "main...HEAD")
        return tuple(svar.splitlines())

    # --- Commits ---

    def _spara(self, *flaggor: str) -> None:
        git(self._arbetet(), "add", "-A")
        git(self._arbetet(), "commit", "-q", "-m", "en ändring", *flaggor)

    def andra(self, *filer: str) -> None:
        """En commit som ändrar eller lägger till filerna."""
        for fil in filer:
            _lagg_till_en_rad(self._arbetet() / fil)
        self._spara()

    def ta_bort(self, fil: str) -> None:
        (self._arbetet() / fil).unlink()
        self._spara()

    def flytta(self, fran: str, till: str) -> None:
        malet = self._arbetet() / till
        malet.parent.mkdir(parents=True, exist_ok=True)
        (self._arbetet() / fran).rename(malet)
        self._spara()

    def skriv_om_grenen(self) -> None:
        """PR:ens alla commits blir en ny, med samma filer."""
        git(self._arbetet(), "reset", "-q", "--soft", "main")
        self._spara()

    def main_gar_vidare(self, *filer: str) -> str:
        """En commit på `main` som ändrar filerna."""
        git(self._arbetet(), "switch", "-q", "main")
        self.andra(*filer)
        commiten = self._commiten("main")
        git(self._arbetet(), "switch", "-q", PR_ENS_GREN)
        self._pusha("main")
        return commiten

    def ta_in_main(self) -> None:
        git(self._arbetet(), "merge", "-q", "--no-ff", "--no-edit", "main")

    def _commiten(self, gren: str) -> str:
        return git(self._arbetet(), "rev-parse", gren).strip()

    def _pusha(self, *grenar: str) -> None:
        git(self._arbetet(), "push", "-q", "--force", str(self.repot), *grenar)

    def _skapa_merge_commiten(self) -> None:
        git(self._arbetet(), "switch", "-q", "-C", MERGE_COMMITEN, "main")
        git(self._arbetet(), "merge", "-q", "--no-ff", "--no-edit", PR_ENS_GREN)
        git(self._arbetet(), "switch", "-q", PR_ENS_GREN)

    # --- Händelser ---

    def push(self, *filer: str, **pr_en: Any) -> Korningen:
        """En commit som ändrar filerna, och en push av den."""
        self.andra(*filer)
        return self.pusha(**pr_en)

    def pusha(self, *, action: str = "synchronize", **pr_en: Any) -> Korningen:
        """En push av commitarna på PR:ens gren."""
        self._skapa_merge_commiten()
        self._pusha(PR_ENS_GREN, MERGE_COMMITEN)
        return self._kor_ci(self._handelsen(action, **pr_en))

    def kor_om_den_senaste(self) -> Korningen:
        """*Re-run all jobs*: samma körning en gång till. Den ersätter det förra försöket."""
        varlden = latsad_github.las_varlden(self.katalog)
        korningens_id = str(varlden["korningar"].pop()["id"])
        latsad_github.skriv_varlden(self.katalog, varlden)
        artefakterna = self.katalog / latsad_github.ARTEFAKTERNA / korningens_id
        shutil.rmtree(artefakterna, ignore_errors=True)
        (self.katalog / "kommandon.txt").unlink()
        self._antal_korningar -= 1
        return self._kor_ci(replace(self._handelsen("synchronize"), forsok=2))

    def push_till_main(self, *filer: str) -> Korningen:
        commiten = self.main_gar_vidare(*filer)
        return self.kor_ci_pa_main(commiten)

    def kor_ci_pa_main(self, commiten: str = "main") -> Korningen:
        sha = self._commiten(commiten)
        return self._kor_ci(PushTillMain("", utkast=False, commit=sha))

    def markera_som_klar(self) -> None:
        self.skicka(self._handelsen("ready_for_review", utkast=False))

    def satt_etiketten(self) -> None:
        self.skicka(
            prhandelser.etiketten_satts(prhandelser.SKARMBILDER, self._handelsen("synchronize"))
        )

    def _handelsen(
        self, action: str, *, utkast: bool = True, etiketter: tuple[str, ...] = ()
    ) -> Handelse:
        commiten, bas = self._commiten(PR_ENS_GREN), self._commiten("main")
        return Handelse(action, utkast, etiketter, commit=commiten, bas=bas)

    def _kor_ci(self, handelse: Handelse) -> Korningen:
        tidigare = set(self.rot.glob("runner-*"))
        resultaten = self.skicka(handelse)["ci.yml"]
        jobben = prhandelser.jobben(prhandelser.CI)
        efter_namn = {jobben[j].get("name", j): resultat for j, resultat in resultaten.items()}
        korningens_id = str(latsad_github.las_varlden(self.katalog)["korningar"][-1]["id"])
        runnrarna = set(self.rot.glob("runner-*")) - tidigare
        return Korningen(
            id=korningens_id,
            commit=handelse.commit,
            kravda={namn: efter_namn.get(namn, "saknas") for namn in KRAVDA},
            kontrollerna=_kontrollerna_i(self._kommandona(korningens_id)),
            sammanfattningen="".join(_sammanfattningen(runner) for runner in runnrarna),
            matten_fran=self._matten_fran(korningens_id),
        )

    def _kommandona(self, korningens_id: str) -> list[str]:
        rader = (self.katalog / "kommandon.txt").read_text(encoding="utf-8").splitlines()
        borjan = f"{korningens_id} "
        return [rad.removeprefix(borjan) for rad in rader if rad.startswith(borjan)]

    def _matten_fran(self, korningens_id: str) -> str:
        """Körningen som måtten i körningens artefakt `matt` räknades i."""
        fil = latsad_github.artefaktens_katalog(self.katalog, korningens_id, "matt") / "matt.json"
        if not fil.is_file():
            return ""
        return str(json.loads(fil.read_text(encoding="utf-8"))["scenarier_med_test"])

    # --- Läget hos GitHub ---

    def _andra_korningen(self, korningen: Korningen, andringen: Callable[[Data], None]) -> None:
        def i_varlden(varlden: Data) -> None:
            (data,) = [k for k in varlden["korningar"] if str(k["id"]) == korningen.id]
            andringen(data)

        self._andra(i_varlden)

    def satt_laget(self, korningen: Korningen, laget: str, jobbet: str = KRAVDA[0]) -> None:
        """Det krävda jobbet är rött, avbrutet eller pågår, och därmed också körningen."""
        slutsats = {ROD: "failure", AVBRUTEN: "cancelled", PAGAR: None}[laget]

        def andringen(data: Data) -> None:
            (jobb,) = [j for j in data["jobs"] if j["name"] == jobbet]
            jobb.update(conclusion=slutsats, klar_efter=10**9 if laget == PAGAR else 0)
            data.update(conclusion=slutsats, pagar=laget == PAGAR)

        self._andra_korningen(korningen, andringen)

    def forstor_artefakten(self, korningen: Korningen, namn: str, hur: str) -> None:
        """Artefakten saknas, har gått ut eller går inte att hämta."""
        katalogen = latsad_github.artefaktens_katalog(self.katalog, korningen.id, namn)
        shutil.rmtree(katalogen, ignore_errors=True)
        utgangen = {"expired": True} if hur == UTGANGEN else {}

        def andringen(data: Data) -> None:
            kvar = [a for a in data["artifacts"] if hur != SAKNAS or a["name"] != namn]
            data["artifacts"] = [{**a, **(utgangen if a["name"] == namn else {})} for a in kvar]

        self._andra_korningen(korningen, andringen)

    def svaren_fran_github_uteblir(self) -> None:
        self._andra(lambda varlden: varlden.update(gh_fallerar=True))

    def end_to_end_fallerar(self) -> None:
        self._andra(lambda varlden: varlden.update(e2e_fallerar=True))

    def lat_fallera(self, kommandot: str) -> None:
        """Kommandon som börjar så fallerar. En tom text betyder att inget fallerar."""
        text = f"{kommandot}\n" if kommandot else ""
        (self.katalog / FALLERANDE).write_text(text, encoding="utf-8")

    def ge_beslutsjobbet(self, resultat: str) -> None:
        """Jobben som de krävda väntar på, utan att själva vara krävda, slutar så."""
        self.bestamda_resultat = dict.fromkeys(_besluten_som_kravda_vantar_pa(), resultat)

    # --- Kommentarerna ---

    def kommentaren_med_matten_lankar_till(self) -> set[str]:
        """Körningarna som kommentaren med måtten länkar till."""
        texterna = [text for text in self.kommentarerna() if "djpiggvar-matt" in text]
        assert len(texterna) <= 1, "kommentaren med måtten ska uppdateras, inte bli flera"
        return set(re.findall(r"/actions/runs/(\d+)", "".join(texterna)))

    def underlaget_kommer_fran(self) -> set[str]:
        """Körningarna som bevisen, bilderna och videorna i kommentarens underlag kommer från."""
        traff = re.search(r"Commit `(\w+)`", self.kommentaren())
        filerna = self.underlaget(traff.group(1)) if traff else {}
        return {
            text.removeprefix("e2e i körning ")
            for fil, text in filerna.items()
            if fil.startswith("efter/")
        }


def _besluten_som_kravda_vantar_pa() -> set[str]:
    jobben = prhandelser.jobben(prhandelser.CI)
    kravda = {namn for namn, jobb in jobben.items() if jobb.get("name") in KRAVDA}
    vantar_pa = {annat for namn in kravda for annat in underlagskorning.behover(jobben[namn])}
    assert vantar_pa - kravda, "inget jobb avgör vad de krävda jobben ska köra"
    return vantar_pa - kravda


def _sammanfattningen(runner: Path) -> str:
    return (runner / "runner" / "GITHUB_STEP_SUMMARY").read_text(encoding="utf-8")


@cache
def _forlagan(filen: str, utkast: bool) -> tuple[TemporaryDirectory[str], Pushar, Korningen]:
    katalog = TemporaryDirectory()
    pushar = Pushar(Path(katalog.name))
    return katalog, pushar, pushar.push(filen, utkast=utkast, action="opened")


def efter_den_forsta_pushen(
    rot: Path, filen: str = MALLEN, *, utkast: bool = True
) -> tuple[Pushar, Korningen]:
    """En PR där den första pushen ändrade filen och allt blev grönt. Körs en gång per läge."""
    _, pushar, korningen = _forlagan(filen, utkast)
    return pushar.kopian(rot), korningen
