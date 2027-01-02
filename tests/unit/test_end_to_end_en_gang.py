"""End-to-end-testerna körs en gång per commit, och granskningsunderlaget kommer från den
körningen (T465, spec 002 US1 scenario 8–10, FR-028, research R66 punkt 2).

Testerna skickar händelserna på en PR till ett låtsat GitHub (`underlagskorning.py`) och ser hur
många gånger end-to-end-testerna kördes och vad som publicerades. Varje fil i underlaget säger
vilken körning den kommer från.
"""

import sys
from dataclasses import replace
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "tests" / "unit"))

import prhandelser as pr  # noqa: E402
from prhandelser import Handelse  # noqa: E402
from underlagskorning import CI_FLODET, INFRA, Github, Lage  # noqa: E402

CI_KORNINGEN = "901"
"""Id:t för den första körningen i ett prov."""
NAR_UNDERLAGET_BEGARS = pytest.mark.parametrize(
    "begaran",
    [pr.MARKERAD_SOM_KLAR, pr.SKARMBILDER_I_UTKAST],
    ids=["markerad som klar", "etiketten"],
)

# PR:er vars token bara får läsa, så att underlaget inte går att publicera.
BARA_LASRATT = pytest.mark.parametrize(
    "avsandaren",
    [{"fran_repo": "nagon-annan/repo"}, {"actor": "dependabot[bot]"}],
    ids=["fork", "Dependabot"],
)


def _underlaget_fran(korningen: str) -> dict[str, str]:
    """Bevisen, skärmbilderna efter och videorna från körningen, och skärmbilderna före."""
    fran_ci = f"e2e i körning {korningen}"
    return {
        "efter/bevis/us1_s3.png": fran_ci,
        "efter/sidor/start-mobil.png": fran_ci,
        "efter/video/prisforslag.webm": fran_ci,
        "fore/sidor/start-mobil.png": "skärmbilder före",
    }


def _inget_publicerades(github: Github) -> bool:
    return github.publicerade_filer() == {} and github.kommentaren() == ""


@pytest.fixture
def github(tmp_path: Path) -> Github:
    return Github(tmp_path)


# --- Scenario 8: en push till en klar PR ------------------------------------------------


@pytest.mark.scenario("002", "us1_s8")
def test_002_us1_s8_en_push_kor_testerna_en_gang_och_underlaget_kommer_darifran(
    github: Github,
) -> None:
    resultaten = github.skicka(pr.PUSH_I_KLAR)

    assert github.antal("e2e") == 1
    assert resultaten["ci.yml"]["sajt"] == "success"
    assert github.underlaget(pr.COMMITEN) == _underlaget_fran(CI_KORNINGEN)
    assert pr.COMMITEN[:7] in github.kommentaren()


@pytest.mark.scenario("002", "us1_s8")
def test_002_us1_s8_nasta_commit_far_sitt_eget_underlag(github: Github) -> None:
    github.skicka(Handelse("synchronize", utkast=False, commit=pr.EN_ANNAN_COMMIT))
    github.skicka(pr.PUSH_I_KLAR)

    assert github.antal("e2e") == 2
    assert pr.COMMITEN[:7] in github.kommentaren()
    assert github.underlaget(pr.COMMITEN) == _underlaget_fran("902")


@pytest.mark.scenario("002", "us1_s8")
def test_002_us1_s8_en_pr_som_inte_andrar_sajten_far_inget_underlag(tmp_path: Path) -> None:
    """CI hoppar över bygget och end-to-end (T191), och ska ändå bli grön."""
    github = Github(tmp_path, Lage(andrad=INFRA))

    resultaten = github.skicka(pr.PUSH_I_KLAR)

    assert github.antal("e2e") == 0
    assert _inget_publicerades(github)
    assert "failure" not in resultaten["ci.yml"].values()


@pytest.mark.scenario("002", "us1_s8")
@BARA_LASRATT
def test_002_us1_s8_en_pr_med_bara_lasratt_testas_men_far_inget_underlag(
    github: Github, avsandaren: dict[str, str]
) -> None:
    resultaten = github.skicka(replace(pr.PUSH_I_KLAR, **avsandaren))

    assert github.antal("e2e") == 1
    assert _inget_publicerades(github)
    assert "failure" not in resultaten["ci.yml"].values()
    assert github.antal("skärmbilder före") == 0


# --- Scenario 9: underlaget begärs för ett utkast ---------------------------------------


@pytest.mark.scenario("002", "us1_s9")
@NAR_UNDERLAGET_BEGARS
def test_002_us1_s9_underlaget_kommer_fran_utkastets_korning(
    github: Github, begaran: Handelse
) -> None:
    github.skicka(pr.PUSH_I_UTKAST)
    github.skicka(begaran)

    assert github.antal("e2e") == 1
    assert github.antal("push refs/heads/granskning") == 1
    assert github.underlaget(pr.COMMITEN) == _underlaget_fran(CI_KORNINGEN)


@pytest.mark.scenario("002", "us1_s9")
@NAR_UNDERLAGET_BEGARS
def test_002_us1_s9_publiceringen_vantar_pa_korningen_som_pagar(
    github: Github, begaran: Handelse
) -> None:
    github.skicka(pr.PUSH_I_UTKAST)
    github.andra_sajtjobbet(klar_efter=3)

    github.skicka(begaran)

    assert github.antal("e2e") == 1
    assert github.antal("push refs/heads/granskning") == 1
    assert github.underlaget(pr.COMMITEN) == _underlaget_fran(CI_KORNINGEN)


@pytest.mark.scenario("002", "us1_s9")
def test_002_us1_s9_publiceringen_vantar_inte_pa_de_andra_jobben_i_ci(github: Github) -> None:
    """Publiceringen är själv en del av CI-körningen, så den kan inte vänta på hela körningen."""
    github.skicka(pr.PUSH_I_UTKAST)
    github.lagg_till_ett_jobb_som_pagar()

    github.skicka(pr.MARKERAD_SOM_KLAR)

    assert github.underlaget(pr.COMMITEN) == _underlaget_fran(CI_KORNINGEN)


@pytest.mark.scenario("002", "us1_s9")
def test_002_us1_s9_samma_commit_gar_att_publicera_igen(github: Github) -> None:
    """Etiketten gav underlaget i utkastet, och sedan markeras PR:en som klar utan en ny push.
    Bilderna är desamma, och det får inte fälla publiceringen."""
    github.skicka(pr.PUSH_I_UTKAST)
    github.skicka(pr.SKARMBILDER_I_UTKAST)

    resultaten = github.skicka(pr.MARKERAD_SOM_KLAR)

    assert "failure" not in resultaten["granskning.yml"].values()
    assert github.antal("e2e") == 1
    assert github.underlaget(pr.COMMITEN) == _underlaget_fran(CI_KORNINGEN)


@pytest.mark.scenario("002", "us1_s9")
@NAR_UNDERLAGET_BEGARS
def test_002_us1_s9_en_pr_som_bara_andrar_ci_far_underlaget(
    tmp_path: Path, begaran: Handelse
) -> None:
    """CI kör end-to-end för en sådan PR, så underlaget finns att publicera."""
    github = Github(tmp_path, Lage(andrad=CI_FLODET))
    github.skicka(pr.PUSH_I_UTKAST)

    github.skicka(begaran)

    assert github.antal("e2e") == 1
    assert github.underlaget(pr.COMMITEN) == _underlaget_fran(CI_KORNINGEN)


@pytest.mark.scenario("002", "us1_s9")
@NAR_UNDERLAGET_BEGARS
@BARA_LASRATT
def test_002_us1_s9_en_pr_med_bara_lasratt_far_inget_underlag_nar_det_begars(
    github: Github, begaran: Handelse, avsandaren: dict[str, str]
) -> None:
    github.skicka(replace(pr.PUSH_I_UTKAST, **avsandaren))

    resultaten = github.skicka(replace(begaran, **avsandaren))

    assert github.antal("e2e") == 1
    assert _inget_publicerades(github)
    assert "failure" not in resultaten["granskning.yml"].values()
    assert github.antal("skärmbilder före") == 0


# --- Scenario 10: inget underlag att publicera ------------------------------------------


@pytest.mark.scenario("002", "us1_s10")
def test_002_us1_s10_fallerade_tester_i_ci_publicerar_inget(tmp_path: Path) -> None:
    github = Github(tmp_path, Lage(e2e_fallerar=True))

    resultaten = github.skicka(pr.PUSH_I_KLAR)

    assert resultaten["ci.yml"]["sajt"] == "failure"
    assert _inget_publicerades(github)


@pytest.mark.scenario("002", "us1_s10")
@NAR_UNDERLAGET_BEGARS
def test_002_us1_s10_fallerade_tester_i_utkastet_publicerar_inget(
    tmp_path: Path, begaran: Handelse
) -> None:
    github = Github(tmp_path, Lage(e2e_fallerar=True))
    github.skicka(pr.PUSH_I_UTKAST)

    github.skicka(begaran)

    assert github.antal("e2e") == 1
    assert _inget_publicerades(github)


@pytest.mark.scenario("002", "us1_s10")
def test_002_us1_s10_en_korning_utan_underlag_publicerar_inget(github: Github) -> None:
    github.skicka(pr.PUSH_I_UTKAST)
    github.andra_sajtjobbet(artefakterna_finns=False)

    github.skicka(pr.MARKERAD_SOM_KLAR)

    assert github.antal("e2e") == 1
    assert _inget_publicerades(github)


@pytest.mark.scenario("002", "us1_s10")
def test_002_us1_s10_en_annan_commits_underlag_anvands_aldrig(github: Github) -> None:
    github.skicka(Handelse("synchronize", utkast=True, commit=pr.EN_ANNAN_COMMIT))

    github.skicka(pr.MARKERAD_SOM_KLAR)

    assert github.antal("e2e") == 1
    assert _inget_publicerades(github)


@pytest.mark.scenario("002", "us1_s10")
def test_002_us1_s10_commitens_egen_korning_valjs_nar_en_annan_commits_ar_nyare(
    github: Github,
) -> None:
    github.skicka(pr.PUSH_I_UTKAST)
    github.skicka(Handelse("synchronize", utkast=True, commit=pr.EN_ANNAN_COMMIT))

    github.skicka(pr.MARKERAD_SOM_KLAR)

    assert github.underlaget(pr.COMMITEN) == _underlaget_fran(CI_KORNINGEN)
