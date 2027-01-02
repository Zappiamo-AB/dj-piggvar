"""Avgör om en push bara ändrar dokument sedan PR:ens senaste gröna commit (T466, research R66
punkt 3).

Den gröna commiten är den senaste commiten i PR:en där CI körde alla kontroller och de krävda
jobben blev gröna. Har bara dokument ändrats sedan den räcker det att köra kontrollerna för
dokument, `make check-dok`, utom när en senare körning av allt blev röd.

Jobbet `omfattning` i `.github/workflows/ci.yml` kör skriptet i en utcheckning av PR:ens
merge-commit med hela historiken. Där är `HEAD^1` `main` och `HEAD^2` PR:ens sista commit:

    GH_TOKEN=<token med actions: read> python3 scripts/dokumentpush.py >> "$GITHUB_OUTPUT"

Skriver raderna nedan när bara dokument har ändrats, och annars ingenting. Skälet skrivs alltid på
stderr, så att det syns i loggen. Är något osäkert skrivs ingenting, och då kör CI allt.

    korning=<id för CI-körningen av den gröna commiten>
    sammanfattning=<texten till jobbens sammanfattningar>
    underlaget-finns=<true om granskningsunderlaget redan är publicerat, annars false>
    underlag-att-spara=<true om körningen har underlaget kvar som artefakt, annars false>

Skriptet använder bara standardbiblioteket, så att arbetsflödet kan köra det före `uv sync`.
"""

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

TIDSGRANS_SEKUNDER = 60
PR_ENS_SISTA_COMMIT = "HEAD^2"
MAIN = "HEAD^1"
GRENEN_MED_BILDER = "origin/granskning"
UNDERLAGETS_ARTEFAKT = "granskning-efter"

# Namnen i ci.yml. Jobben är kontrollerna som grenskyddet kräver. Steget körs bara när allt körs,
# så en körning med bara kontrollerna för dokument räknas aldrig som grön här.
KRAVDA_JOBB = {
    "Lint, typkontroll, arkitektur och tester",
    "Bygge, sajttester och end-to-end",
    "Syntes av infrastrukturen",
    "Täckning, kravmatris och måtten i PR:en",
}
STEGET_NAR_ALLT_KORS = "Tester med grentäckning per testnivå"
# Det första steget i jobbet Syntes av infrastrukturen när allt körs. Det körs också när ett annat
# jobb fallerar tidigt, till exempel på ruff, så att testerna aldrig startar.
FORSTA_STEGET_NAR_ALLT_KORS = "Hämta koden"

Data = dict[str, Any]


class KorAlltError(Exception):
    """Allt ska köras. Texten är skälet."""


@dataclass(frozen=True)
class GronCommit:
    """Den gröna commiten, CI-körningen av den och PR:ens commits från den till den senaste."""

    commit: str
    korning: int
    commits_sedan: list[str]


def _kor(*kommando: str) -> str:
    svar = subprocess.run(
        kommando, check=True, capture_output=True, text=True, timeout=TIDSGRANS_SEKUNDER
    )
    return svar.stdout


def _las_fran_github(vagen: str) -> Data:
    svar: Data = json.loads(_kor("gh", "api", f"repos/{os.environ['GITHUB_REPOSITORY']}/{vagen}"))
    return svar


# --- Den gröna commiten -----------------------------------------------------------------


def pr_ens_commits() -> list[str]:
    """PR:ens commits, den senaste först. Listan slutar med den senaste merge-commiten, eftersom
    den gröna commiten inte får ligga före den."""
    historiken = _kor(
        "git", "rev-list", "--first-parent", "--parents", PR_ENS_SISTA_COMMIT, f"^{MAIN}"
    )
    commits = []
    for rad in historiken.splitlines():
        commit, *foraldrar = rad.split()
        commits.append(commit)
        if len(foraldrar) > 1:
            break
    return commits


def tidigare_korningar() -> dict[str, int]:
    """Id för den senaste CI-körningen av varje commit på PR:ens gren, utom den här körningen."""
    fraga = {"event": "pull_request", "branch": os.environ["GITHUB_HEAD_REF"], "per_page": "100"}
    svar = _las_fran_github(f"actions/workflows/ci.yml/runs?{urlencode(fraga)}")
    aldst_forst = sorted(svar["workflow_runs"], key=lambda korning: int(korning["id"]))
    return {
        korning["head_sha"]: korning["id"]
        for korning in aldst_forst
        if str(korning["id"]) != os.environ["GITHUB_RUN_ID"]
    }


@dataclass(frozen=True)
class Utfall:
    """Vad de krävda jobben och alla steg i en körning slutade med, till exempel `success`. Det som
    inte är klart har `None`."""

    kravda: dict[str, str | None]
    stegen: dict[str, str | None]

    def korde_allt_och_ar_gron(self) -> bool:
        alla_ar_grona = self.kravda == dict.fromkeys(KRAVDA_JOBB, "success")
        return alla_ar_grona and self.stegen.get(STEGET_NAR_ALLT_KORS) == "success"

    def korde_allt_och_ar_rod(self) -> bool:
        """Falskt för en körning som pågår eller avbröts."""
        slutsatserna = set(self.kravda.values())
        blev_klar = slutsatserna.isdisjoint({None, "cancelled"})
        blev_rod = not slutsatserna.isdisjoint({"failure", "timed_out"})
        return blev_klar and blev_rod and self._borjade_kora_allt()

    def _borjade_kora_allt(self) -> bool:
        return any(
            self.stegen.get(namn, "skipped") != "skipped"
            for namn in (STEGET_NAR_ALLT_KORS, FORSTA_STEGET_NAR_ALLT_KORS)
        )


def utfallet(korning: int) -> Utfall:
    jobben = _las_fran_github(f"actions/runs/{korning}/jobs?per_page=100")["jobs"]
    return Utfall(
        kravda={j["name"]: j["conclusion"] for j in jobben if j["name"] in KRAVDA_JOBB},
        stegen={s["name"]: s["conclusion"] for j in jobben for s in j.get("steps", [])},
    )


def ar_gron(commit: str, korning: int) -> bool:
    """Om allt kördes och var grönt. Kördes allt och blev rött ska allt köras igen."""
    utfall = utfallet(korning)
    if utfall.korde_allt_och_ar_rod():
        raise KorAlltError(f"Den senaste körningen av allt blev röd, för commiten {commit}.")
    return utfall.korde_allt_och_ar_gron()


def hitta_den_grona_commiten() -> GronCommit:
    commits = pr_ens_commits()
    korningar = tidigare_korningar()
    if not commits or commits[0] in korningar:
        raise KorAlltError("CI körs igen för samma commit.")
    for plats, commit in enumerate(commits):
        if commit in korningar and ar_gron(commit, korningar[commit]):
            return GronCommit(commit, korningar[commit], commits[: plats + 1])
    raise KorAlltError("PR:en har ingen tidigare commit där allt kördes och var grönt.")


# --- Det som har ändrats sedan den ------------------------------------------------------


def ar_dokument(fil: str) -> bool:
    """`.md`-filer i `specs/` och `docs/`, och `CLAUDE.md` i repots rot."""
    return fil == "CLAUDE.md" or (fil.startswith(("specs/", "docs/")) and fil.endswith(".md"))


def andrade_filer_sedan(commit: str) -> list[str]:
    """En flyttad fil räknas med både det gamla och det nya namnet."""
    svar = _kor("git", "diff", "--name-only", "--no-renames", "-z", commit, PR_ENS_SISTA_COMMIT)
    return [fil for fil in svar.split("\0") if fil]


def krav_pa_bara_dokument(filer: list[str]) -> None:
    if not filer:
        raise KorAlltError("Ingen fil har ändrats sedan den gröna commiten.")
    andra_filer = [fil for fil in filer if not ar_dokument(fil)]
    if andra_filer:
        raise KorAlltError(f"{andra_filer[0]!r} har ändrats och är inte ett dokument.")


# --- Granskningsunderlaget --------------------------------------------------------------


def underlaget_finns(gron: GronCommit) -> bool:
    """Om bilderna är publicerade för den gröna commiten eller en senare. `underlag.yml` lägger dem
    i katalogen `pr-<nummer>/<commitens 7 första tecken>`."""
    katalogen = f"pr-{os.environ['PR']}/"
    try:
        publicerade = _kor("git", "ls-tree", "--name-only", GRENEN_MED_BILDER, katalogen)
    except subprocess.CalledProcessError:
        return False  # grenen finns inte förrän det första underlaget har publicerats
    return any(f"{katalogen}{c[:7]}" in publicerade.splitlines() for c in gron.commits_sedan)


def underlaget_gar_att_spara_om(korning: int) -> bool:
    """Om körningen har underlaget som artefakt. Det saknas när PR:en inte kan ändra sajten, och
    `expired` är sant när det är äldre än 14 dagar."""
    svar = _las_fran_github(f"actions/runs/{korning}/artifacts?per_page=100")
    return any(a["name"] == UNDERLAGETS_ARTEFAKT and not a["expired"] for a in svar["artifacts"])


# --- Svaret -----------------------------------------------------------------------------


def _ja_eller_nej(svar: bool) -> str:
    return "true" if svar else "false"


def svaret() -> list[str]:
    if os.environ.get("GITHUB_RUN_ATTEMPT", "1") != "1":
        raise KorAlltError("Någon har startat om körningen.")
    gron = hitta_den_grona_commiten()
    krav_pa_bara_dokument(andrade_filer_sedan(gron.commit))
    lanken = (
        f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}"
        f"/actions/runs/{gron.korning}"
    )
    return [
        f"korning={gron.korning}",
        f"sammanfattning=Bara dokument har ändrats sedan commiten {gron.commit}, där alla "
        f"kontroller kördes och var gröna ({lanken}). Resultatet bygger på den.",
        f"underlaget-finns={_ja_eller_nej(underlaget_finns(gron))}",
        f"underlag-att-spara={_ja_eller_nej(underlaget_gar_att_spara_om(gron.korning))}",
    ]


def main() -> None:
    try:
        rader = svaret()
    except KorAlltError as skalet:
        print(f"Allt körs. {skalet}", file=sys.stderr)
    except (subprocess.SubprocessError, ValueError, KeyError) as felet:
        print(f"Allt körs, eftersom jämförelsen misslyckades: {felet!r}", file=sys.stderr)
    else:
        print("\n".join(rader))
        print(rader[1], file=sys.stderr)


if __name__ == "__main__":
    main()
