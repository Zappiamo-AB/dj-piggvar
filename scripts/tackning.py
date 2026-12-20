"""Täckningen per testnivå och totalt (T288, spec 002 US5, research R43 punkt 1–4).

Skriptet läser täckningsdata i en katalog (`.tackning/` i repot, eller `--data`):

- `<niva>.coverage`: coverage.py:s data för en testnivå, som `make test`, `make sajttest` och
  `make e2e` skriver. Nivåerna är mapparna under `tests/`.
- `e2e-typescript.json`: täckningen av `frontend/src/*.ts` under e2e, i Istanbuls format.

Rapporten är text på stdout: en rad per testnivå med täckningen per källa (`src/djpiggvar/`,
`scripts/` och för e2e `frontend/src/`), en rad med totalen som grinden jämför och en rad per
fil. Täckningen räknar rader och grenar, som coverage.py. Totalen gäller nivåerna i
`make test` och `make sajttest`, utan e2e (punkt 4). Raderna per fil räknar alla nivåer.

Sökvägarna i datan görs om till projektets rot, så att data från en annan katalog eller ett
annat CI-jobb går att läsa. Rapporten räknar filerna som finns i datan. Med `source` i
pyproject.toml har datan också filerna som inget test har kört. Med `--skriv-baslinjen`
skrivs totalen till `config/tackning-baslinje.json` (`make tackningsbaslinje`).

    uv run python scripts/tackning.py [--rot KATALOG] [--data KATALOG] [--skriv-baslinjen]
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPOTS_ROT = Path(__file__).resolve().parents[1]
DATAKATALOGEN = Path(".tackning")
BASLINJEN = Path("config") / "tackning-baslinje.json"
TYPESCRIPT_DATA = "e2e-typescript.json"
PYTHON_KALLOR = ("src/djpiggvar", "scripts")
TYPESCRIPT_KALLA = "frontend/src"
MAKE_TEST = ("unit", "integration", "arkitektur", "infra", "innehall")
GRINDENS_NIVAER = (*MAKE_TEST, "sajt")
NIVAERNA = (*GRINDENS_NIVAER, "e2e")
INTE_KORD = "inte körd"
INGA_DATA = "inga data"


@dataclass(frozen=True)
class Andelen:
    """Körda rader och grenar av alla rader och grenar."""

    korda: int = 0
    alla: int = 0

    def __add__(self, annan: Andelen) -> Andelen:
        return Andelen(self.korda + annan.korda, self.alla + annan.alla)

    @property
    def procent(self) -> float:
        """Andelen i procent med en decimal, som grinden och baslinjen jämför."""
        if self.alla == 0:
            return 100.0
        return round(100.0 * self.korda / self.alla, 1)

    def text(self) -> str:
        return f"{self.procent:.1f} %".replace(".", ",")


def summan(andelar: Iterable[Andelen]) -> Andelen:
    return sum(andelar, Andelen())


# --- Python ------------------------------------------------------------------


def datafilen(data: Path, niva: str) -> Path:
    return data / f"{niva}.coverage"


def datafilerna(data: Path, nivaer: Iterable[str]) -> list[Path]:
    """Datafilerna som finns för nivåerna."""
    return [datafilen(data, niva) for niva in nivaer if datafilen(data, niva).exists()]


def _installningarna(rot: Path) -> str:
    """coverage.py:s inställningar: källorna var som helst blir källorna under projektets rot."""
    omvagar = {kalla: [str(rot / kalla), f"**/{kalla}"] for kalla in PYTHON_KALLOR}
    rader = [f"{json.dumps(kalla)} = {json.dumps(monster)}" for kalla, monster in omvagar.items()]
    return "\n".join(["[tool.coverage.paths]", *rader]) + "\n"


def _miljo_utan_coverage() -> dict[str, str]:
    """Miljön utan coverage.py:s variabler, så att kommandot inte mäts av testerna."""
    return {namn: varde for namn, varde in os.environ.items() if not namn.startswith("COVERAGE_")}


def _kor_coverage(rot: Path, *argument: str) -> None:
    resultat = subprocess.run(
        [sys.executable, "-m", "coverage", *argument],
        cwd=rot,
        env=_miljo_utan_coverage(),
        capture_output=True,
        text=True,
        check=False,
    )
    if resultat.returncode != 0:
        raise SystemExit(f"coverage {argument[0]} misslyckades: {resultat.stderr.strip()}")


def json_rapporten(rot: Path, filerna: list[Path], *flaggor: str) -> dict[str, Any]:
    """coverage.py:s JSON-rapport per fil, med datan i filerna ihopslagen.

    coverage.py körs som ett eget kommando. Ett skript som skapar ett `Coverage`-objekt mäts
    inte självt när testerna kör det i en underprocess, eftersom coverage.py då stänger av
    mätningen i den processen."""
    with tempfile.TemporaryDirectory() as namn:
        katalog = Path(namn)
        installningar = katalog / "tackning.toml"
        installningar.write_text(_installningarna(rot.resolve()), encoding="utf-8")
        gemensamma = [f"--rcfile={installningar}", f"--data-file={katalog / '.coverage'}"]
        _kor_coverage(rot, "combine", "--keep", *gemensamma, *map(str, filerna))
        rapporten = katalog / "rapport.json"
        _kor_coverage(rot, "json", "-i", *gemensamma, "-o", str(rapporten), *flaggor)
        filer: dict[str, Any] = json.loads(rapporten.read_text(encoding="utf-8"))["files"]
    return filer


def relativ_sokvag(rot: Path, namn: str) -> str:
    """Sökvägen relativt projektets rot, för ett namn som är absolut eller relativt roten."""
    return (rot / namn).resolve().relative_to(rot.resolve()).as_posix()


def _andelen_ur_sammanfattningen(sammanfattning: dict[str, Any]) -> Andelen:
    korda = sammanfattning["covered_lines"] + sammanfattning.get("covered_branches", 0)
    alla = sammanfattning["num_statements"] + sammanfattning.get("num_branches", 0)
    return Andelen(korda, alla)


def pythonandelarna(rot: Path, filerna: list[Path]) -> dict[str, Andelen]:
    """Andelen per Python-fil relativt roten, med datan i filerna. Tom utan data."""
    if not filerna:
        return {}
    return {
        relativ_sokvag(rot, namn): _andelen_ur_sammanfattningen(fil["summary"])
        for namn, fil in json_rapporten(rot, filerna).items()
    }


def andelen_i_kallan(andelar: dict[str, Andelen], kalla: str) -> Andelen:
    return summan(andel for fil, andel in andelar.items() if fil.startswith(f"{kalla}/"))


# --- TypeScript ----------------------------------------------------------------


def _typescriptfilen(namn: str) -> str:
    """Sökvägen från `frontend/src/`, var Istanbul-filen än skrevs."""
    return namn[namn.find(f"{TYPESCRIPT_KALLA}/") :]


def _istanbul_andelen(tackning: dict[str, Any]) -> Andelen:
    """Satserna och grenarna i en fil i Istanbuls format."""
    satser = list(tackning["s"].values())
    grenar = [antal for grenen in tackning["b"].values() for antal in grenen]
    raknade = satser + grenar
    return Andelen(sum(1 for antal in raknade if antal > 0), len(raknade))


def typescriptandelarna(data: Path) -> dict[str, Andelen] | None:
    """Andelen per fil i `frontend/src/`, eller None när datan saknas."""
    fil = data / TYPESCRIPT_DATA
    if not fil.exists():
        return None
    istanbul = json.loads(fil.read_text(encoding="utf-8"))
    return {
        _typescriptfilen(tackning.get("path", namn)): _istanbul_andelen(tackning)
        for namn, tackning in istanbul.items()
        if f"{TYPESCRIPT_KALLA}/" in tackning.get("path", namn)
    }


# --- Totalen som grinden jämför ----------------------------------------------------


def saknade_nivaer_for_grinden(data: Path) -> list[str]:
    return [niva for niva in GRINDENS_NIVAER if not datafilen(data, niva).exists()]


def grindens_total(rot: Path, data: Path) -> Andelen:
    """Totalen för `make test` och `make sajttest`. Stannar med ett fel när data saknas."""
    saknade = saknade_nivaer_for_grinden(data)
    if saknade:
        nivaerna = ", ".join(
            f"{niva} ({'make sajttest' if niva == 'sajt' else 'make test'})" for niva in saknade
        )
        raise SystemExit(
            f"Täckningsdata saknas i {data} för {nivaerna}. "
            "Kör make test och make sajttest först, så jämförs ingen för låg siffra."
        )
    return summan(pythonandelarna(rot, datafilerna(data, GRINDENS_NIVAER)).values())


# --- Rapporten -----------------------------------------------------------------


def _kallorna_i_texten(andelar: dict[str, Andelen]) -> str:
    return "   ".join(
        f"{kalla}/ {andelen_i_kallan(andelar, kalla).text()}" for kalla in PYTHON_KALLOR
    )


def _typescript_i_texten(typescript: dict[str, Andelen] | None) -> str:
    """TypeScript på e2e-raden. Utan data mättes inget i Chromium vid den senaste körningen,
    eftersom mätningen tar bort en gammal fil när e2e börjar (T293)."""
    if typescript is None:
        return f"   {TYPESCRIPT_KALLA}/ {INTE_KORD}"
    return f"   {TYPESCRIPT_KALLA}/ {summan(typescript.values()).text()}"


def nivans_rad(rot: Path, data: Path, niva: str) -> str:
    """Raden för en testnivå: täckningen per källa, eller att nivån inte är körd."""
    if not datafilen(data, niva).exists():
        return f"  {niva:<12} {INTE_KORD}"
    rad = f"  {niva:<12} {_kallorna_i_texten(pythonandelarna(rot, [datafilen(data, niva)]))}"
    if niva == "e2e":
        rad += _typescript_i_texten(typescriptandelarna(data))
    return rad


def totalens_rad(rot: Path, data: Path) -> str:
    """Raden med totalen för grinden, eller att data saknas för den."""
    saknade = saknade_nivaer_for_grinden(data)
    if saknade:
        return f"total          saknas: ingen data för {', '.join(saknade)}"
    andelar = pythonandelarna(rot, datafilerna(data, GRINDENS_NIVAER))
    total = summan(andelar.values())
    return f"total          {total.text()}   {_kallorna_i_texten(andelar)}   (grindens tal)"


def _filens_rad(fil: str, andel: Andelen) -> str:
    return f"  {fil:<58} {andel.text():>8}   ({andel.korda} av {andel.alla})"


def filernas_rader(rot: Path, data: Path) -> list[str]:
    """En rad per fil med täckningen från alla nivåer, också e2e och TypeScript."""
    python = pythonandelarna(rot, datafilerna(data, NIVAERNA))
    typescript = typescriptandelarna(data) or {}
    rader = [_filens_rad(fil, andel) for fil, andel in sorted(python.items()) if andel.alla]
    for fil in sorted((rot / TYPESCRIPT_KALLA).glob("*.ts")):
        namn = fil.relative_to(rot).as_posix()
        andel = typescript.get(namn)
        rader.append(_filens_rad(namn, andel) if andel else f"  {namn:<58} {INGA_DATA}")
    return rader


def rapporten(rot: Path, data: Path) -> list[str]:
    return [
        "Täckningen per testnivå, rader och grenar (research R43 punkt 4):",
        *(nivans_rad(rot, data, niva) for niva in NIVAERNA),
        "",
        "Grinden jämför make test och make sajttest tillsammans, utan e2e:",
        totalens_rad(rot, data),
        "",
        "Filerna, med alla nivåer och e2e:",
        *filernas_rader(rot, data),
    ]


# --- Baslinjen -------------------------------------------------------------------


def las_baslinjen(rot: Path) -> dict[str, Any]:
    fil = rot / BASLINJEN
    if not fil.exists():
        return {}
    baslinjen: dict[str, Any] = json.loads(fil.read_text(encoding="utf-8"))
    return baslinjen


def skriv_baslinjen(rot: Path, total: Andelen) -> None:
    """Skriver totalen till baslinjen och behåller det andra som står där."""
    baslinjen = las_baslinjen(rot) | {"total": total.procent}
    text = json.dumps(baslinjen, indent=2, ensure_ascii=False) + "\n"
    (rot / BASLINJEN).write_text(text, encoding="utf-8")


# --- Argumenten ------------------------------------------------------------------


def tolken(beskrivning: str) -> argparse.ArgumentParser:
    """Tolken för argumenten som täckningen, grinden och kravmatrisen tar."""
    tolk = argparse.ArgumentParser(description=beskrivning)
    tolk.add_argument("--rot", type=Path, default=REPOTS_ROT, help="projektets rot")
    tolk.add_argument(
        "--data", type=Path, default=None, help="katalogen med täckningsdata (<rot>/.tackning)"
    )
    return tolk


def datakatalogen(args: argparse.Namespace) -> Path:
    data: Path = args.data if args.data is not None else args.rot / DATAKATALOGEN
    return data


def main() -> None:
    tolk = tolken("Skriver täckningen per testnivå och totalt (research R43).")
    tolk.add_argument(
        "--skriv-baslinjen",
        action="store_true",
        help="skriv totalen till config/tackning-baslinje.json (make tackningsbaslinje)",
    )
    args = tolk.parse_args()
    data = datakatalogen(args)
    if args.skriv_baslinjen:
        total = grindens_total(args.rot, data)
        skriv_baslinjen(args.rot, total)
        print(f"Skrev baslinjen {total.text()} till {BASLINJEN}.")
        return
    sys.stdout.write("\n".join(rapporten(args.rot, data)) + "\n")


if __name__ == "__main__":
    main()
