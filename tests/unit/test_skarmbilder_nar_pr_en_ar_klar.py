"""Skärmbilderna tas först när PR:en är klar för granskning (T463, spec 002 US1 scenario 4–6,
FR-026, research R66 punkt 1).

Testerna räknar ut vad `granskning.yml` gör vid en händelse på PR:en, i stället för att jämföra
villkorens text. En `Handelse` blir kontexten `github`, och `uttryck.py` räknar ut jobbens `if`
och gruppen i `concurrency`:

- ett jobb startar när händelsen står under `types`, jobbets villkor gäller och jobben det
  väntar på har startat,
- en ny körning i samma grupp avbryter en körning som pågår när `cancel-in-progress` är sant,
  och ersätter alltid en körning som väntar i gruppen. Så gör GitHub Actions.
"""

import sys
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import pytest

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "tests" / "unit"))

import arbetsfloden  # noqa: E402
import uttryck  # noqa: E402
from driftsattningskorning import villkoret_galler  # noqa: E402

GRANSKNING = arbetsfloden.ARBETSFLODEN / "granskning.yml"
SKARMBILDER = "skärmbilder"
ANDRA_ETIKETTER = ("konflikt", "granska-igen")
TAR_BORT_EN_ETIKETT = ("--remove-label", "DELETE")
PUBLICERAR = ("git push", "gh pr comment")


@dataclass(frozen=True)
class Handelse:
    """En händelse på PR:en. `etiketter` är de som sitter på PR:en när händelsen sker, och
    `etikett` är den som händelsen gäller."""

    action: str
    utkast: bool
    etiketter: tuple[str, ...] = ()
    etikett: str = ""
    pr: int = 272

    def kontext(self, korning: str = "1") -> dict[str, Any]:
        pull_request = {
            "number": self.pr,
            "draft": self.utkast,
            "labels": [{"name": namn} for namn in self.etiketter],
        }
        event = {
            "action": self.action,
            "number": self.pr,
            "label": {"name": self.etikett},
            "pull_request": pull_request,
        }
        github = {
            "event_name": "pull_request",
            "workflow": "Granskning",
            "ref": f"refs/pull/{self.pr}/merge",
            "run_id": korning,
            "event": event,
        }
        return {"github": github}


def _etiketten_satts(etikett: str, fore: Handelse) -> Handelse:
    """Etiketten sätts på PR:en så som den var vid händelsen `fore`."""
    etiketter = (*fore.etiketter, etikett)
    return replace(fore, action="labeled", etiketter=etiketter, etikett=etikett)


PUSH_I_UTKAST = Handelse("synchronize", utkast=True)
PUSH_I_UTKAST_MED_ETIKETTEN = Handelse("synchronize", utkast=True, etiketter=(SKARMBILDER,))
PUSH_I_KLAR = Handelse("synchronize", utkast=False)
MARKERAD_SOM_KLAR = Handelse("ready_for_review", utkast=False)
SKARMBILDER_I_UTKAST = _etiketten_satts(SKARMBILDER, PUSH_I_UTKAST)
STANGD = Handelse("closed", utkast=False)

GER_SKARMBILDER = {
    "push i klar": PUSH_I_KLAR,
    "markerad som klar": MARKERAD_SOM_KLAR,
    "etiketten i utkast": SKARMBILDER_I_UTKAST,
    "push i utkast med etiketten": PUSH_I_UTKAST_MED_ETIKETTEN,
}


def _handelserna(handelser: dict[str, Handelse]) -> pytest.MarkDecorator:
    return pytest.mark.parametrize("handelse", handelser.values(), ids=handelser.keys())


def _utlosande_handelser() -> list[str]:
    handelser: list[str] = arbetsfloden.utlosarna(GRANSKNING)["pull_request"]["types"]
    return handelser


def _jobbet_startar(namn: str, handelse: Handelse) -> bool:
    if handelse.action not in _utlosande_handelser():
        return False
    jobbet = arbetsfloden.jobben(GRANSKNING)[namn]
    behover = jobbet.get("needs", [])
    behover = [behover] if isinstance(behover, str) else behover
    nagot_hoppas_over = not all(_jobbet_startar(annat, handelse) for annat in behover)
    return villkoret_galler(jobbet, handelse.kontext(), misslyckat=nagot_hoppas_over)


def _jobben_som_startar(handelse: Handelse) -> set[str]:
    return {namn for namn in arbetsfloden.jobben(GRANSKNING) if _jobbet_startar(namn, handelse)}


def _stoppar(ny: Handelse, tidigare: Handelse, *, tidigare_vantar: bool = False) -> bool:
    """Om körningen för `ny` avbryter körningen för `tidigare`, som pågår eller väntar."""
    if ny.action not in _utlosande_handelser():
        return False
    concurrency = arbetsfloden.las_yaml(GRANSKNING)["concurrency"]
    nya_kontexten = ny.kontext(korning="2")
    nya_gruppen = uttryck.fyll_i(concurrency["group"], nya_kontexten)
    if nya_gruppen != uttryck.fyll_i(concurrency["group"], tidigare.kontext()):
        return False
    avbryter = uttryck.fyll_i(concurrency.get("cancel-in-progress", False), nya_kontexten)
    return tidigare_vantar or avbryter.lower() == "true"


def _publiceringens_steg() -> list[dict[str, Any]]:
    steg: list[dict[str, Any]] = arbetsfloden.jobben(GRANSKNING)["publicera"]["steps"]
    return steg


def _text(steg: dict[str, Any]) -> str:
    """Stegets kommando och miljö, också arbetsflödets, med avkodade adresser."""
    miljo = {**arbetsfloden.las_yaml(GRANSKNING).get("env", {}), **steg.get("env", {})}
    return unquote(f"{steg.get('run', '')} {miljo}")


def _tar_bort_etiketten(steg: dict[str, Any]) -> bool:
    tar_bort = any(ord_ in str(steg.get("run", "")) for ord_ in TAR_BORT_EN_ETIKETT)
    return tar_bort and SKARMBILDER in _text(steg)


def _publicerar(steg: dict[str, Any]) -> bool:
    return any(ord_ in str(steg.get("run", "")) for ord_ in PUBLICERAR)


def _platserna(villkor: Any) -> list[int]:
    return [plats for plats, steg in enumerate(_publiceringens_steg()) if villkor(steg)]


def _steget_som_tar_bort_etiketten() -> dict[str, Any]:
    platserna = _platserna(_tar_bort_etiketten)
    assert len(platserna) == 1, f"ett steg i publicera ska ta bort etiketten {SKARMBILDER}"
    return _publiceringens_steg()[platserna[0]]


# --- Scenario 4: utkast och klar --------------------------------------------------------


@pytest.mark.scenario("002", "us1_s4")
@pytest.mark.parametrize("action", ["opened", "synchronize", "reopened"])
def test_002_us1_s4_ett_utkast_utan_etiketten_ger_inga_skarmbilder(action: str) -> None:
    assert _jobben_som_startar(Handelse(action, utkast=True)) == set()


@pytest.mark.scenario("002", "us1_s4")
@_handelserna({"markerad som klar": MARKERAD_SOM_KLAR, "push därefter": PUSH_I_KLAR})
def test_002_us1_s4_en_klar_pr_ger_skarmbilder_som_publiceras(handelse: Handelse) -> None:
    assert _jobben_som_startar(handelse) == {"underlag", "publicera"}


@pytest.mark.scenario("002", "us1_s4")
def test_002_us1_s4_en_ny_push_avbryter_den_aldre_korningen_for_samma_pr() -> None:
    assert _stoppar(PUSH_I_KLAR, PUSH_I_KLAR)
    assert _stoppar(PUSH_I_KLAR, MARKERAD_SOM_KLAR)


@pytest.mark.scenario("002", "us1_s4")
def test_002_us1_s4_en_push_avbryter_inte_en_annan_pr() -> None:
    assert not _stoppar(replace(PUSH_I_KLAR, pr=273), PUSH_I_KLAR, tidigare_vantar=True)


@pytest.mark.scenario("002", "us1_s4")
@pytest.mark.parametrize("utkast", [True, False], ids=["utkast", "klar"])
@pytest.mark.parametrize("etiketter", [(), (SKARMBILDER,)], ids=["utan etikett", "med etiketten"])
def test_002_us1_s4_en_stangd_pr_stadas_och_ger_inga_skarmbilder(
    utkast: bool, etiketter: tuple[str, ...]
) -> None:
    assert _jobben_som_startar(Handelse("closed", utkast, etiketter)) == {"stadning"}


@pytest.mark.scenario("002", "us1_s4")
@_handelserna(GER_SKARMBILDER)
def test_002_us1_s4_en_stangd_pr_avbryter_skarmbilderna(handelse: Handelse) -> None:
    """Annars publiceras bilderna efter städningen."""
    assert _stoppar(replace(handelse, action="closed", etikett=""), handelse)


# --- Scenario 5: etiketten skärmbilder i ett utkast -------------------------------------


@pytest.mark.scenario("002", "us1_s5")
def test_002_us1_s5_etiketten_ger_skarmbilder_i_ett_utkast() -> None:
    assert _jobben_som_startar(SKARMBILDER_I_UTKAST) == {"underlag", "publicera"}


@pytest.mark.scenario("002", "us1_s5")
def test_002_us1_s5_en_push_som_avbryter_korningen_ger_skarmbilderna() -> None:
    assert _stoppar(PUSH_I_UTKAST_MED_ETIKETTEN, SKARMBILDER_I_UTKAST)
    assert _jobben_som_startar(PUSH_I_UTKAST_MED_ETIKETTEN) == {"underlag", "publicera"}


@pytest.mark.scenario("002", "us1_s5")
def test_002_us1_s5_etiketten_tas_bort_sist_nar_underlaget_ar_publicerat() -> None:
    _steget_som_tar_bort_etiketten()

    assert _platserna(_tar_bort_etiketten)[0] > max(_platserna(_publicerar))


@pytest.mark.scenario("002", "us1_s5")
@_handelserna(
    {
        "etiketten i utkast": SKARMBILDER_I_UTKAST,
        "push i utkast med etiketten": PUSH_I_UTKAST_MED_ETIKETTEN,
    }
)
def test_002_us1_s5_etiketten_tas_bort_ocksa_efter_en_push(handelse: Handelse) -> None:
    steget = _steget_som_tar_bort_etiketten()

    assert villkoret_galler(steget, handelse.kontext(), misslyckat=False)


@pytest.mark.scenario("002", "us1_s5")
def test_002_us1_s5_etiketten_ar_kvar_nar_publiceringen_inte_blev_klar() -> None:
    steget = _steget_som_tar_bort_etiketten()

    assert not villkoret_galler(steget, SKARMBILDER_I_UTKAST.kontext(), misslyckat=True)


@pytest.mark.scenario("002", "us1_s5")
def test_002_us1_s5_att_etiketten_tas_bort_ger_inga_nya_skarmbilder() -> None:
    borttagen = Handelse("unlabeled", utkast=True, etikett=SKARMBILDER)

    assert _jobben_som_startar(borttagen) == set()


# --- Scenario 6: en annan etikett -------------------------------------------------------


@pytest.mark.scenario("002", "us1_s6")
@pytest.mark.parametrize("etikett", ANDRA_ETIKETTER)
@_handelserna({"utkast": PUSH_I_UTKAST, **GER_SKARMBILDER})
def test_002_us1_s6_en_annan_etikett_startar_inga_skarmbilder(
    handelse: Handelse, etikett: str
) -> None:
    assert _jobben_som_startar(_etiketten_satts(etikett, handelse)) == set()


@pytest.mark.scenario("002", "us1_s6")
@pytest.mark.parametrize("vantar", [False, True], ids=["pågår", "väntar"])
@pytest.mark.parametrize("etikett", ANDRA_ETIKETTER)
@_handelserna({**GER_SKARMBILDER, "städningen": STANGD})
def test_002_us1_s6_en_annan_etikett_avbryter_inte_korningen(
    handelse: Handelse, etikett: str, vantar: bool
) -> None:
    ny = _etiketten_satts(etikett, handelse)

    assert not _stoppar(ny, handelse, tidigare_vantar=vantar)
