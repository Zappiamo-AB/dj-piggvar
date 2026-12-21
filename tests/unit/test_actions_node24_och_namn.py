"""Actions som kör på Node.js 24, och namn på alla jobb och steg (T248).

GitHub kör actions byggda för Node.js 20 på Node.js 24 med en varning i varje jobb, och slutar
senare att köra dem. Varje `uses:` i `.github/workflows/*.yml` och
`.github/actions/*/action.yml` ska därför ha minst den första huvudversionen som kör på
Node.js 24. Huvudversionen läses ur taggen i kommentaren efter SHA:n, till exempel `# v5`
(T308, `test_actions_fasta_med_sha.py`). En extern action som inte står i listan fäller
kontrollen, så att den som lägger till en action också anger vilken version som kör på
Node.js 24. Undantagen är de egna actions under `./` och sammansatta actions som redan är
prövade.

Varje jobb och steg ska också ha ett namn med `name:`, så att listan över kontroller på en PR
går att läsa utan att känna arbetsflödet (ägarens beslut 2026-12-16).
"""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

ROT = Path(__file__).resolve().parents[2]
GITHUB = ROT / ".github"

# Den första huvudversionen vars action.yml har `runs.using: node24`.
FORSTA_VERSIONEN_MED_NODE24 = {
    "actions/checkout": 5,
    "actions/setup-node": 5,
    "actions/cache": 5,
    "actions/cache/restore": 5,
    "actions/cache/save": 5,
    "actions/upload-artifact": 6,
    "actions/download-artifact": 7,
    "astral-sh/setup-uv": 7,
    "aws-actions/configure-aws-credentials": 6,
}

# Sammansatta actions vars egna steg redan kör på Node.js 24. `anthropics/claude-code-action`
# kör `oven-sh/setup-bun` v2.2.0, som har `runs.using: node24`.
SAMMANSATTA_ACTIONS_SOM_AR_PROVADE = {"anthropics/claude-code-action"}

USES_RAD = re.compile(r"^\s*(?:-\s+)?uses:\s*(?P<action>[^@\s]+)@\S+(?P<resten>.*)$")
HUVUDVERSION_I_KOMMENTAR = re.compile(r"#\s*v(?P<version>\d+)")


def _arbetsfloden() -> list[Path]:
    return sorted((GITHUB / "workflows").glob("*.yml"))


def _egna_actions() -> list[Path]:
    return sorted((GITHUB / "actions").glob("*/action.yml"))


def _filnamn(fil: Path) -> str:
    return f"{fil.parent.name}/{fil.name}"


def _las_yaml(fil: Path) -> Any:
    return yaml.safe_load(fil.read_text(encoding="utf-8"))


def _beskriv_steget(nummer: int, steg: dict[str, Any]) -> str:
    """Steget som `steg 3 (uses: actions/checkout@…)` eller `steg 4 (run: make check)`."""
    if "uses" in steg:
        return f"steg {nummer} (uses: {steg['uses']})"
    forsta_raden = str(steg.get("run", "")).strip().splitlines()[:1]
    return f"steg {nummer} (run: {' '.join(forsta_raden)})"


def _stegen_utan_namn(stegen: list[dict[str, Any]]) -> list[str]:
    return [
        _beskriv_steget(nummer, steg)
        for nummer, steg in enumerate(stegen, start=1)
        if not steg.get("name")
    ]


def jobb_utan_namn(fil: Path) -> list[str]:
    """Jobben i arbetsflödet som saknar `name:`, som `fil: jobbet <id>`."""
    jobben: dict[str, Any] = _las_yaml(fil).get("jobs", {})
    return [
        f"{fil.name}: jobbet {jobb_id}" for jobb_id, jobb in jobben.items() if not jobb.get("name")
    ]


def steg_utan_namn_i_arbetsflode(fil: Path) -> list[str]:
    """Stegen i arbetsflödet som saknar `name:`, som `fil: jobbet <id>, steg <n> (…)`."""
    jobben: dict[str, Any] = _las_yaml(fil).get("jobs", {})
    return [
        f"{fil.name}: jobbet {jobb_id}, {steget}"
        for jobb_id, jobb in jobben.items()
        for steget in _stegen_utan_namn(jobb.get("steps", []))
    ]


def steg_utan_namn_i_action(fil: Path) -> list[str]:
    """Stegen i en egen action som saknar `name:`, som `<katalog>/action.yml: steg <n> (…)`."""
    stegen = _las_yaml(fil).get("runs", {}).get("steps", [])
    return [f"{fil.parent.name}/{fil.name}: {steget}" for steget in _stegen_utan_namn(stegen)]


def _huvudversion(resten: str) -> int:
    """Huvudversionen i taggen efter SHA:n, eller 0 när taggen saknas."""
    traff = HUVUDVERSION_I_KOMMENTAR.search(resten)
    return int(traff["version"]) if traff else 0


def _okand_action(action: str) -> str:
    return (
        f"{action} saknas i FORSTA_VERSIONEN_MED_NODE24: lägg till den där med den första "
        "huvudversionen som kör på Node.js 24"
    )


def _for_gammal_version(action: str, resten: str) -> str | None:
    """Felet när huvudversionen är lägre än den första som kör på Node.js 24, annars None."""
    lagsta = FORSTA_VERSIONEN_MED_NODE24[action]
    version = _huvudversion(resten)
    if version >= lagsta:
        return None
    return f"{action} är v{version}, behöver minst v{lagsta} (Node.js 24)"


def _radens_fel(rad: str) -> str | None:
    """Felet på en `uses:`-rad med okänd action eller för gammal huvudversion, annars None.

    En egen action under `./` har inget `@` och matchar därför inte `USES_RAD`.
    """
    traff = USES_RAD.match(rad)
    if traff is None or traff["action"] in SAMMANSATTA_ACTIONS_SOM_AR_PROVADE:
        return None
    if traff["action"] not in FORSTA_VERSIONEN_MED_NODE24:
        return _okand_action(traff["action"])
    return _for_gammal_version(traff["action"], traff["resten"])


def for_gamla_actions(fil: Path) -> list[str]:
    """Raderna med en action som kör på Node.js 20, som `fil:rad: <felet>`."""
    raderna = fil.read_text(encoding="utf-8").splitlines()
    fel = [(nummer, _radens_fel(rad)) for nummer, rad in enumerate(raderna, start=1)]
    return [f"{_filnamn(fil)}:{nummer}: {text}" for nummer, text in fel if text]


def test_det_finns_arbetsfloden_och_egna_actions_att_prova() -> None:
    assert _arbetsfloden()
    assert _egna_actions()


@pytest.mark.parametrize("fil", _arbetsfloden(), ids=lambda fil: fil.name)
def test_varje_jobb_har_ett_namn(fil: Path) -> None:
    fel = jobb_utan_namn(fil)

    assert fel == [], "\n".join(fel)


@pytest.mark.parametrize("fil", _arbetsfloden(), ids=lambda fil: fil.name)
def test_varje_steg_i_arbetsflodena_har_ett_namn(fil: Path) -> None:
    fel = steg_utan_namn_i_arbetsflode(fil)

    assert fel == [], "\n".join(fel)


@pytest.mark.parametrize("fil", _egna_actions(), ids=lambda fil: fil.parent.name)
def test_varje_steg_i_de_egna_actions_har_ett_namn(fil: Path) -> None:
    fel = steg_utan_namn_i_action(fil)

    assert fel == [], "\n".join(fel)


@pytest.mark.parametrize("fil", _arbetsfloden() + _egna_actions(), ids=_filnamn)
def test_actions_kor_pa_node24(fil: Path) -> None:
    fel = for_gamla_actions(fil)

    assert fel == [], "\n".join(fel)


SHA = "11d5960a326750d5838078e36cf38b85af677262"


@pytest.mark.parametrize(
    ("rad", "felet"),
    [
        (f"      - uses: actions/checkout@{SHA} # v4", "actions/checkout är v4, behöver minst v5"),
        (
            f"        uses: actions/cache/save@{SHA} # v4.2.0",
            "actions/cache/save är v4, behöver minst v5",
        ),
        (
            f"        uses: actions/download-artifact@{SHA} # v6",
            "actions/download-artifact är v6, behöver minst v7",
        ),
        (f"      - uses: astral-sh/setup-uv@{SHA}", "astral-sh/setup-uv är v0, behöver minst v7"),
    ],
)
def test_kontrollen_hittar_en_action_som_kor_pa_node20(
    tmp_path: Path, rad: str, felet: str
) -> None:
    fil = tmp_path / "flode.yml"
    fil.write_text(f"jobs:\n  bygg:\n    steps:\n{rad}\n", encoding="utf-8")

    assert for_gamla_actions(fil) == [f"{tmp_path.name}/flode.yml:4: {felet} (Node.js 24)"]


@pytest.mark.parametrize(
    "rad",
    [
        f"      - uses: actions/checkout@{SHA} # v5",
        f"        uses: actions/upload-artifact@{SHA} # v7.0.1",
        f"      - uses: anthropics/claude-code-action@{SHA} # v1",
        "      - uses: ./.github/actions/playwright",
    ],
)
def test_kontrollen_godkanner_actions_som_kor_pa_node24(tmp_path: Path, rad: str) -> None:
    fil = tmp_path / "flode.yml"
    fil.write_text(f"jobs:\n  bygg:\n    steps:\n{rad}\n", encoding="utf-8")

    assert for_gamla_actions(fil) == []


@pytest.mark.parametrize(
    ("rad", "action"),
    [
        (f"      - uses: actions/github-script@{SHA} # v7", "actions/github-script"),
        (f"        uses: nagon/okand-action@{SHA} # v24", "nagon/okand-action"),
    ],
)
def test_kontrollen_faller_en_extern_action_som_saknas_i_listan(
    tmp_path: Path, rad: str, action: str
) -> None:
    fil = tmp_path / "flode.yml"
    fil.write_text(f"jobs:\n  bygg:\n    steps:\n{rad}\n", encoding="utf-8")

    assert for_gamla_actions(fil) == [
        f"{tmp_path.name}/flode.yml:4: {action} saknas i FORSTA_VERSIONEN_MED_NODE24: "
        "lägg till den där med den första huvudversionen som kör på Node.js 24"
    ]


def test_kontrollen_pekar_ut_jobb_och_steg_utan_namn(tmp_path: Path) -> None:
    fil = tmp_path / "flode.yml"
    fil.write_text(
        "jobs:\n"
        "  bedom:\n"
        "    steps:\n"
        f"      - uses: actions/checkout@{SHA} # v5\n"
        "      - name: Kör testerna\n"
        "        run: make check\n"
        "      - run: |\n"
        "          make build\n"
        "          make e2e\n",
        encoding="utf-8",
    )

    assert jobb_utan_namn(fil) == ["flode.yml: jobbet bedom"]
    assert steg_utan_namn_i_arbetsflode(fil) == [
        f"flode.yml: jobbet bedom, steg 1 (uses: actions/checkout@{SHA})",
        "flode.yml: jobbet bedom, steg 3 (run: make build)",
    ]


def test_kontrollen_pekar_ut_steg_utan_namn_i_en_egen_action(tmp_path: Path) -> None:
    fil = tmp_path / "webblasare" / "action.yml"
    fil.parent.mkdir()
    fil.write_text(
        "runs:\n"
        "  using: composite\n"
        "  steps:\n"
        "    - name: Läs versionen\n"
        "      shell: bash\n"
        "      run: echo hej\n"
        "    - shell: bash\n"
        "      run: echo då\n",
        encoding="utf-8",
    )

    assert steg_utan_namn_i_action(fil) == ["webblasare/action.yml: steg 2 (run: echo då)"]


def test_kontrollen_godkanner_ett_arbetsflode_med_namn_overallt(tmp_path: Path) -> None:
    fil = tmp_path / "flode.yml"
    fil.write_text(
        "jobs:\n"
        "  bedom:\n"
        "    name: Sätt statusen Ägarens godkännande\n"
        "    steps:\n"
        "      - name: Hämta koden\n"
        f"        uses: actions/checkout@{SHA} # v5\n",
        encoding="utf-8",
    )

    assert jobb_utan_namn(fil) == []
    assert steg_utan_namn_i_arbetsflode(fil) == []
