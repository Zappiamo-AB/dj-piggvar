"""Arbetsflödet mot testprojektet i Sanity (T160, research R31 och spec 002 research R34,
*Tillägg 2026-12-27*).

`.github/workflows/sanity.yml` kör testkod från grenen med `SANITY_TEST_TOKEN`, som kan skriva
i testprojektet. Jobbet med tokenen hoppar därför över körningar som `dj-piggvar-agent[bot]`
har startat (`github.triggering_actor`), och PR:er som appen har öppnat
(`github.event.pull_request.user.login`). Appens ändringar prövas i stället i nattkörningen på
`main`, eller när ägaren har läst koden och startar arbetsflödet för hand (`workflow_dispatch`).
Fallerar en körning som inte gäller en PR (natt eller manuell) öppnar arbetsflödet en issue med
etiketten `sanity-natt` och länk till körningen, eller kommenterar den som redan är öppen. Det
görs med `GITHUB_TOKEN` och `issues: write` bara i jobbet som larmar, utan någon annan hemlighet.
Sökvägsfiltret omfattar hela innehållskedjan.
"""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

ROT = Path(__file__).resolve().parents[2]
SANITY_YML = ROT / ".github" / "workflows" / "sanity.yml"

TOKEN = "secrets.SANITY_TEST_TOKEN"
INTE_APPEN = "github.triggering_actor != 'dj-piggvar-agent[bot]'"
INTE_APPENS_PR = "github.event.pull_request.user.login != 'dj-piggvar-agent[bot]'"
ETIKETTEN = "sanity-natt"
INTE_PR = "github.event_name != 'pull_request'"
HEMLIGHET = re.compile(r"secrets\.(\w+)")
SKAPA_ISSUE = ("gh issue create", "issues.create")
KOMMENTERA_ISSUE = ("gh issue comment", "createComment")
SOKVAGAR_I_T160 = [
    "src/djpiggvar/ingangar/**",
    "scripts/ladda_testinnehall.py",
    "tests/data/innehall/**",
]


def _arbetsflodet() -> dict[Any, Any]:
    flodet: dict[Any, Any] = yaml.safe_load(SANITY_YML.read_text(encoding="utf-8"))
    return flodet


def _jobben() -> dict[str, dict[str, Any]]:
    jobben: dict[str, dict[str, Any]] = _arbetsflodet()["jobs"]
    return jobben


def _som_text(varde: object) -> str:
    """Värdet som YAML-text, så att ett jobb eller steg kan sökas igenom."""
    return yaml.safe_dump(varde, allow_unicode=True, width=10_000)


def _utan_radbrytningar(text: str) -> str:
    return " ".join(text.split())


def _jobben_med(text: str) -> dict[str, dict[str, Any]]:
    """Jobben där texten står någonstans, i miljön, stegen eller villkoren."""
    return {namn: jobb for namn, jobb in _jobben().items() if text in _som_text(jobb)}


def _larmjobbet() -> dict[str, Any]:
    """Jobbet som öppnar eller kommenterar issuen med etiketten `sanity-natt`."""
    jobben = _jobben_med(ETIKETTEN)
    assert len(jobben) == 1, (
        f"Ett jobb i sanity.yml ska nämna etiketten {ETIKETTEN}: {list(jobben)}"
    )
    return next(iter(jobben.values()))


def _larmets_villkor() -> str:
    return _utan_radbrytningar(str(_larmjobbet().get("if", "")))


def _galler_inte_pr(villkor: str) -> bool:
    """Sant om villkoret utesluter PR:er, med `!=` eller genom att nämna natt och manuell."""
    natt_och_manuell = "'schedule'" in villkor and "'workflow_dispatch'" in villkor
    return INTE_PR in villkor or natt_och_manuell


def _rattigheter(jobb: dict[str, Any]) -> dict[str, str]:
    rattigheter: dict[str, str] = jobb.get("permissions", {}) or {}
    return rattigheter


def _utlosarna() -> dict[str, Any]:
    """Det som står under `on`. PyYAML läser nyckeln `on` som `True`."""
    utlosare: dict[str, Any] = _arbetsflodet().get("on") or _arbetsflodet()[True]
    return utlosare


def _sokvagarna_for_pr() -> list[str]:
    """`paths` under `pull_request`."""
    sokvagar: list[str] = _utlosarna()["pull_request"]["paths"]
    return sokvagar


# --- Tokenen nås inte av appens körningar ----------------------------------------------------


def test_det_finns_ett_jobb_med_sanitys_token() -> None:
    assert _jobben_med(TOKEN)


@pytest.mark.parametrize("namn", sorted(_jobben_med(TOKEN)))
def test_jobbet_med_token_kors_inte_nar_appen_har_startat_korningen(namn: str) -> None:
    villkoret = _utan_radbrytningar(str(_jobben()[namn].get("if", "")))

    assert INTE_APPEN in villkoret, villkoret


@pytest.mark.parametrize("namn", sorted(_jobben_med(TOKEN)))
def test_jobbet_med_token_kors_inte_pa_en_pr_som_appen_har_oppnat(namn: str) -> None:
    """Också när ägaren pushar till appens gren eller öppnar PR:en igen (R34, *Tillägg
    2026-12-27*). Ägaren kör jobbet för hand med `workflow_dispatch` när koden är läst."""
    villkoret = _utan_radbrytningar(str(_jobben()[namn].get("if", "")))

    assert INTE_APPENS_PR in villkoret, villkoret


def test_arbetsflodet_kan_startas_for_hand() -> None:
    assert "workflow_dispatch" in _utlosarna()


@pytest.mark.parametrize("namn", sorted(_jobben_med(TOKEN)))
def test_jobbet_med_token_far_inte_skriva_issues(namn: str) -> None:
    """Jobbet kör kod från grenen, så det får inte ha en token som kan skriva issues."""
    assert _rattigheter(_jobben()[namn]).get("issues") != "write"


# --- Larmet när en körning som inte gäller en PR fallerar -------------------------------------


def test_larmet_kors_nar_en_korning_som_inte_galler_en_pr_fallerar() -> None:
    villkoret = _larmets_villkor()

    assert "failure()" in villkoret, villkoret
    assert _galler_inte_pr(villkoret), villkoret


def test_larmet_lanker_till_korningen() -> None:
    assert "github.run_id" in _som_text(_larmjobbet())


@pytest.mark.parametrize(
    "satten", [SKAPA_ISSUE, KOMMENTERA_ISSUE], ids=["oppnar_issue", "kommenterar_oppen_issue"]
)
def test_larmet_oppnar_en_issue_eller_kommenterar_den_som_ar_oppen(satten: tuple[str, ...]) -> None:
    jobbet = _som_text(_larmjobbet())

    assert any(satt in jobbet for satt in satten), jobbet


def test_larmjobbet_far_skriva_issues() -> None:
    assert _rattigheter(_larmjobbet()).get("issues") == "write"


def test_arbetsflodet_far_inte_skriva_issues_i_alla_jobb() -> None:
    """`issues: write` ges bara i larmjobbet, inte i arbetsflödets gemensamma rättigheter."""
    assert "issues" not in (_arbetsflodet().get("permissions") or {})


def test_larmjobbet_anvander_ingen_annan_hemlighet_an_github_token() -> None:
    hemligheter = set(HEMLIGHET.findall(_som_text(_larmjobbet())))

    assert hemligheter <= {"GITHUB_TOKEN"}, hemligheter


# --- Sökvägsfiltret ---------------------------------------------------------------------------


@pytest.mark.parametrize("sokvag", SOKVAGAR_I_T160)
def test_sokvagsfiltret_omfattar_innehallskedjan(sokvag: str) -> None:
    assert sokvag in _sokvagarna_for_pr()


# --- Testerna mot testmiljön (T159) -----------------------------------------------------------
# T159 körs varje natt och manuellt, inte på PR:er (T160). Testerna läser körningarna av
# publicera.yml via Actions API, så jobbet behöver GITHUB_TOKEN med `actions: read`.

T159 = "test_us4_testmiljo"
GITHUB_TOKEN = ("secrets.GITHUB_TOKEN", "github.token")


def _pytest_stegen() -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Stegen som kör pytest på tests/sanity, med sitt jobb."""
    return [
        (jobb, steg)
        for jobb in _jobben().values()
        for steg in jobb.get("steps", [])
        if "pytest tests/sanity" in str(steg.get("run", ""))
    ]


def _utesluter_t159(kommando: str) -> bool:
    return T159 in kommando and any(satt in kommando for satt in ("--ignore", "--deselect", "not "))


def _kor_t159(kommando: str) -> bool:
    return not _utesluter_t159(kommando) and (
        T159 in kommando or kommando.strip().endswith("tests/sanity")
    )


def _bara_utan_pr(jobb: dict[str, Any], steg: dict[str, Any]) -> bool:
    villkor = _utan_radbrytningar(f"{jobb.get('if', '')} {steg.get('if', '')}")
    return _galler_inte_pr(villkor)


def _jobben_som_kor_t159() -> list[dict[str, Any]]:
    return [jobb for jobb, steg in _pytest_stegen() if _kor_t159(str(steg["run"]))]


def test_t159_kors_i_natt_och_manuella_korningar() -> None:
    assert any(
        _kor_t159(str(steg["run"])) and _bara_utan_pr(jobb, steg) for jobb, steg in _pytest_stegen()
    )


def test_t159_kors_inte_pa_pr() -> None:
    pa_pr = [steg for jobb, steg in _pytest_stegen() if not _bara_utan_pr(jobb, steg)]

    assert all(_utesluter_t159(str(steg["run"])) for steg in pa_pr), pa_pr


def test_jobbet_med_t159_har_github_token() -> None:
    jobben = _jobben_som_kor_t159()

    assert jobben
    assert all(any(token in _som_text(jobb) for token in GITHUB_TOKEN) for jobb in jobben)


def test_jobbet_med_t159_far_lasa_korningarna() -> None:
    jobben = _jobben_som_kor_t159()

    assert jobben
    assert all(_rattigheter(jobb).get("actions") in ("read", "write") for jobb in jobben)
