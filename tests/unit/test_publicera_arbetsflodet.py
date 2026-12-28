"""Publiceringen efter en ändring i Sanity, `.github/workflows/publicera.yml` (T114, T115,
US4-1, US4-5, FR-029, research R19).

Ägarens beslut 2026-12-27 för PR C, som testerna prövar:

- `workflow_dispatch` med indatat `miljo` (`produktion` eller `test`) och en nattlig körning.
- En concurrency-grupp per miljö, `publicera-test` och `publicera-produktion`, skild från
  `deploy.yml`, utan `cancel-in-progress` (R19 punkt 4, *Ändring 2026-12-27*).
- Inga GitHub-miljöer, eftersom de ändrar OIDC-claimet `sub` som rollen litar på.
- Bygget med Sanity-källan, med projekt-id:t ur repo-variablerna `SANITY_PROJEKT_ID_TEST` och
  `SANITY_PROJEKT_ID_PRODUKTION`, och utan token, eftersom testprojektets dataset är publikt.
- Produktionen och nattkörningen hoppar över sig själva med ett meddelande så länge
  `SANITY_PROJEKT_ID_PRODUKTION` saknas (T104).
- Sajttester och Lighthouse före driftsättningen, så att föregående version ligger kvar när en
  kontroll fallerar (FR-029, US4-5).
- `scripts/publiceringsfel.py` skickar felmejlet när ett steg har fallerat (T115), till
  `PUBLICERING_MOTTAGARE` eller, i testmiljön, `PUBLICERING_MOTTAGARE_TEST`. Fallerade
  driftsättningen får skriptet `--driftsattningen`, eftersom sajten då kan vara delvis
  uppdaterad (agentgranskningen av cbb75f9 i #216).
- Synk och omdirigeringar per sajtstack ligger i en composite action som `deploy.yml` också
  använder, i stället för att kopieras. IndexNow delas också.

Ägarens beslut 2026-12-28 (T102, T111): bildcachen är katalogen `BILDCACHEN` i
`djpiggvar.ingangar.bygg`, som `actions/cache` återställer före bygget och sparar efter jobbet,
inte en bucket i S3.

Testerna prövar strukturen, inte stegens namn.
"""

import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

from djpiggvar.ingangar import bygg

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "tests" / "unit"))

import arbetsfloden  # noqa: E402
import uttryck  # noqa: E402

PUBLICERA = arbetsfloden.ARBETSFLODEN / "publicera.yml"
DEPLOY = arbetsfloden.ARBETSFLODEN / "deploy.yml"
MILJOERNA = {"produktion", "test"}
BYGGET_MED_SANITY = ("djpiggvar.ingangar.bygg --innehall sanity", "INNEHALL=sanity")
SAJTTESTERNA = ("tests/sajt", "make sajttest")
LIGHTHOUSE = ("lhci", "make lighthouse")
SYNKEN = "synka_sajt.sh"
SKRIV_OMDIRIGERINGAR = "cloudfront-keyvaluestore update-keys"
INDEXNOW = "indexnow.py skicka"
FELMEJLET = "scripts/publiceringsfel.py"
PROJEKT_ID_TEST = "vars.SANITY_PROJEKT_ID_TEST"
PROJEKT_ID_PRODUKTION = "vars.SANITY_PROJEKT_ID_PRODUKTION"
MOTTAGARE = ("vars.PUBLICERING_MOTTAGARE", "vars.PUBLICERING_MOTTAGARE_TEST")
MEDDELANDE = ("echo", "GITHUB_STEP_SUMMARY")


def _flodet() -> dict[Any, Any]:
    return arbetsfloden.las_yaml(PUBLICERA)


def _jobben() -> dict[str, dict[str, Any]]:
    return arbetsfloden.jobben(PUBLICERA)


def _som_text(varde: object) -> str:
    """Värdet som YAML-text, så att ett jobb eller steg kan sökas igenom."""
    return yaml.safe_dump(varde, allow_unicode=True, width=10_000)


def _kommandon() -> list[str]:
    return arbetsfloden.kommandon(PUBLICERA)


def _forsta_kommandot_med(texter: tuple[str, ...]) -> int:
    """Platsen för det första kommandot som innehåller någon av texterna."""
    traffar = [
        plats
        for plats, kommando in enumerate(_kommandon())
        if any(text in kommando for text in texter)
    ]
    assert traffar, f"inget steg i publicera.yml kör något av {texter!r}"
    return traffar[0]


def _alla_nivaer() -> list[dict[str, Any]]:
    """Arbetsflödet och varje jobb, där `permissions` och `concurrency` kan stå."""
    return [_flodet(), *_jobben().values()]


def _concurrency(niva: dict[str, Any]) -> dict[str, Any]:
    varde = niva.get("concurrency") or {}
    if isinstance(varde, str):
        return {"group": varde}
    return dict(varde)


def _stegen_med_jobb_i(fil: Path) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Varje steg i arbetsflödet, som det står, med jobbet det ligger i."""
    return [
        (jobb, steg) for jobb in arbetsfloden.jobben(fil).values() for steg in jobb.get("steps", [])
    ]


def _stegen_med_jobb() -> list[tuple[dict[str, Any], dict[str, Any]]]:
    return _stegen_med_jobb_i(PUBLICERA)


def _steget_med(text: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Det första steget, med sitt jobb, vars kommando innehåller texten."""
    traffar = [(jobb, steg) for jobb, steg in _stegen_med_jobb() if text in str(steg.get("run"))]
    assert traffar, f"inget steg i publicera.yml kör {text!r}"
    return traffar[0]


def _villkoren(jobb: dict[str, Any], steg: dict[str, Any]) -> str:
    return " ".join([str(jobb.get("if", "")), str(steg.get("if", ""))])


def _miljon_for(jobb: dict[str, Any], steg: dict[str, Any]) -> dict[str, Any]:
    """Miljövariablerna som steget ser: arbetsflödets, jobbets och stegets."""
    return {**(_flodet().get("env") or {}), **(jobb.get("env") or {}), **(steg.get("env") or {})}


def _byggsteget() -> tuple[dict[str, Any], dict[str, Any]]:
    traffar = [
        (jobb, steg)
        for jobb, steg in _stegen_med_jobb()
        if any(text in str(steg.get("run")) for text in BYGGET_MED_SANITY)
    ]
    assert traffar, f"inget steg i publicera.yml bygger med något av {BYGGET_MED_SANITY!r}"
    return traffar[0]


def _steg_med_egen_action() -> list[tuple[dict[str, Any], dict[str, Any]]]:
    return [(jobb, steg) for jobb, steg in _stegen_med_jobb() if arbetsfloden.ar_egen_action(steg)]


def _gemensamma_actions() -> set[str]:
    """Repots egna actions som både publicera.yml och deploy.yml använder."""
    return arbetsfloden.egna_actions(PUBLICERA) & arbetsfloden.egna_actions(DEPLOY)


def _actionens_text(uses: str) -> str:
    return arbetsfloden.actionens_fil(uses).read_text(encoding="utf-8")


# --- Hur publiceringen startas ----------------------------------------------------------------


@pytest.mark.scenario("001", "us4_s1")
def test_us4_s1_publiceringen_startas_med_miljon_produktion_eller_test() -> None:
    """Webhooken i Sanity startar arbetsflödet med `miljo` (research R19, T154)."""
    indata = arbetsfloden.utlosarna(PUBLICERA)["workflow_dispatch"]["inputs"]["miljo"]

    assert set(indata["options"]) == MILJOERNA


def test_publiceringen_kors_varje_natt() -> None:
    """Nattkörningen fångar en webhook som inte gick fram (research R19 punkt 6)."""
    assert arbetsfloden.utlosarna(PUBLICERA)["schedule"]


GRUPPERNA = [("test", "publicera-test"), ("produktion", "publicera-produktion")]
"""En concurrency-grupp per miljö (R19 punkt 4, *Ändring 2026-12-27*). Nattkörningen har inget
indata och räknas som produktion."""
TESTETS_MOTTAGARE = "simulatorn@exempel.se"
PRODUKTIONENS_MOTTAGARE = "agare@exempel.se"


def _kontexten(miljo: str, variabler: dict[str, str] | None = None) -> dict[str, Any]:
    """Kontexten för uttrycken i en körning med indatat `miljo`, med arbetsflödets och
    jobbens `env` uträknade. En tom `miljo` är nattkörningen."""
    kontext: dict[str, Any] = {"inputs": {"miljo": miljo}, "vars": variabler or {}, "env": {}}
    for niva in _alla_nivaer():
        for namn, varde in (niva.get("env") or {}).items():
            kontext["env"][namn] = uttryck.fyll_i(varde, kontext)
    return kontext


def _gruppen() -> dict[str, Any]:
    grupperna = [_concurrency(niva) for niva in _alla_nivaer() if _concurrency(niva)]
    assert len(grupperna) == 1, f"väntade en concurrency-grupp, fick {grupperna}"
    return grupperna[0]


@pytest.mark.parametrize(("miljo", "grupp"), [*GRUPPERNA, ("", "publicera-produktion")])
def test_en_publicering_at_gangen_per_miljo(miljo: str, grupp: str) -> None:
    """Testprojektets webhooks ersätter då inte en väntande publicering i produktionen."""
    assert uttryck.fyll_i(_gruppen()["group"], _kontexten(miljo)) == grupp


def test_en_vantande_publicering_avbryter_inte_den_som_kors() -> None:
    assert not _gruppen().get("cancel-in-progress", False)


@pytest.mark.parametrize("miljo", ["test", "produktion"])
def test_korningens_namn_visar_miljon(miljo: str) -> None:
    """`run-name` blir körningens `display_title`, som testerna mot testmiljön väljer på."""
    namnet = uttryck.fyll_i(_flodet()["run-name"], _kontexten(miljo))

    assert miljo in namnet


def test_korningarnas_namn_skiljer_test_fran_produktion() -> None:
    namnen = {uttryck.fyll_i(_flodet()["run-name"], _kontexten(miljo)) for miljo, _ in GRUPPERNA}

    assert len(namnen) == 2


def test_publiceringen_anvander_inga_github_miljoer() -> None:
    """En GitHub-miljö ändrar OIDC-claimet `sub`, som rollen bara godtar för `main`."""
    assert [namn for namn, jobb in _jobben().items() if "environment" in jobb] == []


def test_publiceringen_far_logga_in_i_aws_med_oidc() -> None:
    rattigheterna = [niva.get("permissions") or {} for niva in _alla_nivaer()]

    assert any(ratt.get("id-token") == "write" for ratt in rattigheterna)


# --- Bygget med Sanity-källan -----------------------------------------------------------------


def test_publiceringen_bygger_med_sanity_kallan() -> None:
    _byggsteget()


def test_bygget_far_projekt_id_ur_sanity_projekt_id() -> None:
    jobb, steg = _byggsteget()

    assert "SANITY_PROJEKT_ID" in _miljon_for(jobb, steg)


@pytest.mark.parametrize("variabel", [PROJEKT_ID_TEST, PROJEKT_ID_PRODUKTION])
def test_projekt_id_las_ur_repo_variablerna_for_test_och_produktion(variabel: str) -> None:
    assert variabel in PUBLICERA.read_text(encoding="utf-8")


def test_publiceringen_anvander_ingen_token_till_sanity() -> None:
    """Testprojektets dataset är publikt, och produktionen hämtar bara publicerat innehåll."""
    assert "secrets.SANITY" not in PUBLICERA.read_text(encoding="utf-8")


def test_produktionen_hoppar_over_sig_med_ett_meddelande_utan_projekt_id() -> None:
    """Så länge `SANITY_PROJEKT_ID_PRODUKTION` saknas (T104) skriver ett steg ett meddelande."""
    meddelanden = [
        steg
        for _, steg in _stegen_med_jobb()
        if "SANITY_PROJEKT_ID_PRODUKTION" in _som_text(steg)
        and any(satt in str(steg.get("run")) for satt in MEDDELANDE)
    ]

    assert meddelanden, "inget steg skriver ett meddelande om SANITY_PROJEKT_ID_PRODUKTION"


def test_driftsattningen_har_ett_villkor_sa_att_den_kan_hoppas_over() -> None:
    """Steget som synkar, eller dess jobb, har ett villkor (produktionen utan projekt-id)."""
    stegen = _steg_med_egen_action()

    assert stegen, "publicera.yml använder ingen av repots egna actions"
    assert all(_villkoren(jobb, steg).strip() for jobb, steg in stegen)


# --- Kontrollerna före driftsättningen (FR-029, US4-5) -----------------------------------------


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize(
    "kontrollen",
    [BYGGET_MED_SANITY, SAJTTESTERNA, LIGHTHOUSE],
    ids=["bygget", "sajttester", "lighthouse"],
)
def test_us4_s5_kontrollen_kors_fore_synken(kontrollen: tuple[str, ...]) -> None:
    """Fallerar en kontroll synkas inget, och föregående version ligger kvar."""
    assert _forsta_kommandot_med(kontrollen) < _forsta_kommandot_med((SYNKEN,))


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_felmejlet_skickas_nar_ett_steg_har_fallerat() -> None:
    jobb, steg = _steget_med(FELMEJLET)

    assert "failure()" in _villkoren(jobb, steg)


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize("variabel", MOTTAGARE)
def test_us4_s5_felmejlet_gar_till_mottagarna_i_repo_variabeln(variabel: str) -> None:
    """`PUBLICERING_MOTTAGARE` i produktionen och `PUBLICERING_MOTTAGARE_TEST` i testmiljön."""
    jobb, steg = _steget_med(FELMEJLET)

    assert variabel in _som_text(_miljon_for(jobb, steg))


def _sajttesternas_steg() -> tuple[dict[str, Any], dict[str, Any]]:
    traffar = [
        (jobb, steg)
        for jobb, steg in _stegen_med_jobb()
        if any(text in str(steg.get("run")) for text in SAJTTESTERNA)
    ]
    assert traffar, f"inget steg i publicera.yml kör något av {SAJTTESTERNA!r}"
    return traffar[0]


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_sajttesterna_provar_den_dist_som_bygget_gjorde_fran_sanity() -> None:
    """Utan `SAJT_DIST` bygger tests/sajt en egen dist/ från ögonblicksbilden (FR-029)."""
    jobb, steg = _sajttesternas_steg()

    assert "SAJT_DIST" in _miljon_for(jobb, steg) or "SAJT_DIST=" in str(steg.get("run"))


def _felmejlets_mottagare(miljo: str, variabler: dict[str, str]) -> str:
    """`PUBLICERING_MOTTAGARE` för steget som skickar felmejlet, uträknat för miljön."""
    jobb, steg = _steget_med(FELMEJLET)
    kontext = _kontexten(miljo, variabler)
    for namn, varde in (jobb.get("env") or {}).items():
        kontext["env"][namn] = uttryck.fyll_i(varde, kontext)
    return uttryck.fyll_i((steg.get("env") or {})["PUBLICERING_MOTTAGARE"], kontext).strip()


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize("testets", [TESTETS_MOTTAGARE, ""], ids=["satt", "tom"])
def test_us4_s5_testmiljons_felmejl_gar_aldrig_till_produktionens_mottagare(testets: str) -> None:
    """Är `PUBLICERING_MOTTAGARE_TEST` tom faller uttrycket inte tillbaka på produktionens."""
    variabler = {
        "PUBLICERING_MOTTAGARE_TEST": testets,
        "PUBLICERING_MOTTAGARE": PRODUKTIONENS_MOTTAGARE,
    }

    assert _felmejlets_mottagare("test", variabler) == testets


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize("miljo", ["produktion", ""], ids=["produktion", "natten"])
def test_us4_s5_produktionens_felmejl_gar_till_produktionens_mottagare(miljo: str) -> None:
    variabler = {
        "PUBLICERING_MOTTAGARE_TEST": TESTETS_MOTTAGARE,
        "PUBLICERING_MOTTAGARE": PRODUKTIONENS_MOTTAGARE,
    }

    assert _felmejlets_mottagare(miljo, variabler) == PRODUKTIONENS_MOTTAGARE


DRIFTSATT_SAJT = "./.github/actions/driftsatt-sajt"


def _driftsattningens_steg() -> dict[str, Any]:
    stegen = [steg for _, steg in _stegen_med_jobb() if steg.get("uses") == DRIFTSATT_SAJT]
    assert len(stegen) == 1, f"väntade ett steg som använder {DRIFTSATT_SAJT}, fick {stegen}"
    return stegen[0]


def test_steget_som_driftsatter_har_ett_id() -> None:
    assert _driftsattningens_steg().get("id")


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_felmejlet_skiljer_ett_fel_i_driftsattningen() -> None:
    """Felmejlets steg läser driftsättningens utfall och skickar då `--driftsattningen`."""
    id_ = _driftsattningens_steg().get("id")
    _, steg = _steget_med(FELMEJLET)
    texten = _som_text(steg)

    assert f"steps.{id_}.outcome" in texten or f"steps.{id_}.conclusion" in texten
    assert "--driftsattningen" in texten


# --- Driftsättningen delas med deploy.yml ------------------------------------------------------


def test_synk_och_omdirigeringar_ligger_i_en_action_som_deploy_yml_ocksa_anvander() -> None:
    actions = [uses for uses in _gemensamma_actions() if SYNKEN in _actionens_text(uses)]

    assert actions, "ingen action med synken används av både publicera.yml och deploy.yml"
    assert SKRIV_OMDIRIGERINGAR in _actionens_text(actions[0])


@pytest.mark.parametrize("fil", [PUBLICERA, DEPLOY], ids=["publicera", "deploy"])
def test_synken_kors_bara_i_den_gemensamma_actionen(fil: Path) -> None:
    """Arbetsflödena kopierar inte synken (ägarens beslut 2026-12-27)."""
    egna_kommandon = [str(steg.get("run", "")) for _, steg in _stegen_med_jobb_i(fil)]

    assert [kommando for kommando in egna_kommandon if SYNKEN in kommando] == []


@pytest.mark.parametrize("stack", ["DjPiggvarSite", "DjPiggvarTestSite"])
def test_publiceringen_driftsatter_till_produktionen_eller_testmiljon(stack: str) -> None:
    assert stack in PUBLICERA.read_text(encoding="utf-8")


def test_indexnow_far_besked_efter_synken() -> None:
    assert _forsta_kommandot_med((INDEXNOW,)) > _forsta_kommandot_med((SYNKEN,))


# --- Bildcachen (T102, T111, research R20 *Ändring 2026-12-28*) ----------------------------------


def _ar_actions_cache(steg: dict[str, Any]) -> bool:
    """`actions/cache`, som återställer cachen i steget och sparar den när jobbet är klart."""
    return str(steg.get("uses", "")).split("@")[0] == "actions/cache"


def _platsen_for(stegen: list[dict[str, Any]], villkor: Any) -> int:
    platser = [plats for plats, steg in enumerate(stegen) if villkor(steg)]
    assert platser, "inget steg uppfyller villkoret"
    return platser[0]


def _ar_byggsteget(steg: dict[str, Any]) -> bool:
    return any(text in str(steg.get("run")) for text in BYGGET_MED_SANITY)


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_bildcachen_sparas_med_actions_cache() -> None:
    cachestegen = [steg for _, steg in _stegen_med_jobb() if _ar_actions_cache(steg)]
    sokvagarna = [str((steg.get("with") or {}).get("path", "")) for steg in cachestegen]

    assert [sokvag for sokvag in sokvagarna if str(bygg.BILDCACHEN) in sokvag], sokvagarna


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_bildcachen_aterstalls_fore_bygget() -> None:
    jobb, _ = _byggsteget()
    stegen = jobb["steps"]

    assert _platsen_for(stegen, _ar_actions_cache) < _platsen_for(stegen, _ar_byggsteget)
