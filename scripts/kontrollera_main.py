"""Kontrollen av historiken på `main` (T333, research R53 punkt 6).

Rulesetet med kravet på PR släpper förbi deploy keys, eftersom *Bocka av* pushar till `main`
med en deploy key. En commit på `main` som inte är mergen av en PR får därför bara ändra de
filer som *Bocka av* skriver: `specs/*/tasks.md` och `docs/matt/historik.json`.

`.github/workflows/kontrollera-main.yml` kör skriptet efter varje push till `main` och en gång
per dygn. Skriptet går igenom de senaste `ANTAL` commitarna på `main`. En push med `[skip ci]`
startar ingen körning, så den kontrolleras av nästa körning på schema. Urvalet görs på antal
och inte på datum, eftersom commitens datum sätts av den som skriver commiten och kan
bakdateras. En merge ger en commit för PR:en och en för *Bocka av*, så 100 commits täcker med
marginal allt som hamnar på `main` mellan två körningar på schema, också när en körning uteblir.
Det är enklare än att spara var förra körningen slutade. En otillåten commit ger alltså röda
körningar tills 100 nya commits har lagts ovanpå den.

Filerna räknas mot commitens första förälder, och i rotcommiten mot ett tomt träd. En
mergecommit kommer alltså inte förbi med de ändringar den tar in från en annan gren
(förgranskningen av PR #172).

Om en commit är mergen av en PR avgör GitHubs API. Commiten räknas som en merge bara när två
saker gäller:

- En PR i svaret från `repos/{repo}/commits/{sha}/pulls` är mergad (`merged_at` är satt), mot
  `main` (`base.ref`), med commiten som `merge_commit_sha`, och har inte commiten som sin egen
  senaste commit (`head.sha`). En merge i webben skapar alltid en ny commit, medan GitHub kan
  räkna en PR som mergad när dess egen commit pushas direkt till `main`.
- Commiten är verifierad (`commit.verification.verified`) med `web-flow` som committer, så
  GitHub har skapat den. Signaturen visar bara att GitHub skapade commiten, inte hur den kom
  till `main`: en commit som redigerats i webben i en fork och pushats direkt är också
  signerad, men är då PR:ens egen commit, och det fångar villkoret på `head.sha`
  (agentgranskningen av PR #172).

Skriptet behöver bara läsrätt (`GH_TOKEN` och `GITHUB_REPOSITORY`),
och använder bara standardbiblioteket:

    python3 scripts/kontrollera_main.py

Det upptäcker en otillåten commit men hindrar den inte.
"""

import fnmatch
import json
import os
import subprocess
import sys
from typing import Any

ANTAL = 100
WEB_FLOW = "web-flow"
TILLATNA_UTAN_PR = ("specs/*/tasks.md", "docs/matt/historik.json")


def _ar_tillaten_utan_pr(fil: str) -> bool:
    """Om *Bocka av* skriver filen. `*` i mönstret matchar inte `/`."""
    delar = fil.split("/")
    return any(
        len(delar) == len(monster.split("/")) and fnmatch.fnmatchcase(fil, monster)
        for monster in TILLATNA_UTAN_PR
    )


def otillatna_filer(filer: list[str], *, ar_pr_merge: bool) -> list[str]:
    """Filerna som commiten inte fick ändra. Mergen av en PR får ändra vilka filer som helst."""
    if ar_pr_merge:
        return []
    return [fil for fil in filer if not _ar_tillaten_utan_pr(fil)]


def _kor(*kommando: str) -> str:
    return subprocess.run(kommando, check=True, capture_output=True, text=True).stdout


def _commitarna() -> list[str]:
    """De senaste `ANTAL` commitarna på `main`, nyast först."""
    utdata = _kor("git", "log", "-n", str(ANTAL), "--format=%H", "main")
    return utdata.split()


def _filerna(sha: str) -> list[str]:
    """Filerna som commiten ändrar mot sin första förälder."""
    utdata = _kor(
        "git",
        "diff-tree",
        "--no-commit-id",
        "--name-only",
        "-r",
        "--root",
        "--diff-merges=first-parent",
        sha,
    )
    return utdata.splitlines()


def _api(sokvag: str) -> Any:
    return json.loads(_kor("gh", "api", sokvag))


def _ar_mergen_till_main(pr: dict[str, Any], sha: str) -> bool:
    """Om PR:en är mergad till `main` med commiten som en ny commit."""
    ar_mergad = pr.get("merged_at") is not None
    mot_main = pr.get("base", {}).get("ref") == "main"
    ny_commit = pr.get("head", {}).get("sha") != sha
    return ar_mergad and mot_main and ny_commit and pr.get("merge_commit_sha") == sha


def _har_pr_med_merge_commit(sha: str, repo: str) -> bool:
    return any(_ar_mergen_till_main(pr, sha) for pr in _api(f"repos/{repo}/commits/{sha}/pulls"))


def _skapad_av_github_i_webben(sha: str, repo: str) -> bool:
    """Om GitHub har skapat och signerat commiten vid en merge i webben."""
    commiten = _api(f"repos/{repo}/commits/{sha}")
    verifierad = commiten["commit"]["verification"]["verified"] is True
    committer = commiten.get("committer") or {}
    return verifierad and committer.get("login") == WEB_FLOW


def _ar_pr_merge(sha: str, repo: str) -> bool:
    return _har_pr_med_merge_commit(sha, repo) and _skapad_av_github_i_webben(sha, repo)


def main() -> int:
    repo = os.environ["GITHUB_REPOSITORY"]
    fynd = 0
    for sha in _commitarna():
        otillatna = otillatna_filer(_filerna(sha), ar_pr_merge=_ar_pr_merge(sha, repo))
        if otillatna:
            fynd += 1
            print(f"{sha} är inte mergen av en PR och ändrar: {', '.join(otillatna)}")
    if fynd:
        print(f"{fynd} commits på main ändrar filer som bara en PR får ändra.")
        return 1
    print(f"De senaste {ANTAL} commitarna på main ändrar bara tillåtna filer.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
