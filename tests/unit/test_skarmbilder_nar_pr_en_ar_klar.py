"""Skärmbilderna tas först när PR:en är klar för granskning (T463, T465, spec 002 US1 scenario
4–6, FR-026, research R66 punkt 1 och 2).

Testerna skickar en händelse till ett låtsat GitHub (`underlagskorning.py`), som kör jobben i
`ci.yml`, `granskning.yml` och `underlag.yml`, och ser vad som publicerades. De säger inte vilket
av arbetsflödena som gör det. Att en körning inte stoppar fel körning räknas ut ur grupperna i
`concurrency` (`prhandelser.py`).
"""

import sys
from dataclasses import replace
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "tests" / "unit"))

import prhandelser as pr  # noqa: E402
from prhandelser import Grupp, Handelse  # noqa: E402
from underlagskorning import CI_FLODET, EN_MALL, Github, Lage  # noqa: E402

ANDRA_ETIKETTER = ("konflikt", "granska-igen")
STADNINGEN = "städningen"

# Händelserna som ger ett publicerat underlag, och arbetsflödet som körningen hör till.
PUBLICERAR = {
    "push i klar": (pr.CI, pr.PUSH_I_KLAR),
    "push i utkast med etiketten": (pr.CI, pr.PUSH_I_UTKAST_MED_ETIKETTEN),
    "markerad som klar": (pr.GRANSKNING, pr.MARKERAD_SOM_KLAR),
    "etiketten i utkast": (pr.GRANSKNING, pr.SKARMBILDER_I_UTKAST),
}
korningarna = pytest.mark.parametrize(
    ("fil", "handelse"), PUBLICERAR.values(), ids=PUBLICERAR.keys()
)


def _publiceringar(github: Github) -> int:
    return github.antal("push refs/heads/granskning")


def _skarmbilder_fore(github: Github) -> int:
    return github.antal("skärmbilder före")


@pytest.fixture
def github(tmp_path: Path) -> Github:
    return Github(tmp_path)


# --- Scenario 4: utkast och klar --------------------------------------------------------


@pytest.mark.scenario("002", "us1_s4")
@pytest.mark.parametrize("action", ["opened", "synchronize", "reopened"])
def test_002_us1_s4_ett_utkast_utan_etiketten_ger_inga_skarmbilder(
    github: Github, action: str
) -> None:
    github.skicka(Handelse(action, utkast=True))

    assert _publiceringar(github) == 0
    assert _skarmbilder_fore(github) == 0
    assert github.kommentaren() == ""


@pytest.mark.scenario("002", "us1_s4")
@pytest.mark.parametrize("action", ["opened", "synchronize", "reopened"])
def test_002_us1_s4_en_push_till_en_klar_pr_ger_skarmbilder_som_publiceras(
    github: Github, action: str
) -> None:
    github.skicka(Handelse(action, utkast=False))

    assert _publiceringar(github) == 1
    assert _skarmbilder_fore(github) == 1


@pytest.mark.scenario("002", "us1_s4")
def test_002_us1_s4_en_pr_som_markeras_som_klar_ger_skarmbilder_som_publiceras(
    github: Github,
) -> None:
    github.skicka(pr.PUSH_I_UTKAST)
    github.skicka(pr.MARKERAD_SOM_KLAR)

    assert _publiceringar(github) == 1
    assert _skarmbilder_fore(github) == 1


@pytest.mark.scenario("002", "us1_s4")
def test_002_us1_s4_en_push_till_main_publicerar_inget(github: Github) -> None:
    github.skicka(pr.PUSH_TILL_MAIN)

    assert _publiceringar(github) == 0
    assert _skarmbilder_fore(github) == 0


@pytest.mark.scenario("002", "us1_s4")
def test_002_us1_s4_en_ny_push_avbryter_den_aldre_korningen_for_samma_pr() -> None:
    nya = pr.flodets_grupper(pr.CI, pr.PUSH_I_KLAR)

    assert pr.stoppar(nya, pr.publiceringens_grupper(pr.CI, pr.PUSH_I_KLAR))


@pytest.mark.scenario("002", "us1_s4")
@korningarna
def test_002_us1_s4_en_annan_pr_paverkar_inte_publiceringen(fil: Path, handelse: Handelse) -> None:
    den_andra = pr.publiceringens_grupper(fil, replace(handelse, pr=273))

    assert not pr.delar_grupp(den_andra, pr.publiceringens_grupper(fil, handelse))


@pytest.mark.scenario("002", "us1_s4")
@korningarna
def test_002_us1_s4_en_korning_vantar_inte_pa_sin_egen_grupp(fil: Path, handelse: Handelse) -> None:
    """GitHub avbryter en körning där `underlag.yml` och arbetsflödet som anropar det har samma
    grupp."""
    namnen = [grupp.namn for grupp in pr.publiceringens_grupper(fil, handelse)]

    assert len(namnen) == len(set(namnen)), namnen


# --- Scenario 4: en stängd PR -----------------------------------------------------------


@pytest.mark.scenario("002", "us1_s4")
@pytest.mark.parametrize("utkast", [True, False], ids=["utkast", "klar"])
@pytest.mark.parametrize("etiketter", [(), (pr.SKARMBILDER,)], ids=["utan etikett", "etiketten"])
def test_002_us1_s4_en_stangd_pr_stadas_och_ger_inga_skarmbilder(
    github: Github, utkast: bool, etiketter: tuple[str, ...]
) -> None:
    resultaten = github.skicka(Handelse("closed", utkast, etiketter))

    assert resultaten["granskning.yml"]["stadning"] == "success"
    assert _publiceringar(github) == 0
    assert _skarmbilder_fore(github) == 0


@pytest.mark.scenario("002", "us1_s4")
@pytest.mark.parametrize("andrad", [EN_MALL, CI_FLODET])
def test_002_us1_s4_stadningen_tar_bort_bilderna_som_ci_publicerade(
    tmp_path: Path, andrad: str
) -> None:
    github = Github(tmp_path, Lage(andrad=andrad))
    github.skicka(pr.PUSH_I_KLAR)
    assert github.publicerade_filer()

    github.skicka(pr.STANGD)

    assert github.publicerade_filer() == {}


@pytest.mark.scenario("002", "us1_s4")
@korningarna
def test_002_us1_s4_stadningen_och_publiceringen_kors_inte_samtidigt(
    fil: Path, handelse: Handelse
) -> None:
    """Annars kan bilderna publiceras efter städningen. Städningen avbryter publiceringen eller
    väntar på den."""
    stangd = pr.stadningens_grupper(replace(handelse, action="closed", etikett=""))

    assert pr.delar_grupp(stangd, pr.publiceringens_grupper(fil, handelse))


@pytest.mark.scenario("002", "us1_s4")
def test_002_us1_s4_en_publicering_i_ci_avbryter_inte_stadningen() -> None:
    """CI avbryts inte när PR:en stängs, så publiceringen kan börja medan städningen pågår."""
    publiceringen = pr.publiceringens_grupper(pr.CI, pr.PUSH_I_KLAR)

    assert not pr.stoppar(publiceringen, pr.stadningens_grupper(pr.STANGD))


@pytest.mark.scenario("002", "us1_s4")
def test_002_us1_s4_ci_publicerar_inget_nar_pr_en_har_stangts_under_tiden(github: Github) -> None:
    github.stang_pr_en_under_tiden()
    github.skicka(pr.PUSH_I_KLAR)

    assert github.antal("e2e") == 1
    assert github.publicerade_filer() == {}


# --- Scenario 5: etiketten skärmbilder i ett utkast -------------------------------------


@pytest.mark.scenario("002", "us1_s5")
def test_002_us1_s5_etiketten_ger_skarmbilder_i_ett_utkast_en_gang(github: Github) -> None:
    github.skicka(pr.PUSH_I_UTKAST)
    github.skicka(pr.SKARMBILDER_I_UTKAST)
    assert _publiceringar(github) == 1
    assert github.etiketterna() == []

    github.skicka(pr.PUSH_I_UTKAST)
    assert _publiceringar(github) == 1


@pytest.mark.scenario("002", "us1_s5")
def test_002_us1_s5_en_push_med_etiketten_kvar_ger_skarmbilderna(github: Github) -> None:
    github.skicka(pr.PUSH_I_UTKAST_MED_ETIKETTEN)

    assert _publiceringar(github) == 1
    assert github.etiketterna() == []


@pytest.mark.scenario("002", "us1_s5")
def test_002_us1_s5_nar_en_push_avbryter_ci_ar_etiketten_kvar(github: Github) -> None:
    """Etiketten sattes medan CI pågick, och en ny push avbröt CI-körningen."""
    github.skicka(pr.PUSH_I_UTKAST)
    github.andra_sajtjobbet(slutsats="cancelled", artefakterna_finns=False)

    github.skicka(pr.SKARMBILDER_I_UTKAST)

    assert _publiceringar(github) == 0
    assert github.etiketterna() == [pr.SKARMBILDER]


@pytest.mark.scenario("002", "us1_s5")
def test_002_us1_s5_etiketten_tas_bort_sist_nar_underlaget_ar_publicerat(github: Github) -> None:
    github.skicka(pr.PUSH_I_UTKAST_MED_ETIKETTEN)

    sist = [rad for rad in github.handelserna() if rad.startswith(("push", "komm", "etikett"))]
    assert sist == ["push refs/heads/granskning", "kommentar", f"etikett bort {pr.SKARMBILDER}"]


@pytest.mark.scenario("002", "us1_s5")
def test_002_us1_s5_etiketten_ar_kvar_nar_publiceringen_inte_blev_klar(tmp_path: Path) -> None:
    github = Github(tmp_path, Lage(kommentaren_fallerar=True))

    github.skicka(pr.PUSH_I_UTKAST_MED_ETIKETTEN)

    assert _publiceringar(github) == 1
    assert github.etiketterna() == [pr.SKARMBILDER]


@pytest.mark.scenario("002", "us1_s5")
def test_002_us1_s5_att_etiketten_tas_bort_startar_inget(github: Github) -> None:
    assert github.skicka(Handelse("unlabeled", utkast=True, etikett=pr.SKARMBILDER)) == {}


# --- Scenario 6: en annan etikett -------------------------------------------------------


@pytest.mark.scenario("002", "us1_s6")
@pytest.mark.parametrize("etikett", ANDRA_ETIKETTER)
@pytest.mark.parametrize(
    "handelse",
    [pr.PUSH_I_UTKAST, *(handelse for _, handelse in PUBLICERAR.values())],
    ids=["utkast", *PUBLICERAR],
)
def test_002_us1_s6_en_annan_etikett_startar_inga_skarmbilder(
    github: Github, handelse: Handelse, etikett: str
) -> None:
    resultaten = github.skicka(pr.etiketten_satts(etikett, handelse))

    jobben = [resultat for flodet in resultaten.values() for resultat in flodet.values()]
    assert set(jobben) <= {"skipped"}, resultaten


def _grupperna_som_pagar(korningen: str) -> tuple[list[Grupp], Handelse]:
    if korningen == STADNINGEN:
        return pr.stadningens_grupper(pr.STANGD), pr.STANGD
    fil, handelse = PUBLICERAR[korningen]
    return pr.publiceringens_grupper(fil, handelse), handelse


def _grupperna_for_etiketten(ny: Handelse) -> list[Grupp]:
    startade = [fil for fil in pr.FLODENA if pr.startar(fil, ny, ("src/mall.html",))]
    return [grupp for fil in startade for grupp in pr.flodets_grupper(fil, ny)]


@pytest.mark.scenario("002", "us1_s6")
@pytest.mark.parametrize("vantar", [False, True], ids=["pågår", "väntar"])
@pytest.mark.parametrize("etikett", ANDRA_ETIKETTER)
@pytest.mark.parametrize("korningen", [*PUBLICERAR, STADNINGEN])
def test_002_us1_s6_en_annan_etikett_avbryter_inte_korningen(
    korningen: str, etikett: str, vantar: bool
) -> None:
    pagar, handelse = _grupperna_som_pagar(korningen)
    nya = _grupperna_for_etiketten(pr.etiketten_satts(etikett, handelse))

    assert not pr.stoppar(nya, pagar, tidigare_vantar=vantar)
