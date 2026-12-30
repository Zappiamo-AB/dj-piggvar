"""Driftsättningen bygger från Sanity, med reserv, och har en kö per sajt (T382, T409, US4,
FR-029, research R61).

Testerna kör jobben `test` och `produktion` i `deploy.yml` och jobbet `publicera` i
`publicera.yml` med låtsade kommandon (`driftsattningskorning.py`), så att de prövar vad jobben
gör och inte hur stegen är skrivna:

- `scripts/bygg_med_reserv.sh` får projektet för sitt steg och reservens fil, och lämnar källan
  `sanity`, `reserv`, `ingen` eller `ogonblicksbild`. Skriptet prövas i
  `test_bygg_med_reserv.py`.
- Vid `ingen` driftsätts CDK-stackarna, men synken, omdirigeringarna och IndexNow hoppas över,
  och jobbet `resultat` blir rött sist.
- Reserven sparas bara efter en lyckad synk av ett bygge från Sanity. En reserv som inte går att
  hämta stoppar inte driftsättningen.
- En publicering använder aldrig reserven (R61 punkt 9).

Köerna och utcheckningarna läses ur arbetsflödenas YAML.
"""

import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.ingangar import bygg

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "tests" / "unit"))

import arbetsfloden  # noqa: E402
import uttryck  # noqa: E402
from driftsattningskorning import (  # noqa: E402
    RESERVENS_BUCKET,
    VARIABLERNA,
    Jobb,
    Plan,
    Resultat,
    kor_jobbet,
    villkoret_galler,
)

DEPLOY = arbetsfloden.ARBETSFLODEN / "deploy.yml"
PUBLICERA = arbetsfloden.ARBETSFLODEN / "publicera.yml"
STEGEN = ("test", "produktion")
STEGETS_STACK = {"test": "DjPiggvarTestSite", "produktion": "DjPiggvarSite"}
STEGETS_CDK = {
    "test": ("DjPiggvarTestApi", "DjPiggvarTestSite", "DjPiggvarDrift", "DjPiggvarDoman"),
    "produktion": ("DjPiggvarApi", "DjPiggvarSite"),
}
STEGETS_PROJEKT = {"test": "projekt-test", "produktion": "projekt-produktion"}
STEGETS_MOTTAGARE = {"test": "test@exempel.se", "produktion": "produktion@exempel.se"}
SYNKEN = "synka_sajt.sh"
BYGGET = "bygg_med_reserv.sh"
FELMEJLET = "publiceringsfel.py"
OMDIRIGERINGARNA = "cloudfront-keyvaluestore"
INDEXNOW = "indexnow.py skicka"
MAIN = {"main", "refs/heads/main", "${{ github.event.repository.default_branch }}"}

UTAN_RATT_ATT_LASA_STACKEN = Plan(fallerar=(("describe-stacks", "DjPiggvarDrift"),))
UTAN_BUCKET = Plan(reservens_bucket="", reserven_finns=False)
UTAN_FIL = Plan(reserven_finns=False)
UPPLADDNINGEN_FALLERAR = Plan(fallerar=(("aws s3 cp build/sanity-svaret.json",),))
RESERVEN_SAKNAS = {
    "utan_ratt_att_lasa_stacken": UTAN_RATT_ATT_LASA_STACKEN,
    "utan_bucket": UTAN_BUCKET,
    "utan_fil": UTAN_FIL,
}

Kor = Callable[[str, Plan], Resultat]
stegen = pytest.mark.parametrize("steget", STEGEN)


@pytest.fixture(scope="module")
def kor(tmp_path_factory: pytest.TempPathFactory) -> Kor:
    """Kör ett jobb i deploy.yml. Samma jobb och plan körs bara en gång."""
    klara: dict[tuple[str, Plan], Resultat] = {}

    def _kor(jobbet: str, plan: Plan) -> Resultat:
        nyckel = (jobbet, plan)
        if nyckel not in klara:
            katalog = tmp_path_factory.mktemp(jobbet)
            klara[nyckel] = kor_jobbet(Jobb(DEPLOY, jobbet), katalog, plan=plan)
        return klara[nyckel]

    return _kor


# --- Bygget och projektet ---


@stegen
def test_steget_byggs_fran_sitt_eget_projekt(steget: str, kor: Kor) -> None:
    """Teststeget från testprojektet och produktionen från produktionsprojektet (punkt 1)."""
    (bygget,) = kor(steget, Plan()).med(BYGGET)

    assert bygget.projekt_id == STEGETS_PROJEKT[steget]


@stegen
def test_utan_variabeln_ar_projektet_tomt(steget: str, tmp_path: Path) -> None:
    """Då bygger skriptet från ögonblicksbilden, och aldrig från det andra stegets projekt."""
    variabeln = f"SANITY_PROJEKT_ID_{steget.upper()}"
    variabler = {**VARIABLERNA, variabeln: ""}
    plan = Plan(kallan="ogonblicksbild")

    korningen = kor_jobbet(Jobb(DEPLOY, steget), tmp_path / "jobb", plan=plan, vars=variabler)

    (bygget,) = korningen.med(BYGGET)
    assert bygget.projekt_id == ""


@stegen
def test_bygget_far_den_sparade_reserven(steget: str, kor: Kor) -> None:
    korningen = kor(steget, Plan())
    hamtningen = korningen.platsen("aws", RESERVENS_BUCKET, f"{steget}/sanity-svaret.json")
    (bygget,) = korningen.med(BYGGET)

    assert hamtningen < korningen.platsen(BYGGET)
    assert bygget.filen_finns


@stegen
def test_bildcachen_aterstalls_fore_bygget(steget: str) -> None:
    """Bilderna hämtas som vanligt från bildcachen eller Sanity (punkt 4)."""
    jobbets_steg = arbetsfloden.jobben(DEPLOY)[steget]["steps"]
    cachen = [
        nr
        for nr, steg in enumerate(jobbets_steg)
        if str(steg.get("uses", "")).startswith("actions/cache@")
        and str(bygg.BILDCACHEN) in str(steg["with"]["path"])
    ]
    bygget = [nr for nr, steg in enumerate(jobbets_steg) if BYGGET in str(steg.get("run"))]

    assert cachen, "jobbet återställer inte bildcachen"
    assert cachen[0] < bygget[0]


# --- En driftsättning som går bra ---


@stegen
@pytest.mark.parametrize("kallan", ["sanity", "reserv", "ogonblicksbild"])
def test_sajten_synkas_nar_en_kalla_fungerar(steget: str, kallan: str, kor: Kor) -> None:
    korningen = kor(steget, Plan(kallan=kallan))

    assert korningen.lyckades
    assert len(korningen.med(SYNKEN, STEGETS_STACK[steget])) == 1
    assert korningen.med(OMDIRIGERINGARNA)


def test_produktionen_ger_besked_till_indexnow_efter_synken(kor: Kor) -> None:
    korningen = kor("produktion", Plan())

    assert korningen.platsen(SYNKEN) < korningen.platsen(INDEXNOW)


def test_teststeget_ger_inget_besked_till_indexnow(kor: Kor) -> None:
    assert kor("test", Plan()).med(INDEXNOW) == []


@pytest.mark.parametrize("kallan", ["sanity", "ingen"])
def test_roktesterna_mot_teststeget_stoppar_produktionen(kallan: str, kor: Kor) -> None:
    """Produktionen väntar på jobbet `test`, som röktesterna fäller (punkt 3)."""
    plan = Plan(kallan=kallan, fallerar=(("tests/smoke",),))
    produktionen = arbetsfloden.jobben(DEPLOY)["produktion"]

    assert not kor("test", plan).lyckades
    assert produktionen["needs"] in ("test", ["test"])
    assert not villkoret_galler(produktionen, {"vars": VARIABLERNA}, misslyckat=True)


# --- Ingen källa fungerar ---


@stegen
def test_ingen_driftsatter_cdk_stackarna(steget: str, kor: Kor) -> None:
    """Servern når ut också när inget innehåll fungerar (punkt 2)."""
    korningen = kor(steget, Plan(kallan="ingen"))

    assert len(korningen.med("npx", "cdk deploy", *STEGETS_CDK[steget])) == 1


@stegen
@pytest.mark.parametrize("det_som_hoppas_over", [SYNKEN, OMDIRIGERINGARNA, INDEXNOW])
def test_ingen_ror_inte_sajten(steget: str, det_som_hoppas_over: str, kor: Kor) -> None:
    korningen = kor(steget, Plan(kallan="ingen"))

    assert korningen.med(BYGGET)
    assert korningen.med(det_som_hoppas_over) == []


@stegen
def test_ingen_faller_inte_jobbet(steget: str, kor: Kor) -> None:
    """Ett trasigt testinnehåll hindrar inte produktionen. Körningen blir röd i `resultat`."""
    assert kor(steget, Plan(kallan="ingen")).lyckades


@stegen
def test_jobbet_lamnar_kallan_till_resultatet(steget: str, kor: Kor) -> None:
    assert "ingen" in kor(steget, Plan(kallan="ingen")).utdata.values()


def _resultatet_ar_rott(kor: Kor, katalog: Path, test: str, produktion: str) -> bool:
    """Om jobbet `resultat` körs och fallerar efter de två jobben med källorna."""
    kallorna = {"test": test, "produktion": produktion}
    behover = {
        jobbet: {"result": "success", "outputs": kor(jobbet, Plan(kallan=kallan)).utdata}
        for jobbet, kallan in kallorna.items()
    }
    jobben = arbetsfloden.jobben(DEPLOY)
    assert "resultat" in jobben, f"deploy.yml har inget jobb resultat: {list(jobben)}"
    kontext = {"vars": VARIABLERNA, "needs": behover}
    if not villkoret_galler(jobben["resultat"], kontext, misslyckat=False):
        return False
    return not kor_jobbet(Jobb(DEPLOY, "resultat"), katalog, plan=Plan(), needs=behover).lyckades


@pytest.mark.parametrize(
    ("test", "produktion"), [("ingen", "sanity"), ("sanity", "ingen"), ("ingen", "ingen")]
)
def test_resultatet_ar_rott_nar_ett_steg_fick_ingen(
    test: str, produktion: str, kor: Kor, tmp_path: Path
) -> None:
    assert _resultatet_ar_rott(kor, tmp_path / "resultat", test, produktion)


@pytest.mark.parametrize(
    ("test", "produktion"),
    [("sanity", "sanity"), ("reserv", "reserv"), ("sanity", "ogonblicksbild")],
)
def test_resultatet_ar_inte_rott_nar_bada_sajterna_synkades(
    test: str, produktion: str, kor: Kor, tmp_path: Path
) -> None:
    assert not _resultatet_ar_rott(kor, tmp_path / "resultat", test, produktion)


def test_resultatet_vantar_pa_bada_stegen() -> None:
    assert set(arbetsfloden.jobben(DEPLOY)["resultat"]["needs"]) == set(STEGEN)


# --- Felmejlet ---


@stegen
@pytest.mark.parametrize("kallan", ["reserv", "ingen"])
def test_felmejlet_sager_vilken_reserv_som_anvandes(steget: str, kallan: str, kor: Kor) -> None:
    (mejlet,) = kor(steget, Plan(kallan=kallan)).med(FELMEJLET)

    assert f"--reserv {kallan}" in mejlet.text()
    assert mejlet.mottagare == STEGETS_MOTTAGARE[steget]


@stegen
@pytest.mark.parametrize("kallan", ["sanity", "ogonblicksbild"])
def test_inget_felmejl_nar_det_senaste_innehallet_fungerar(
    steget: str, kallan: str, kor: Kor
) -> None:
    korningen = kor(steget, Plan(kallan=kallan))

    assert korningen.med(BYGGET)
    assert korningen.med(FELMEJLET) == []


def test_testets_felmejl_gar_aldrig_till_produktionens_mottagare(tmp_path: Path) -> None:
    variabler = {**VARIABLERNA, "PUBLICERING_MOTTAGARE_TEST": ""}
    plan = Plan(kallan="reserv")

    korningen = kor_jobbet(Jobb(DEPLOY, "test"), tmp_path / "jobb", plan=plan, vars=variabler)

    assert [mejl.mottagare for mejl in korningen.med(FELMEJLET)] == [""]


@stegen
@pytest.mark.parametrize("kallan", ["reserv", "ingen"])
def test_ett_felmejl_som_inte_gar_ivag_stoppar_inte_driftsattningen(
    steget: str, kallan: str, kor: Kor
) -> None:
    """Annars hindrar ett trasigt testinnehåll produktionen, till exempel när
    `PUBLICERING_MOTTAGARE_TEST` saknas."""
    korningen = kor(steget, Plan(kallan=kallan, fallerar=((FELMEJLET,),)))

    assert korningen.med(FELMEJLET)
    assert korningen.lyckades


# --- Reserven sparas ---


@stegen
def test_reserven_sparas_efter_synken_fran_sanity(steget: str, kor: Kor) -> None:
    korningen = kor(steget, Plan())
    (sparad,) = korningen.sparade_reserver()

    assert f"{steget}/sanity-svaret.json" in sparad.text()
    assert RESERVENS_BUCKET in sparad.text()
    assert korningen.platsen(SYNKEN) < korningen.handelser.index(sparad)


@stegen
@pytest.mark.parametrize("kallan", ["reserv", "ingen", "ogonblicksbild"])
def test_reserven_skrivs_inte_over_nar_bygget_inte_kom_fran_sanity(
    steget: str, kallan: str, kor: Kor
) -> None:
    korningen = kor(steget, Plan(kallan=kallan))

    assert korningen.med(BYGGET)
    assert korningen.sparade_reserver() == []


@stegen
def test_reserven_sparas_inte_nar_synken_fallerar(steget: str, kor: Kor) -> None:
    korningen = kor(steget, Plan(fallerar=((SYNKEN,),)))

    assert korningen.med(SYNKEN)
    assert not korningen.lyckades
    assert korningen.sparade_reserver() == []


@stegen
def test_en_reserv_som_inte_gar_att_spara_faller_inte_steget(steget: str, kor: Kor) -> None:
    """Sajten är redan synkad, och den förra reserven ligger kvar."""
    korningen = kor(steget, UPPLADDNINGEN_FALLERAR)

    assert korningen.sparade_reserver()
    assert korningen.lyckades


# --- Reserven går inte att hämta ---


@stegen
@pytest.mark.parametrize("planen", RESERVEN_SAKNAS.values(), ids=RESERVEN_SAKNAS.keys())
def test_driftsattningen_fortsatter_utan_reserv(steget: str, planen: Plan, kor: Kor) -> None:
    """Punkt 5: saknas bucketen eller filen fortsätter driftsättningen utan reserv."""
    korningen = kor(steget, planen)
    (bygget,) = korningen.med(BYGGET)

    assert not bygget.filen_finns
    assert korningen.med(SYNKEN)
    assert korningen.lyckades


@stegen
def test_ingen_driftsatter_servern_ocksa_utan_reserv(steget: str, kor: Kor) -> None:
    korningen = kor(steget, replace(UTAN_RATT_ATT_LASA_STACKEN, kallan="ingen"))

    assert korningen.med("cdk deploy", *STEGETS_CDK[steget])
    assert korningen.lyckades


# --- Publiceringen (R61 punkt 5, 8 och 9) ---

BYGGET_FRAN_SANITY = ("--innehall", "sanity")
KONTROLLERNA = {
    "bygget": BYGGET_FRAN_SANITY,
    "sajttesterna": ("pytest", "tests/sajt"),
    "lighthouse": ("lhci",),
}
miljoerna = pytest.mark.parametrize("miljo", STEGEN)


def _publicera(miljo: str, katalog: Path, plan: Plan) -> Resultat:
    projektet = {"projekt": {"result": "success", "outputs": {"id": STEGETS_PROJEKT[miljo]}}}
    indata = {"miljo": miljo}
    return kor_jobbet(
        Jobb(PUBLICERA, "publicera"), katalog / "jobb", plan=plan, needs=projektet, inputs=indata
    )


@miljoerna
def test_publiceringen_sparar_reserven_efter_synken(miljo: str, tmp_path: Path) -> None:
    korningen = _publicera(miljo, tmp_path, Plan())
    (sparad,) = korningen.sparade_reserver()

    assert korningen.lyckades
    assert f"{miljo}/sanity-svaret.json" in sparad.text()
    assert korningen.platsen(SYNKEN) < korningen.handelser.index(sparad)


@pytest.mark.parametrize(
    "planen", [UTAN_RATT_ATT_LASA_STACKEN, UTAN_BUCKET], ids=["ratt", "bucket"]
)
def test_publiceringen_lyckas_utan_reservens_bucket(planen: Plan, tmp_path: Path) -> None:
    korningen = _publicera("test", tmp_path, planen)

    assert korningen.med(SYNKEN)
    assert korningen.lyckades


@miljoerna
def test_en_reserv_som_inte_gar_att_spara_faller_inte_publiceringen(
    miljo: str, tmp_path: Path
) -> None:
    korningen = _publicera(miljo, tmp_path, UPPLADDNINGEN_FALLERAR)

    assert korningen.sparade_reserver()
    assert korningen.lyckades
    assert korningen.med(FELMEJLET) == []


@pytest.mark.scenario("001", "us4_s5")
@miljoerna
@pytest.mark.parametrize("kontrollen", KONTROLLERNA.values(), ids=KONTROLLERNA.keys())
def test_us4_s5_en_publicering_anvander_aldrig_reserven(
    miljo: str, kontrollen: tuple[str, ...], tmp_path: Path
) -> None:
    """Fungerar innehållet inte ligger föregående version kvar, och reserven rörs inte."""
    korningen = _publicera(miljo, tmp_path, Plan(fallerar=(kontrollen,)))
    (mejlet,) = korningen.med(FELMEJLET)

    assert not korningen.lyckades
    assert "--reserv" not in mejlet.text()
    assert korningen.med(SYNKEN) == []
    assert korningen.med(BYGGET) == []
    assert korningen.med("aws", "sanity-svaret.json") == []


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize("kommandot", ["playwright install", "lhci"], ids=["chromium", "sidorna"])
def test_us4_s5_felmejlet_namnger_lighthouse_nar_skriptet_fallerar(
    kommandot: str, tmp_path: Path
) -> None:
    """Steget kör `scripts/lighthouse.sh`, som också installerar Chromium."""
    korningen = _publicera("test", tmp_path, Plan(fallerar=((kommandot,),)))
    (mejlet,) = korningen.med(FELMEJLET)

    assert "--steg Lighthouse på en sida per sidtyp" in mejlet.text()
    assert korningen.med(SYNKEN) == []


# --- En kö per sajt (R61 punkt 6 och 7) ---


def _jobbets_ko(fil: Path, jobbet: str, miljo: str = "") -> dict[str, Any]:
    """Jobbets kö med gruppen uträknad. GitHub har inte `env` i jobbets `concurrency`."""
    kon = dict(arbetsfloden.jobben(fil)[jobbet].get("concurrency") or {})
    assert kon, f"jobbet {jobbet} i {fil.name} har ingen kö"
    kontext = {"inputs": {"miljo": miljo}, "vars": VARIABLERNA}
    return {**kon, "group": uttryck.fyll_i(kon["group"], kontext)}


SAJTENS_JOBB = {
    "driftsattning_test": (DEPLOY, "test", "", "sajten-test"),
    "driftsattning_produktion": (DEPLOY, "produktion", "", "sajten-produktion"),
    "publicering_test": (PUBLICERA, "publicera", "test", "sajten-test"),
    "publicering_produktion": (PUBLICERA, "publicera", "produktion", "sajten-produktion"),
    "publicering_natten": (PUBLICERA, "publicera", "", "sajten-produktion"),
}


@pytest.mark.parametrize(
    ("fil", "jobbet", "miljo", "gruppen"), SAJTENS_JOBB.values(), ids=SAJTENS_JOBB.keys()
)
def test_jobben_som_skriver_till_en_sajt_delar_ko(
    fil: Path, jobbet: str, miljo: str, gruppen: str
) -> None:
    kon = _jobbets_ko(fil, jobbet, miljo)

    assert kon["group"] == gruppen
    assert kon.get("queue") == "max"
    assert not kon.get("cancel-in-progress", False)


@pytest.mark.parametrize(
    ("fil", "gruppen"),
    [(DEPLOY, "driftsattning"), (PUBLICERA, "publicera-produktion")],
    ids=["deploy", "publicera"],
)
def test_arbetsflodets_egen_grupp_behaller_bara_den_senaste_vantande(
    fil: Path, gruppen: str
) -> None:
    flodets = arbetsfloden.las_yaml(fil)["concurrency"]

    assert uttryck.fyll_i(flodets["group"], {"inputs": {"miljo": ""}}) == gruppen
    assert flodets.get("queue", "single") == "single"
    assert not flodets.get("cancel-in-progress", False)


# --- Utcheckningarna ---


def _utcheckningen(fil: Path, jobbet: str) -> dict[str, Any]:
    (steget,) = [
        steg
        for steg in arbetsfloden.jobben(fil)[jobbet]["steps"]
        if str(steg.get("uses", "")).startswith("actions/checkout@")
    ]
    installningar: dict[str, Any] = steget["with"]
    return installningar


@stegen
def test_steget_hamtar_hela_historiken(steget: str) -> None:
    """Bygget läser prisreglernas datum ur gitloggen (research R54 punkt 5)."""
    assert _utcheckningen(DEPLOY, steget)["fetch-depth"] == 0


def test_publiceringen_hamtar_main_nar_jobbet_startar() -> None:
    """Annars lägger en publicering som har väntat tillbaka den äldre koden (punkt 8)."""
    assert _utcheckningen(PUBLICERA, "publicera").get("ref") in MAIN
