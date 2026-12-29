"""Testerna mot testmiljön stannar direkt när publiceringen har fallerat (T402, issue #217,
spec 002 research R60 punkt 7).

Medan testerna väntar på en ändring på sajten läser de körningarna av `publicera.yml` sedan
ändringen. Här provas väntan utan nät, med svar i samma form som från GitHub Actions API.
"""

import sys
import urllib.error
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.message import Message
from http.client import IncompleteRead, RemoteDisconnected
from pathlib import Path
from typing import Any

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sanity"))

from korningar import ARBETSFLODETS_NAMN, Actions, Publicering, PubliceringenFallerade

SEDAN = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
TITEL = "Publicering till test"
UTAN_RUN_NAME = "Publicering"
"""Titeln medan körningen står i kö. Först sedan får den sitt `run-name`, med miljön."""
PUBLICERA = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "publicera.yml"

Rad = dict[str, Any]


def _korning(id_: int, status: str, slutsats: str | None = None, **andring: str) -> Rad:
    """En körning i svaret från Actions API, skapad `id_` minuter efter ändringen."""
    return {
        "id": id_,
        "status": status,
        "conclusion": slutsats,
        "created_at": f"2026-12-28T12:{id_:02}:00Z",
        "html_url": f"https://github.com/exempel/actions/runs/{id_}",
        "display_title": TITEL,
        **andring,
    }


def _fallerad(id_: int, slutsats: str = "failure", **andring: str) -> Rad:
    return _korning(id_, "completed", slutsats, **andring)


def _avbruten(id_: int) -> Rad:
    return _korning(id_, "completed", "cancelled")


@dataclass(frozen=True)
class ActionsUtanNat(Actions):
    """Ger körningarna i `rader`, den senaste först som GitHub, och sparar frågorna."""

    rader: list[Rad]
    fragor: list[dict[str, str] | None] = field(default_factory=list)

    def _hamta(self, sokvag: str, parametrar: dict[str, str] | None = None) -> Any:
        self.fragor.append(parametrar)
        return {"workflow_runs": list(reversed(self.rader))}


def _syns_vid_forsok(nummer: int) -> Callable[[], bool]:
    """Ett villkor som blir sant vid försöket med det numret, som en ändring på sajten."""
    svaren = iter([False] * (nummer - 1) + [True])
    return lambda: next(svaren)


def _vanta(rader: list[Rad], villkor: Callable[[], bool], sekunder: float = 60) -> None:
    publicering = Publicering(ActionsUtanNat("exempel/repo", "token", rader), SEDAN, TITEL)
    publicering.vanta_tills(villkor, sekunder, intervall=0)


@pytest.mark.parametrize("slutsats", ["failure", "timed_out", "startup_failure"])
def test_en_fallerad_publicering_stoppar_vantan_med_lank_till_korningen(slutsats: str) -> None:
    with pytest.raises(PubliceringenFallerade, match=r"/exempel/actions/runs/1$"):
        _vanta([_fallerad(1, slutsats)], lambda: False)


def test_en_avbruten_korning_efter_den_fallerade_raknas_inte() -> None:
    with pytest.raises(PubliceringenFallerade, match=r"runs/1$"):
        _vanta([_fallerad(1), _avbruten(2)], lambda: False)


def test_felet_lankar_till_den_senaste_fallerade_korningen() -> None:
    with pytest.raises(PubliceringenFallerade, match=r"runs/2$"):
        _vanta([_fallerad(1), _fallerad(2)], lambda: False)


@pytest.mark.parametrize(
    "rader",
    [
        pytest.param([], id="ingen_korning_an"),
        pytest.param([_avbruten(1)], id="bara_en_avbruten"),
        pytest.param([_korning(1, "in_progress")], id="pagar"),
        pytest.param([_korning(1, "completed", "success")], id="lyckad"),
        pytest.param([_fallerad(1), _korning(2, "queued")], id="en_nyare_ar_koad"),
        pytest.param(
            [_fallerad(1), _korning(2, "queued", display_title=UTAN_RUN_NAME)],
            id="en_nyare_ar_koad_utan_run_name",
        ),
        pytest.param([_fallerad(1), _korning(2, "pending")], id="en_nyare_vantar"),
        pytest.param([_fallerad(1), _korning(2, "in_progress")], id="en_nyare_pagar"),
        pytest.param([_fallerad(1), _korning(2, "completed", "success")], id="en_nyare_lyckades"),
        pytest.param(
            [_fallerad(1, display_title="Publicering till produktion")], id="i_produktionen"
        ),
    ],
)
def test_vantan_fortsatter_tills_andringen_syns(rader: list[Rad]) -> None:
    _vanta(rader, _syns_vid_forsok(3))


def test_en_aldre_koad_korning_utan_run_name_hindrar_inte_stoppet() -> None:
    rader = [_korning(1, "queued", display_title=UTAN_RUN_NAME), _fallerad(2)]

    with pytest.raises(PubliceringenFallerade, match=r"runs/2$"):
        _vanta(rader, lambda: False)


def test_en_avslutad_korning_utan_run_name_raknas_inte() -> None:
    """Miljön är okänd, så körningen kan gälla produktionen."""
    _vanta([_fallerad(1, display_title=UTAN_RUN_NAME)], _syns_vid_forsok(3))


def test_namnet_utan_run_name_ar_arbetsflodets_namn() -> None:
    flodet = yaml.safe_load(PUBLICERA.read_text(encoding="utf-8"))

    assert flodet["name"] == ARBETSFLODETS_NAMN == UTAN_RUN_NAME


def test_korningarna_med_titeln_innehaller_inte_en_koad_utan_run_name() -> None:
    """`vanta_pa_avslutad_korning` läser bara körningar som säkert gäller miljön."""
    rader = [_korning(1, "queued", display_title=UTAN_RUN_NAME), _korning(2, "queued")]

    korningar = ActionsUtanNat("exempel/repo", "token", rader).korningar(SEDAN, TITEL)

    assert [korning.id_ for korning in korningar] == [2]


@pytest.mark.parametrize("ordning", [1, -1], ids=["senaste_forst", "aldsta_forst"])
def test_en_nyare_korning_som_skapades_samma_sekund_raknas_som_nyare(ordning: int) -> None:
    """GitHub anger tiden i hela sekunder. Körningens id avgör då, inte ordningen i svaret."""
    samma_tid = "2026-12-28T12:01:00Z"
    rader = [_fallerad(1, created_at=samma_tid), _korning(2, "queued", created_at=samma_tid)]

    _vanta(rader[::ordning], _syns_vid_forsok(3))


def test_en_andring_som_redan_syns_racker_fast_en_korning_har_fallerat() -> None:
    _vanta([_fallerad(1)], lambda: True)


def test_vantan_tar_slut_nar_andringen_aldrig_syns() -> None:
    with pytest.raises(TimeoutError):
        _vanta([_korning(1, "in_progress")], lambda: False, sekunder=0)


def test_bara_korningar_sedan_andringen_lases() -> None:
    actions = ActionsUtanNat("exempel/repo", "token", [])

    Publicering(actions, SEDAN, TITEL).vanta_tills(_syns_vid_forsok(2), 60, intervall=0)

    assert [fraga["created"] for fraga in actions.fragor if fraga] == [">=2026-12-28T12:00:00Z"]


# --- Fel i anropet till Actions API ------------------------------------------------------------


@dataclass(frozen=True)
class ActionsMedFel(ActionsUtanNat):
    """Det första anropet ger felet, och de följande ger körningarna i `rader`."""

    fel: Exception = field(default_factory=TimeoutError)

    def _hamta(self, sokvag: str, parametrar: dict[str, str] | None = None) -> Any:
        svaret = super()._hamta(sokvag, parametrar)
        if len(self.fragor) == 1:
            raise self.fel
        return svaret


def _http_fel(kod: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://api.github.com", kod, "fel", Message(), None)


def _vanta_med_fel(fel: Exception) -> None:
    """Väntar på en ändring vars publicering har fallerat, när det första anropet ger felet."""
    actions = ActionsMedFel("exempel/repo", "token", [_fallerad(1)], fel=fel)
    Publicering(actions, SEDAN, TITEL).vanta_tills(lambda: False, 60, intervall=0)


@pytest.mark.parametrize(
    "fel",
    [
        pytest.param(urllib.error.URLError("inget nät"), id="URLError"),
        pytest.param(TimeoutError(), id="TimeoutError"),
        pytest.param(ConnectionResetError(), id="ConnectionResetError"),
        pytest.param(RemoteDisconnected("avbruten"), id="RemoteDisconnected"),
        pytest.param(IncompleteRead(b""), id="IncompleteRead"),
        *[pytest.param(_http_fel(kod), id=str(kod)) for kod in (429, 500, 502, 503)],
    ],
)
def test_ett_tillfalligt_fel_later_nasta_forsok_avgora(fel: Exception) -> None:
    with pytest.raises(PubliceringenFallerade, match=r"runs/1$"):
        _vanta_med_fel(fel)


@pytest.mark.parametrize("kod", [401, 403, 404])
def test_fel_installning_faller_testet_direkt(kod: int) -> None:
    with pytest.raises(urllib.error.HTTPError, match=str(kod)):
        _vanta_med_fel(_http_fel(kod))
