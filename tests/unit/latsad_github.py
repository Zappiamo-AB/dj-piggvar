"""Låtsade `gh` och `uv` för granskningsunderlaget (T465).

`underlagskorning.py` kör jobben i `ci.yml`, `granskning.yml` och `underlag.yml` med de här
kommandona först i `PATH`. Läget hos GitHub står i filen `VARLDEN`: PR:en, kommentarerna och
körningarna av CI med jobb och artefakter. Det som händer skrivs i filen `HANDELSERNA`, en rad per
händelse.

- `sleep` tar ingen tid, men räknas. Ett jobb i CI som pågår blir klart efter ett antal `sleep`,
  så ett jobb som väntar på CI blir klart, och ett som inte väntar ser att CI pågår.
- `uv run pytest tests/e2e` lämnar ett underlag i `GRANSKNING_KATALOG`, där varje fil säger vilken
  körning den kommer från.
- `scripts/granskning.py` byts mot en kopiering, så att testet ser vilka filer som publiceras.
  Skriptet har egna tester i `test_granskning.py`.
- `scripts/matt_insamling.py` byts mot mått där varje tal är körningens id, så att testet ser
  vilken körning måtten kommer från.
- Kommandona som läser körningar och artefakter kräver en token från ett jobb med `actions: read`,
  i `GH_TOKEN` eller `GITHUB_TOKEN`.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, unquote, urlsplit

VARLDENS_KATALOG = "LATSAD_VARLD"
VARLDEN = "varlden.json"
HANDELSERNA = "handelser.txt"
VILORNA = "vilor.txt"
ARTEFAKTERNA = "artefakter"
E2E_KATALOGEN = "tests/e2e"
SKARMBILDSTESTET = "tests/e2e/test_granskning.py"
GITHUB_ACTIONS = "github-actions[bot]"
UNDERLAGETS_MARKOR = "<!-- visuell-granskning -->"
MATTEN = (
    "tackning",
    "tackning_typescript",
    "scenarier_med_test",
    "luckor",
    "avvikelser",
    "cykler",
    "beroenden",
    "par",
    "dubbletter",
)
TOKEN = "jobbets-token"
TOKEN_SOM_LASER_KORNINGAR = f"{TOKEN}-actions"

Data = dict[str, Any]


def _katalogen() -> Path:
    return Path(os.environ[VARLDENS_KATALOG])


def las_varlden(katalog: Path) -> Data:
    varlden: Data = json.loads((katalog / VARLDEN).read_text(encoding="utf-8"))
    return varlden


def skriv_varlden(katalog: Path, varlden: Data) -> None:
    (katalog / VARLDEN).write_text(json.dumps(varlden), encoding="utf-8")


def vilorna(katalog: Path) -> int:
    """Antalet `sleep` hittills."""
    fil = katalog / VILORNA
    return len(fil.read_text(encoding="utf-8")) if fil.is_file() else 0


def notera(katalog: Path, handelse: str) -> None:
    with (katalog / HANDELSERNA).open("a", encoding="utf-8") as fil:
        fil.write(f"{handelse}\n")


def token_med(ratterna: Data | str) -> str:
    """Jobbets token. Den säger om jobbet har `actions: read`."""
    if isinstance(ratterna, str):
        return TOKEN_SOM_LASER_KORNINGAR
    return TOKEN_SOM_LASER_KORNINGAR if "actions" in ratterna else TOKEN


def far_lasa_korningar(token: str) -> bool:
    return token == TOKEN_SOM_LASER_KORNINGAR


# --- Körningarna av CI, så som de ser ut just nu ----------------------------------------


def _jobbet_nu(jobb: Data, vilor: int) -> Data:
    if vilor >= jobb["klar_efter"]:
        return {**jobb, "status": "completed"}
    return {**jobb, "status": "in_progress", "conclusion": None}


def korningen_nu(korning: Data, vilor: int) -> Data:
    """Körningen med jobben och artefakterna som finns efter så många `sleep`."""
    jobben = [_jobbet_nu(jobb, vilor) for jobb in korning["jobs"]]
    jobben_ar_klara = all(jobb["status"] == "completed" for jobb in jobben)
    klar = jobben_ar_klara and not korning.get("pagar")
    artefakter = [a for a in korning["artifacts"] if vilor >= a["klar_efter"]]
    return {
        **korning,
        "jobs": jobben,
        "artifacts": artefakter,
        "status": "completed" if klar else "in_progress",
        "conclusion": korning["conclusion"] if klar else None,
    }


def _korningarna() -> list[Data]:
    """Den senaste först, som GitHub svarar."""
    vilor = vilorna(_katalogen())
    korningar = las_varlden(_katalogen())["korningar"]
    return [korningen_nu(korning, vilor) for korning in reversed(korningar)]


def _korningen(korningens_id: str) -> Data:
    return next(k for k in _korningarna() if str(k["id"]) == korningens_id)


def _ar_arbetsflodet(korning: Data, namn: str) -> bool:
    """Arbetsflödet anges med filen, som `ci.yml`, eller med namnet, som `CI`."""
    return namn in ("", korning["name"]) or korning["path"].endswith(f"/{namn}")


def _har_status(korning: Data, status: str) -> bool:
    return status in ("", korning["status"], korning["conclusion"])


def _sokta_korningar(fraga: dict[str, str]) -> list[Data]:
    return [
        k
        for k in _korningarna()
        if fraga.get("head_sha", k["head_sha"]) == k["head_sha"]
        and fraga.get("event", k["event"]) == k["event"]
        and fraga.get("branch", k["head_branch"]) == k["head_branch"]
        and _har_status(k, fraga.get("status", ""))
        and _ar_arbetsflodet(k, fraga.get("workflow", ""))
    ]


def _sokta_artefakter(korningar: list[Data], namn: str) -> Data:
    artefakter = [
        {"expired": False, **a, "workflow_run": {"id": k["id"], "head_sha": k["head_sha"]}}
        for k in korningar
        for a in k["artifacts"]
        if namn in ("", a["name"])
    ]
    return {"total_count": len(artefakter), "artifacts": artefakter}


# --- `gh api` ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Anrop:
    """Ett anrop till `gh`: orden utan flagga, och flaggornas värden."""

    ord: list[str]
    flaggor: dict[str, str]
    falt: dict[str, str]

    def flagga(self, *namnen: str) -> str:
        return next((self.flaggor[namn] for namn in namnen if namn in self.flaggor), "")


UTAN_VARDE = {"--paginate", "--silent", "--exit-status", "--slurp", "--include", "-i", "--compact"}
FALTFLAGGOR = {"-f", "-F", "--field", "--raw-field"}


def tolka(argument: list[str]) -> Anrop:
    anropet = Anrop([], {}, {})
    kvar = [del_ for ord_ in argument for del_ in _dela_flaggan(ord_)]
    while kvar:
        _ta_nasta(kvar, anropet)
    return anropet


def _dela_flaggan(ord_: str) -> list[str]:
    """`--jq=.id` är samma sak som `--jq .id`."""
    return ord_.split("=", 1) if re.match(r"--[\w-]+=", ord_) else [ord_]


def _ta_nasta(kvar: list[str], anropet: Anrop) -> None:
    ord_ = kvar.pop(0)
    if not ord_.startswith("-"):
        anropet.ord.append(ord_)
    elif ord_ in UTAN_VARDE:
        anropet.flaggor[ord_] = "true"
    elif ord_ in FALTFLAGGOR:
        namn, _, varde = kvar.pop(0).partition("=")
        anropet.falt[namn] = varde
    else:
        anropet.flaggor[ord_] = kvar.pop(0)


def _pr_en() -> Data:
    pr: Data = las_varlden(_katalogen())["pr"]
    return pr


def _kommentarerna() -> list[Data]:
    kommentarer: list[Data] = las_varlden(_katalogen())["kommentarer"]
    return kommentarer


def _svar_om_pr_en(_id: str, _fraga: dict[str, str]) -> Any:
    return _pr_en()


def _svar_om_kommentarerna(_id: str, _fraga: dict[str, str]) -> Any:
    return _kommentarerna()


def _svar_om_etiketterna(_id: str, _fraga: dict[str, str]) -> Any:
    return _pr_en()["labels"]


def _svar_om_korningarna(arbetsflodet: str, fraga: dict[str, str]) -> Any:
    korningar = _sokta_korningar({**fraga, "workflow": arbetsflodet})
    return {"total_count": len(korningar), "workflow_runs": korningar}


def _svar_om_korningen(id_: str, _fraga: dict[str, str]) -> Any:
    return _korningen(id_)


def _svar_om_jobben(id_: str, _fraga: dict[str, str]) -> Any:
    jobben = _korningen(id_)["jobs"]
    return {"total_count": len(jobben), "jobs": jobben}


def _svar_om_korningens_artefakter(id_: str, fraga: dict[str, str]) -> Any:
    return _sokta_artefakter([_korningen(id_)], fraga.get("name", ""))


def _svar_om_artefakterna(_id: str, fraga: dict[str, str]) -> Any:
    return _sokta_artefakter(_korningarna(), fraga.get("name", ""))


def _svar_om_kontrollerna(sha: str, fraga: dict[str, str]) -> Any:
    jobben = [jobb for k in _korningarna() if k["head_sha"] == sha for jobb in k["jobs"]]
    namn = fraga.get("check_name", "")
    sokta = [jobb for jobb in jobben if namn in ("", jobb["name"])]
    return {"total_count": len(sokta), "check_runs": sokta}


# Adressen efter `repos/<ägaren>/<repot>/`. Gruppen är id:t.
LASNINGARNA: list[tuple[str, Callable[[str, dict[str, str]], Any]]] = [
    (r"pulls/(\d+)", _svar_om_pr_en),
    (r"issues/(\d+)", _svar_om_pr_en),
    (r"issues/(\d+)/comments", _svar_om_kommentarerna),
    (r"issues/(\d+)/labels", _svar_om_etiketterna),
    (r"actions/runs()", _svar_om_korningarna),
    (r"actions/workflows/(ci\.yml)/runs", _svar_om_korningarna),
    (r"actions/runs/(\d+)", _svar_om_korningen),
    (r"actions/runs/(\d+)(?:/attempts/\d+)?/jobs", _svar_om_jobben),
    (r"actions/runs/(\d+)/artifacts", _svar_om_korningens_artefakter),
    (r"actions/artifacts()", _svar_om_artefakterna),
    (r"commits/(\w+)/check-runs", _svar_om_kontrollerna),
]


def _las(vagen: str, fraga: dict[str, str]) -> Any:
    for monster, svara in LASNINGARNA:
        if traff := re.fullmatch(monster, vagen):
            return svara(traff.group(1), fraga)
    raise SystemExit(f"den låtsade gh klarar inte att läsa {vagen}")


def _skriv_ut(svar: Any, filtret: str) -> int:
    """Som `--jq`, som skriver strängar utan citattecken och `null` som en tom rad."""
    if not filtret:
        print(json.dumps(svar))
        return 0
    jq = subprocess.run(
        ["jq", "-rc", filtret], input=json.dumps(svar), capture_output=True, text=True, check=False
    )
    sys.stderr.write(jq.stderr)
    for rad in jq.stdout.splitlines():
        print("" if rad == "null" else rad)
    return jq.returncode


def _skriv_kommentaren(text: str, kommentarens_id: int | None) -> int:
    varlden = las_varlden(_katalogen())
    if varlden["kommentaren_fallerar"]:
        return 1
    nytt_id = max((k["id"] for k in varlden["kommentarer"]), default=0) + 1
    kommentar = {"id": kommentarens_id or nytt_id, "body": text, "user": {"login": GITHUB_ACTIONS}}
    andra = [k for k in varlden["kommentarer"] if k["id"] != kommentar["id"]]
    varlden["kommentarer"] = [*andra, kommentar]
    skriv_varlden(_katalogen(), varlden)
    notera(_katalogen(), "kommentar")
    return 0


def _ta_bort_etiketten(namn: str) -> int:
    varlden = las_varlden(_katalogen())
    varlden["pr"]["labels"] = [e for e in varlden["pr"]["labels"] if e["name"] != namn]
    skriv_varlden(_katalogen(), varlden)
    notera(_katalogen(), f"etikett bort {namn}")
    return 0


def _texten(falt: dict[str, str]) -> str:
    """Fältet `body`, som text eller som `@fil`."""
    text = falt.get("body", "")
    return Path(text[1:]).read_text(encoding="utf-8") if text.startswith("@") else text


def _andra_hos_github(metod: str, vagen: str, anropet: Anrop) -> int:
    if metod == "DELETE" and "/labels/" in vagen:
        return _ta_bort_etiketten(unquote(vagen.rsplit("/", 1)[1]))
    if metod == "PATCH" and "/comments/" in vagen:
        return _skriv_kommentaren(_texten(anropet.falt), int(vagen.rsplit("/", 1)[1]))
    if metod == "POST" and vagen.endswith("/comments"):
        return _skriv_kommentaren(_texten(anropet.falt), None)
    raise SystemExit(f"den låtsade gh klarar inte {metod} {vagen}")


def _gh_api(anropet: Anrop) -> int:
    adressen = urlsplit(anropet.ord[0].removeprefix("/"))
    vagen = adressen.path.split("/", 3)[-1]
    metod = anropet.flagga("-X", "--method") or ("POST" if anropet.falt else "GET")
    if metod != "GET":
        return _andra_hos_github(metod, vagen, anropet)
    fraga = {**dict(parse_qsl(adressen.query)), **anropet.falt}
    return _skriv_ut(_las(vagen, fraga), anropet.flagga("-q", "--jq"))


# --- `gh run` och `gh pr` ---------------------------------------------------------------


def _jobbet_som_json(jobb: Data) -> Data:
    return {**jobb, "databaseId": jobb["id"], "conclusion": jobb["conclusion"] or ""}


def _korningen_som_json(korning: Data) -> Data:
    """Fälten som `gh run list` och `gh run view` ger med `--json`."""
    return {
        "databaseId": korning["id"],
        "headSha": korning["head_sha"],
        "headBranch": korning["head_branch"],
        "event": korning["event"],
        "status": korning["status"],
        "conclusion": korning["conclusion"] or "",
        "name": korning["name"],
        "workflowName": korning["name"],
        "jobs": [_jobbet_som_json(jobb) for jobb in korning["jobs"]],
    }


def _gh_run_list(anropet: Anrop) -> int:
    val = {
        "head_sha": anropet.flagga("--commit", "-c"),
        "event": anropet.flagga("--event", "-e"),
        "branch": anropet.flagga("--branch", "-b"),
        "status": anropet.flagga("--status", "-s"),
        "workflow": anropet.flagga("--workflow", "-w"),
    }
    fraga = {namn: varde for namn, varde in val.items() if varde}
    svar = [_korningen_som_json(k) for k in _sokta_korningar(fraga)]
    return _skriv_ut(svar, anropet.flagga("-q", "--jq"))


def _gh_run_view(anropet: Anrop) -> int:
    svar = _korningen_som_json(_korningen(anropet.ord[0]))
    return _skriv_ut(svar, anropet.flagga("-q", "--jq"))


def _gh_run_download(anropet: Anrop) -> int:
    korningen, namn = anropet.ord[0], anropet.flagga("-n", "--name")
    malet = Path(anropet.flagga("-D", "--dir") or ".")
    return 0 if packa_upp(_katalogen(), korningen, namn, malet) else 1


def _gh_pr_view(anropet: Anrop) -> int:
    pr = _pr_en()
    svar = {
        "number": pr["number"],
        "state": str(pr["state"]).upper(),
        "closed": pr["state"] == "closed",
        "isDraft": pr["draft"],
        "headRefOid": pr["head"]["sha"],
        "labels": pr["labels"],
    }
    return _skriv_ut(svar, anropet.flagga("-q", "--jq"))


def _gh_pr_edit(anropet: Anrop) -> int:
    return _ta_bort_etiketten(anropet.flaggor["--remove-label"])


def _gh_pr_comment(anropet: Anrop) -> int:
    return _skriv_kommentaren(Path(anropet.flaggor["--body-file"]).read_text("utf-8"), None)


GH: dict[tuple[str, str], Callable[[Anrop], int]] = {
    ("run", "list"): _gh_run_list,
    ("run", "view"): _gh_run_view,
    ("run", "download"): _gh_run_download,
    ("pr", "view"): _gh_pr_view,
    ("pr", "edit"): _gh_pr_edit,
    ("pr", "comment"): _gh_pr_comment,
}


def _nekas(argument: list[str]) -> bool:
    """Ett anrop utan token, eller ett om körningar och artefakter utan `actions: read`."""
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN", "")
    om_korningar = argument[0] == "run" or any("/actions/" in ord_ for ord_ in argument)
    return not token or (om_korningar and not far_lasa_korningar(token))


def _gh(argument: list[str]) -> int:
    if las_varlden(_katalogen()).get("gh_fallerar") or _nekas(argument):
        sys.stderr.write(f"HTTP 403 eller 502: gh {' '.join(argument)}\n")
        return 1
    if argument[0] == "api":
        return _gh_api(tolka(argument[1:]))
    del_, kommando = argument[0], argument[1]
    if (del_, kommando) not in GH:
        raise SystemExit(f"den låtsade gh klarar inte {del_} {kommando}")
    return GH[(del_, kommando)](tolka(argument[2:]))


# --- Artefakterna -----------------------------------------------------------------------


def artefaktens_katalog(katalog: Path, korningen: str, namn: str) -> Path:
    return katalog / ARTEFAKTERNA / korningen / namn


def artefakterna_nu(katalog: Path, korningen: str) -> list[str]:
    """Namnen på artefakterna som går att hämta från körningen just nu."""
    vilor = vilorna(katalog)
    return [
        str(a["name"])
        for k in las_varlden(katalog)["korningar"]
        if str(k["id"]) == korningen
        for a in korningen_nu(k, vilor)["artifacts"]
    ]


def packa_upp(katalog: Path, korningen: str, namn: str, malet: Path) -> bool:
    """Hämtar artefakten till `malet`. Falskt när den inte finns eller inte går att hämta."""
    kallan = artefaktens_katalog(katalog, korningen, namn)
    if namn not in artefakterna_nu(katalog, korningen) or not kallan.is_dir():
        return False
    shutil.copytree(kallan, malet, dirs_exist_ok=True)
    return True


# --- `uv` och pytest --------------------------------------------------------------------


def _lamna(filerna: tuple[str, ...], innehall: str) -> None:
    """Underlaget som testerna lämnar när `GRANSKNING_KATALOG` är satt."""
    katalogen = os.environ.get("GRANSKNING_KATALOG")
    for fil in filerna if katalogen else ():
        plats = Path(str(katalogen)) / fil
        plats.parent.mkdir(parents=True, exist_ok=True)
        plats.write_text(innehall, encoding="utf-8")


def _e2e() -> int:
    korningen = os.environ["GITHUB_RUN_ID"]
    notera(_katalogen(), f"e2e {korningen}")
    filerna = ("bevis/us1_s3.png", "sidor/start-mobil.png", "video/prisforslag.webm")
    _lamna(filerna, f"e2e i körning {korningen}")
    return 1 if las_varlden(_katalogen())["e2e_fallerar"] else 0


def _skarmbilder() -> int:
    """Bara skärmbilderna. `GRANSKNING_DIST` är en annan byggd sajt, som före PR:en."""
    vilken = "före" if os.environ.get("GRANSKNING_DIST") else "efter"
    notera(_katalogen(), f"skärmbilder {vilken}")
    _lamna(("sidor/start-mobil.png",), f"skärmbilder {vilken}")
    return 0


def _pytest(argument: list[str]) -> int:
    vagarna = [ord_.rstrip("/") for ord_ in argument]
    if E2E_KATALOGEN in vagarna:
        return _e2e()
    if any(vag.startswith(SKARMBILDSTESTET) for vag in vagarna):
        return _skarmbilder()
    return 0


def _sammanstall(argument: list[str]) -> int:
    """I stället för `scripts/granskning.py`: kopierar underlaget och skriver kommentaren."""
    val = tolka(argument).flaggor
    ut = Path(val["--ut"])
    for del_ in ("fore", "efter"):
        kallan = Path(val[f"--{del_}"])
        if kallan.is_dir():
            shutil.copytree(kallan, ut / del_)
    ut.mkdir(parents=True, exist_ok=True)
    text = f"{UNDERLAGETS_MARKOR}\nCommit `{val['--kortsha']}`.\n"
    (ut / "kommentar.md").write_text(text, encoding="utf-8")
    return 0


def _matten() -> int:
    """I stället för `scripts/matt_insamling.py`."""
    print(json.dumps(dict.fromkeys(MATTEN, int(os.environ["GITHUB_RUN_ID"]))))
    return 0


def _python(argument: list[str]) -> int:
    if argument[0].endswith("scripts/granskning.py"):
        return _sammanstall(argument[1:])
    if argument[0].endswith("scripts/matt_insamling.py"):
        return _matten()
    if argument[0].startswith("-"):
        return 0  # `-m djpiggvar.ingangar.bygg` och `-c ...`
    return subprocess.run([sys.executable, *argument], check=False).returncode


UV_RUN: dict[str, Callable[[list[str]], int]] = {"pytest": _pytest, "python": _python}


def _uv(argument: list[str]) -> int:
    """`uv run pytest ...` och `uv run python ...`. Allt annat lyckas utan att göra något."""
    platserna = [plats for plats, ord_ in enumerate(argument) if ord_ in UV_RUN]
    if not platserna:
        return 0
    forsta = platserna[0]
    return UV_RUN[argument[forsta]](argument[forsta + 1 :])


KOMMANDONA: dict[str, Callable[[list[str]], int]] = {"gh": _gh, "uv": _uv}


if __name__ == "__main__":
    sys.exit(KOMMANDONA[sys.argv[1]](sys.argv[2:]))
