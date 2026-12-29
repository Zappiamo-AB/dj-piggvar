"""Stegen i ett arbetsflöde i `.github/workflows/`, med repots egna actions utskrivna (T114).

`deploy.yml` och `publicera.yml` synkar sajten och skriver omdirigeringarna med samma
composite action i `.github/actions/` (T114, *Genomförande i PR C*). Testerna som jämför i
vilken ordning kommandona körs läser därför stegen så som de körs: ett steg med
`uses: ./.github/actions/<namn>` ersätts av stegen i actionens `action.yml`.

I de utskrivna stegen byts `${{ inputs.<namn> }}` mot värdet under stegets `with`, eller
indatats `default`. En miljövariabel som actionens steg sätter under `env` byts också i
kommandot (`$NAMN` och `${NAMN}`), så att kommandot visar filerna och stackarna det gäller.
"""

import re
from pathlib import Path
from typing import Any

import yaml

ROT = Path(__file__).resolve().parents[2]
ARBETSFLODEN = ROT / ".github" / "workflows"
EGEN_ACTION = "./"
INDATA = re.compile(r"\$\{\{\s*inputs\.([\w-]+)\s*\}\}")
MILJOVARIABEL = re.compile(r"\$\{?([A-Za-z_]\w*)\}?")

Steg = dict[str, Any]


def las_yaml(fil: Path) -> dict[Any, Any]:
    innehall: dict[Any, Any] = yaml.safe_load(fil.read_text(encoding="utf-8"))
    return innehall


def jobben(fil: Path) -> dict[str, dict[str, Any]]:
    jobb: dict[str, dict[str, Any]] = las_yaml(fil)["jobs"]
    return jobb


def utlosarna(fil: Path) -> dict[str, Any]:
    """Det som står under `on`. PyYAML läser nyckeln `on` som `True`."""
    flodet = las_yaml(fil)
    utlosare: dict[str, Any] = flodet.get("on") or flodet[True]
    return utlosare


def ar_egen_action(steg: Steg) -> bool:
    return str(steg.get("uses", "")).startswith(EGEN_ACTION)


def egna_actions(fil: Path) -> set[str]:
    """Repots egna actions som arbetsflödet använder, som `./.github/actions/<namn>`."""
    return {
        str(steg["uses"])
        for jobb in jobben(fil).values()
        for steg in jobb.get("steps", [])
        if ar_egen_action(steg)
    }


def actionens_fil(uses: str) -> Path:
    return ROT / uses.removeprefix(EGEN_ACTION) / "action.yml"


def _indatans_varden(steg: Steg, action: dict[str, Any]) -> dict[str, str]:
    """Indatan till actionen: värdet under stegets `with`, annars indatats `default`."""
    forval = {
        namn: str(indata.get("default", ""))
        for namn, indata in (action.get("inputs") or {}).items()
    }
    return {**forval, **{namn: str(varde) for namn, varde in (steg.get("with") or {}).items()}}


def _byt_indata(text: str, varden: dict[str, str]) -> str:
    return INDATA.sub(lambda traff: varden.get(traff.group(1), traff.group(0)), text)


def _byt_miljovariabler(kommando: str, miljo: dict[str, str]) -> str:
    return MILJOVARIABEL.sub(lambda traff: miljo.get(traff.group(1), traff.group(0)), kommando)


def _utskrivet_steg(steg: Steg, varden: dict[str, str]) -> Steg:
    """Ett steg i actionen med indatan och stegets miljövariabler insatta i kommandot."""
    stegets_miljo = steg.get("env") or {}
    miljo = {namn: _byt_indata(str(varde), varden) for namn, varde in stegets_miljo.items()}
    kommando = _byt_miljovariabler(_byt_indata(str(steg.get("run", "")), varden), miljo)
    return {**steg, "run": kommando, "env": miljo}


def _actionens_steg(steg: Steg) -> list[Steg]:
    action = las_yaml(actionens_fil(str(steg["uses"])))
    varden = _indatans_varden(steg, action)
    return [_utskrivet_steg(inre, varden) for inre in action["runs"]["steps"]]


def skriv_ut(steg: Steg) -> list[Steg]:
    """Stegen i repots egen action, eller steget självt när det inte är en sådan."""
    if ar_egen_action(steg):
        return _actionens_steg(steg)
    return [steg]


def stegen(fil: Path) -> list[Steg]:
    """Alla jobbens steg i ordning, med repots egna actions utskrivna."""
    return [
        utskrivet
        for jobb in jobben(fil).values()
        for steg in jobb.get("steps", [])
        for utskrivet in skriv_ut(steg)
    ]


def kommandon(fil: Path) -> list[str]:
    """Kommandot (`run`) i varje steg, i ordning, med repots egna actions utskrivna."""
    return [str(steg.get("run", "")) for steg in stegen(fil)]
