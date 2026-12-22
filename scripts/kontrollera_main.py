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

Om en commit är mergen av en PR avgör GitHubs API: commiten räknas som en merge när en PR som
den hör till har den som `merge_commit_sha`. Skriptet behöver bara läsrätt (`GH_TOKEN` och
`GITHUB_REPOSITORY`), och använder bara standardbiblioteket:

    python3 scripts/kontrollera_main.py

Det upptäcker en otillåten commit men hindrar den inte.
"""

import fnmatch
import json
import os
import subprocess
import sys

ANTAL = 100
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
    utdata = _kor("git", "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", sha)
    return utdata.splitlines()


def _ar_pr_merge(sha: str, repo: str) -> bool:
    svar = _kor("gh", "api", f"repos/{repo}/commits/{sha}/pulls")
    return any(pr.get("merge_commit_sha") == sha for pr in json.loads(svar))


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
