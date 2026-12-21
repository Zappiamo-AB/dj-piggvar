"""Actions i arbetsflödena är fästa med commitens SHA (T308, säkerhetsgenomgången 2026-12-21).

Varje `uses:` i `.github/workflows/*.yml` och `.github/actions/**/action.yml` som inte pekar
på en lokal action (`./…`) har en commit-SHA på 40 hexadecimala tecken efter `@`, och taggen
i en kommentar på samma rad, till exempel `# v4`. En tagg kan flyttas av den som äger
actionen, men en SHA kan inte det.

Dependabot föreslår nya SHA:er, men inte nya huvudversioner, och jobbet med måtten skriver
ingen kommentar på Dependabots PR:er, där token bara får läsa (research R45 punkt 2 och 3).
"""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

ROT = Path(__file__).resolve().parents[2]
GITHUB = ROT / ".github"

USES_RAD = re.compile(r"^\s*(?:-\s+)?uses:\s*(?P<varde>\S+)(?P<resten>.*)$")
FAST_MED_SHA = re.compile(r"[^@\s]+@[0-9a-f]{40}")
TAGG_I_KOMMENTAR = re.compile(r"\s+#\s*v\S+")

KOMMENTARSSTEGET = "Skriv eller uppdatera kommentaren på PR:en"
INTE_DEPENDABOT = "github.actor != 'dependabot[bot]'"
NY_HUVUDVERSION = "version-update:semver-major"


def _filerna_med_uses() -> list[Path]:
    arbetsfloden = sorted((GITHUB / "workflows").glob("*.yml"))
    egna_actions = sorted((GITHUB / "actions").glob("**/action.yml"))
    return arbetsfloden + egna_actions


def _ar_lokal(varde: str) -> bool:
    return varde.startswith("./")


def _ar_fast_med_tagg(varde: str, resten: str) -> bool:
    return bool(FAST_MED_SHA.fullmatch(varde) and TAGG_I_KOMMENTAR.match(resten))


def _radens_fel(rad: str) -> bool:
    """Sant om raden är en `uses:` mot en extern action som inte är fäst med SHA och tagg."""
    traff = USES_RAD.match(rad)
    if traff is None or _ar_lokal(traff["varde"]):
        return False
    return not _ar_fast_med_tagg(traff["varde"], traff["resten"])


def ofasta_rader(fil: Path) -> list[str]:
    """Raderna i filen som bryter mot regeln, som `fil:rad: innehållet`."""
    raderna = fil.read_text(encoding="utf-8").splitlines()
    return [
        f"{fil}:{nummer}: {rad.strip()}"
        for nummer, rad in enumerate(raderna, start=1)
        if _radens_fel(rad)
    ]


def test_det_finns_filer_med_uses_att_prova() -> None:
    assert _filerna_med_uses()


@pytest.mark.parametrize("fil", _filerna_med_uses(), ids=lambda fil: fil.name)
def test_externa_actions_ar_fasta_med_sha_och_tagg_i_kommentar(fil: Path) -> None:
    assert ofasta_rader(fil) == []


@pytest.mark.parametrize(
    "rad",
    [
        "      - uses: actions/checkout@v4",
        "      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262",
        "        uses: actions/cache/save@0057852bfaa89a56745cba8c7296529d2fc39830 v4",
        "      - uses: actions/checkout@11d5960a # v4",
    ],
)
def test_kontrollen_hittar_en_action_som_inte_ar_fast(tmp_path: Path, rad: str) -> None:
    fil = tmp_path / "flode.yml"
    fil.write_text(f"jobs:\n  bygg:\n    steps:\n{rad}\n", encoding="utf-8")

    assert ofasta_rader(fil) == [f"{fil}:4: {rad.strip()}"]


@pytest.mark.parametrize(
    "rad",
    [
        "      - uses: ./.github/actions/playwright",
        "      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4",
        "  statuses: read",
    ],
)
def test_kontrollen_godkanner_lokala_och_fasta_actions(tmp_path: Path, rad: str) -> None:
    fil = tmp_path / "flode.yml"
    fil.write_text(f"jobs:\n  bygg:\n    steps:\n{rad}\n", encoding="utf-8")

    assert ofasta_rader(fil) == []


def _las_yaml(fil: Path) -> Any:
    return yaml.safe_load(fil.read_text(encoding="utf-8"))


def _stegets_villkor(arbetsflodet: str, jobbet: str, steget: str) -> str:
    flodet = _las_yaml(GITHUB / "workflows" / arbetsflodet)
    stegen = flodet["jobs"][jobbet]["steps"]
    villkoren = [str(steg.get("if", "")) for steg in stegen if steg.get("name") == steget]
    assert len(villkoren) == 1, f"{steget!r} ska finnas en gång i {arbetsflodet}"
    return " ".join(villkoren[0].split())


def _jobbet_med_steget(arbetsflodet: str, steget: str) -> str:
    """Jobbet som har steget. Kommentaren med måtten skrivs i ett eget jobb sedan T316."""
    jobben = _las_yaml(GITHUB / "workflows" / arbetsflodet)["jobs"]
    namnen = [namn for namn, jobb in jobben.items() if _har_steget(jobb, steget)]
    assert len(namnen) == 1, f"{steget!r} ska finnas i ett jobb i {arbetsflodet}"
    return namnen[0]


def _har_steget(jobb: dict[str, Any], steget: str) -> bool:
    return any(steg.get("name") == steget for steg in jobb.get("steps", []))


def _ignore_for_actions() -> list[dict[str, Any]]:
    uppdateringar = _las_yaml(GITHUB / "dependabot.yml")["updates"]
    actions = [u for u in uppdateringar if u["package-ecosystem"] == "github-actions"]
    assert len(actions) == 1
    ignore: list[dict[str, Any]] = actions[0].get("ignore", [])
    return ignore


def _ignorerar_huvudversioner_for_alla(regel: dict[str, Any]) -> bool:
    return regel.get("dependency-name") == "*" and NY_HUVUDVERSION in regel.get("update-types", [])


def test_kommentaren_med_matten_skrivs_inte_pa_dependabots_pr() -> None:
    jobbet = _jobbet_med_steget("ci.yml", KOMMENTARSSTEGET)
    villkoret = _stegets_villkor("ci.yml", jobbet, KOMMENTARSSTEGET)

    assert INTE_DEPENDABOT in villkoret, villkoret


def test_dependabot_foreslar_inte_nya_huvudversioner_av_actions() -> None:
    ignore = _ignore_for_actions()

    assert any(_ignorerar_huvudversioner_for_alla(regel) for regel in ignore), ignore
