"""Actions i arbetsflödena är fästa med commitens SHA (T308, säkerhetsgenomgången 2026-12-21).

Varje `uses:` i `.github/workflows/*.yml` och `.github/actions/**/action.yml` som inte pekar
på en lokal action (`./…`) har en commit-SHA på 40 hexadecimala tecken efter `@`, och taggen
i en kommentar på samma rad, till exempel `# v4`. En tagg kan flyttas av den som äger
actionen, men en SHA kan inte det.
"""

import re
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
GITHUB = ROT / ".github"

USES_RAD = re.compile(r"^\s*(?:-\s+)?uses:\s*(?P<varde>\S+)(?P<resten>.*)$")
FAST_MED_SHA = re.compile(r"[^@\s]+@[0-9a-f]{40}")
TAGG_I_KOMMENTAR = re.compile(r"\s+#\s*v\S+")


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
