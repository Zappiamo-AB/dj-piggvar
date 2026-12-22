"""Kontrollen av historiken på `main` (T333, research R53 punkt 5 och 6).

Deploy keys släpps förbi rulesetet med kravet på PR, eftersom *Bocka av* pushar till `main`
med en deploy key. En commit på `main` som inte är mergen av en PR får därför bara ändra de
filer som *Bocka av* skriver: `specs/*/tasks.md` och `docs/matt/historik.json`. Kontrollen
körs efter varje push till `main` och på schema, eftersom en commit med `[skip ci]` inte
startar några körningar vid push. Den har bara läsrätt: den upptäcker, men hindrar inte.

En commit räknas som mergen av en PR bara när API:et visar en PR mot `main` som är mergad
(`merged_at` satt), har commiten som `merge_commit_sha` och inte har den som sin egen senaste
commit (`head.sha`), och GitHub har skapat och signerat commiten vid en merge i webben:
verifierad, med `web-flow` som committer. En commit som redigerats i webben i en fork och
pushats direkt är också signerad av `web-flow`, men är då PR:ens egen commit (agentgranskningen
av PR #172).
Filerna räknas mot första föräldern, så en mergecommit kommer inte förbi (förgranskningen av
PR #172).
"""

import json
import os
import runpy
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import kontrollera_main as skript

ROT = Path(__file__).resolve().parents[2]
ARBETSFLODET = ROT / ".github" / "workflows" / "kontrollera-main.yml"
SKRIPTET = ROT / "scripts" / "kontrollera_main.py"
REPO = "exempel/repo"
GAMMALT_DATUM = "2001-01-01T12:00:00+00:00"

# En låtsad `gh`. Frågan om commitens PR:er (`repos/<ägare>/<repo>/commits/<sha>/pulls`)
# besvaras med filen `<sha>.json` i katalogen SVARSKATALOG, eller med en tom lista. Frågan om
# commiten (`repos/<ägare>/<repo>/commits/<sha>`) besvaras med filen `<sha>.commit.json`,
# eller med en overifierad commit utan committer på GitHub. Inget anrop går mot nätet.
LATSAD_GH = """#!/bin/sh
sha=$(echo "$2" | cut -d/ -f5)
case "$2" in
  */pulls) fil="$SVARSKATALOG/$sha.json"; standard='[]' ;;
  *) fil="$SVARSKATALOG/$sha.commit.json"
     standard='{"commit": {"verification": {"verified": false}}, "committer": null}' ;;
esac
if [ -f "$fil" ]; then cat "$fil"; else echo "$standard"; fi
"""
WEB_FLOW = "web-flow"
MERGAD = "2026-12-22T12:00:00Z"
EN_ANNAN_SHA = "0" * 40
EN_GRENS_SHA = "1" * 40


@dataclass(frozen=True)
class Commiten:
    """Vad API:et säger om commiten: om den är verifierad och vem som är committer."""

    verifierad: bool
    committer: str | None


@dataclass(frozen=True)
class Pr:
    """Vad API:et säger om en PR som commiten hör till. Förvalet är en PR mergad till `main`."""

    merge_commit_sha: str
    head_sha: str = EN_GRENS_SHA
    merged_at: str | None = MERGAD
    bas: str = "main"


# --- Skriptet ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "filer",
    [
        ["specs/001-webbplats-pris-bokning/tasks.md"],
        ["docs/matt/historik.json"],
        ["specs/001-webbplats-pris-bokning/tasks.md", "specs/002-arbetssatt/tasks.md"],
        ["specs/002-arbetssatt/tasks.md", "docs/matt/historik.json"],
    ],
)
def test_en_commit_med_bara_bocka_avs_filer_ar_tillaten(filer: list[str]) -> None:
    assert skript.otillatna_filer(filer, ar_pr_merge=False) == []


def test_en_otillaten_fil_utanfor_en_pr_raknas_upp() -> None:
    filer = ["specs/001-webbplats-pris-bokning/tasks.md", "src/djpiggvar/__init__.py"]

    assert skript.otillatna_filer(filer, ar_pr_merge=False) == ["src/djpiggvar/__init__.py"]


@pytest.mark.parametrize(
    "fil",
    [
        "specs/001-webbplats-pris-bokning/spec.md",
        "docs/matt/annat.json",
        "tasks.md",
        ".github/workflows/kontrollera-main.yml",
        "scripts/kontrollera_main.py",
    ],
)
def test_varje_annan_fil_ar_otillaten_utanfor_en_pr(fil: str) -> None:
    assert skript.otillatna_filer([fil], ar_pr_merge=False) == [fil]


def test_alla_otillatna_filer_raknas_upp() -> None:
    filer = ["infra/app.py", "docs/matt/historik.json", "config/prisregler.toml"]

    resultat = skript.otillatna_filer(filer, ar_pr_merge=False)

    assert sorted(resultat) == ["config/prisregler.toml", "infra/app.py"]


def test_mergen_av_en_pr_far_andra_vilka_filer_som_helst() -> None:
    filer = ["src/djpiggvar/__init__.py", ".github/workflows/ci.yml", "infra/app.py"]

    assert skript.otillatna_filer(filer, ar_pr_merge=True) == []


# --- Körningen, mot ett tillfälligt git-repo och en låtsad gh ---------------------------


@pytest.fixture
def svarskatalog(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Katalogen med den låtsade `gh`:s svar. `gh` på PATH byts mot LATSAD_GH."""
    bin_katalog = tmp_path / "bin"
    katalog = tmp_path / "svar"
    bin_katalog.mkdir()
    katalog.mkdir()
    gh = bin_katalog / "gh"
    gh.write_text(LATSAD_GH, encoding="utf-8")
    gh.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_katalog}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("SVARSKATALOG", str(katalog))
    return katalog


@pytest.fixture
def repot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, svarskatalog: Path) -> Path:
    """Ett tomt git-repo med grenen `main`, som arbetskatalog."""
    katalog = tmp_path / "repo"
    katalog.mkdir()
    monkeypatch.setenv("GITHUB_REPOSITORY", REPO)
    monkeypatch.chdir(katalog)
    _git("init", "-q", "-b", "main")
    return katalog


def _git(*argument: str, datum: str = "") -> str:
    installningar = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
    installningar += ["-c", "commit.gpgsign=false"]
    miljo = dict(os.environ)
    if datum:
        miljo |= {"GIT_AUTHOR_DATE": datum, "GIT_COMMITTER_DATE": datum}
    kommando = ["git", *installningar, *argument]
    return subprocess.run(kommando, check=True, capture_output=True, text=True, env=miljo).stdout


def _skriv(fil: str) -> None:
    sokvag = Path(fil)
    sokvag.parent.mkdir(parents=True, exist_ok=True)
    with sokvag.open("a", encoding="utf-8") as utdata:
        utdata.write("en rad till\n")


def _commit(*filer: str, datum: str = "") -> str:
    """En commit som ändrar filerna. Returnerar commitens sha."""
    for fil in filer:
        _skriv(fil)
    _git("add", *filer)
    _git("commit", "-q", "-m", "commit", datum=datum)
    return _git("rev-parse", "HEAD").strip()


def _svara_med_pr(svarskatalog: Path, sha: str, pr: Pr) -> None:
    """Låt API:et säga att commiten hör till PR:en."""
    svar = [
        {
            "number": 1,
            "merge_commit_sha": pr.merge_commit_sha,
            "merged_at": pr.merged_at,
            "base": {"ref": pr.bas},
            "head": {"sha": pr.head_sha},
        }
    ]
    (svarskatalog / f"{sha}.json").write_text(json.dumps(svar), encoding="utf-8")


def _svara_med_commit(
    svarskatalog: Path, sha: str, *, verifierad: bool, committer: str | None
) -> None:
    """Låt API:et säga om commiten är verifierad och vem som är committer på GitHub."""
    svar = {
        "sha": sha,
        "commit": {"verification": {"verified": verifierad}},
        "committer": {"login": committer} if committer else None,
    }
    (svarskatalog / f"{sha}.commit.json").write_text(json.dumps(svar), encoding="utf-8")


def _svara_med_merge_i_webben(svarskatalog: Path, sha: str) -> None:
    """Låt API:et säga att commiten är mergen av en PR, skapad av GitHub i webben."""
    _svara_med_pr(svarskatalog, sha, Pr(merge_commit_sha=sha))
    _svara_med_commit(svarskatalog, sha, verifierad=True, committer=WEB_FLOW)


def _mergecommit(gren: str, *filer: str) -> str:
    """En mergecommit på `main` med två föräldrar, av grenen med en commit som ändrar filerna."""
    _git("checkout", "-q", "-b", gren)
    _commit(*filer)
    _git("checkout", "-q", "main")
    _commit("docs/matt/historik.json")
    _git("merge", "-q", "--no-ff", "-m", "merge", gren)
    return _git("rev-parse", "HEAD").strip()


def _raden_for(sha: str, utskrift: str) -> str:
    """Raden i utskriften som börjar med commitens sha, eller en tom rad."""
    rader = [rad for rad in utskrift.splitlines() if rad.startswith(sha)]
    return rader[0] if rader else ""


def test_commitarna_ar_de_pa_main_nyast_forst(repot: Path) -> None:
    forsta = _commit("docs/matt/historik.json")
    andra = _commit("specs/001-webbplats-pris-bokning/tasks.md")
    _git("checkout", "-q", "-b", "annan")
    _commit("src/annan.py")
    _git("checkout", "-q", "main")

    assert skript._commitarna() == [andra, forsta]


def test_filerna_ar_de_som_commiten_andrar(repot: Path) -> None:
    _commit("docs/matt/historik.json")
    sha = _commit("infra/app.py", "specs/002-arbetssatt/tasks.md")

    assert sorted(skript._filerna(sha)) == ["infra/app.py", "specs/002-arbetssatt/tasks.md"]


def test_filerna_i_den_forsta_commiten_raknas_med(repot: Path) -> None:
    sha = _commit("src/djpiggvar/__init__.py")

    assert skript._filerna(sha) == ["src/djpiggvar/__init__.py"]


def test_filerna_i_en_mergecommit_raknas_mot_forsta_foraldern(repot: Path) -> None:
    _commit("specs/002-arbetssatt/tasks.md")
    sha = _mergecommit("gren", "infra/app.py")

    assert skript._filerna(sha) == ["infra/app.py"]


def test_main_utan_fynd_ger_kod_0(repot: Path) -> None:
    _commit("docs/matt/historik.json")
    _commit("specs/001-webbplats-pris-bokning/tasks.md")

    assert skript.main() == 0


def test_main_med_fynd_ger_felkod_1_med_sha_och_filerna(
    repot: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tillaten = _commit("docs/matt/historik.json")
    otillaten = _commit("infra/app.py", "src/djpiggvar/__init__.py")

    kod = skript.main()

    utskrift = capsys.readouterr().out
    assert kod == 1
    assert otillaten in utskrift
    assert "infra/app.py" in utskrift
    assert "src/djpiggvar/__init__.py" in utskrift
    assert tillaten not in utskrift


def test_en_mergecommit_som_andrar_en_otillaten_fil_ger_felkod_1_med_sha_och_filen(
    repot: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _commit("specs/002-arbetssatt/tasks.md")
    sha = _mergecommit("gren", "infra/app.py")

    kod = skript.main()

    assert kod == 1
    assert "infra/app.py" in _raden_for(sha, capsys.readouterr().out)


def test_mergen_av_en_pr_i_webben_ger_inga_fynd(repot: Path, svarskatalog: Path) -> None:
    sha = _commit("infra/app.py")
    _svara_med_merge_i_webben(svarskatalog, sha)

    assert skript.main() == 0


@pytest.mark.parametrize(
    "commiten",
    [
        Commiten(verifierad=False, committer=WEB_FLOW),
        Commiten(verifierad=True, committer="dj-piggvar-agent[bot]"),
        Commiten(verifierad=True, committer=None),
    ],
    ids=["overifierad", "annan-committer", "ingen-committer"],
)
def test_en_pr_merge_som_inte_skapades_av_github_i_webben_raknas_inte(
    repot: Path, svarskatalog: Path, capsys: pytest.CaptureFixture[str], commiten: Commiten
) -> None:
    """GitHub kan räkna en PR som mergad när dess commit pushas direkt till `main`."""
    sha = _commit("infra/app.py")
    _svara_med_pr(svarskatalog, sha, Pr(merge_commit_sha=sha))
    _svara_med_commit(
        svarskatalog, sha, verifierad=commiten.verifierad, committer=commiten.committer
    )

    assert skript.main() == 1
    assert "infra/app.py" in _raden_for(sha, capsys.readouterr().out)


def test_en_pr_med_en_annan_merge_commit_sha_raknas_inte(
    repot: Path, svarskatalog: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sha = _commit("infra/app.py")
    _svara_med_pr(svarskatalog, sha, Pr(merge_commit_sha=EN_ANNAN_SHA))
    _svara_med_commit(svarskatalog, sha, verifierad=True, committer=WEB_FLOW)

    assert skript.main() == 1
    assert sha in capsys.readouterr().out


def _pr_som_inte_ar_mergen(sha: str, fall: str) -> Pr:
    """En PR som har commiten som `merge_commit_sha` men ändå inte är mergen av den."""
    fallen = {
        "egen-commit-fran-en-fork": Pr(merge_commit_sha=sha, head_sha=sha),
        "inte-mergad": Pr(merge_commit_sha=sha, merged_at=None),
        "annan-basgren": Pr(merge_commit_sha=sha, bas="annan"),
    }
    return fallen[fall]


@pytest.mark.parametrize("fall", ["egen-commit-fran-en-fork", "inte-mergad", "annan-basgren"])
def test_en_pr_som_inte_ar_mergad_till_main_med_en_ny_commit_raknas_inte(
    repot: Path, svarskatalog: Path, capsys: pytest.CaptureFixture[str], fall: str
) -> None:
    """Också en commit som redigerats i webben i en fork är verifierad med `web-flow`.

    Pushas den direkt till `main` är den PR:ens egen senaste commit (`head.sha`), och ingen
    merge (research R53 punkt 6, agentgranskningen av PR #172)."""
    sha = _commit("infra/app.py")
    _svara_med_pr(svarskatalog, sha, _pr_som_inte_ar_mergen(sha, fall))
    _svara_med_commit(svarskatalog, sha, verifierad=True, committer=WEB_FLOW)

    assert skript.main() == 1
    assert "infra/app.py" in _raden_for(sha, capsys.readouterr().out)


def test_en_bakdaterad_commit_senast_pa_main_kontrolleras(
    repot: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Commitens datum sätts av den som skriver commiten, så det får inte avgöra urvalet."""
    _commit("docs/matt/historik.json")
    bakdaterad = _commit("infra/app.py", datum=GAMMALT_DATUM)

    assert skript.main() == 1
    assert bakdaterad in capsys.readouterr().out


def test_skriptet_avslutas_med_felkoden_fran_main(repot: Path) -> None:
    _commit("infra/app.py")

    with pytest.raises(SystemExit) as avslut:
        runpy.run_path(str(SKRIPTET), run_name="__main__")

    assert avslut.value.code == 1


# --- Arbetsflödet -----------------------------------------------------------------------


def _flodet() -> dict[Any, Any]:
    flodet: dict[Any, Any] = yaml.safe_load(ARBETSFLODET.read_text(encoding="utf-8"))
    return flodet


def _utlosarna() -> dict[str, Any]:
    """Blocket `on:`. PyYAML läser nyckeln `on` som True."""
    flodet = _flodet()
    utlosarna: dict[str, Any] = flodet.get("on", flodet.get(True))
    return utlosarna


def _ratterna(jobb: dict[str, Any]) -> Any:
    return jobb.get("permissions", _flodet().get("permissions"))


def _jobben() -> list[dict[str, Any]]:
    return list(_flodet()["jobs"].values())


def _kommandona() -> str:
    return "\n".join(str(steg.get("run", "")) for jobb in _jobben() for steg in jobb["steps"])


def test_arbetsflodet_kors_efter_push_till_main() -> None:
    assert _utlosarna()["push"]["branches"] == ["main"]


def test_arbetsflodet_kors_pa_schema() -> None:
    schemat = _utlosarna()["schedule"]

    assert schemat
    assert all(rad.get("cron") for rad in schemat), schemat


def test_arbetsflodet_har_bara_lasratt() -> None:
    for jobb in _jobben():
        ratter = _ratterna(jobb)

        assert ratter is not None, "rätterna ska stå i arbetsflödet, inte vara GitHubs standard"
        assert ratter == "read-all" or set(ratter.values()) <= {"read", "none"}, ratter


def test_arbetsflodet_kor_skriptet() -> None:
    assert "scripts/kontrollera_main.py" in _kommandona()
