"""Måtten i varje PR, räknade ur täckningen, kravmatrisen och arkitekturen (T292, R43 punkt 12).

Skriptet skriver måtten som JSON på stdout, som `scripts/matt.py` gör en kommentar av och
lägger till i historiken. Nycklarna är de i `matt.MATTEN`:

- `tackning`: totalen som täckningsgrinden jämför (`tackning.py`), och `tackning_typescript`:
  täckningen av `frontend/src/*.ts` under e2e. `None` när datan saknas.
- `scenarier_med_test`, `luckor` och `avvikelser`: kravmatrisen (`kravmatris.py`). En lucka
  är ett acceptansscenario utan test som inte kontrolleras för hand. `None` när pytest inte
  kunde samla in alla testfiler, eftersom talen då vore fel.
- `cykler`, `beroenden`, `par` och `dubbletter`: arkitekturmåtten (`arkitekturmatt.py`).
  Beroendena är kanterna mellan kontexterna i importgrafen (R42 punkt 7).

    uv run python scripts/matt_insamling.py [--rot KATALOG] [--data KATALOG] > matt.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import arkitekturmatt
import kravmatris
import tackning
from kravmatris_data import las_specarna, samla_testerna

PAKETET = "djpiggvar"


def tackningens_matt(rot: Path, data: Path) -> dict[str, Any]:
    """Grindens total och TypeScript-täckningen, eller None när datan saknas."""
    total = None
    if not tackning.saknade_nivaer_for_grinden(data):
        total = tackning.grindens_total(rot, data).procent
    typescript = tackning.typescriptandelarna(data)
    typescript_total = None
    if typescript:
        typescript_total = tackning.summan(typescript.values()).procent
    return {"tackning": total, "tackning_typescript": typescript_total}


def kravmatrisens_matt(rot: Path) -> dict[str, Any]:
    """Scenarierna med test, luckorna och avvikelserna i kravmatrisen."""
    specarna = las_specarna(rot)
    insamlade = samla_testerna(rot)
    if insamlade.fel:
        return {"scenarier_med_test": None, "luckor": None, "avvikelser": None}
    scenarierna = [scenario for specen in specarna for scenario in specen.scenarier]
    med_test = [s for s in scenarierna if kravmatris.testerna_for(s, insamlade.testerna)]
    luckor = [s for s in scenarierna if s not in med_test and not s.manuellt]
    avvikelser = kravmatris.avvikelsernas_rader(insamlade.testerna, specarna)
    return {
        "scenarier_med_test": len(med_test),
        "luckor": len(luckor),
        "avvikelser": len(avvikelser),
    }


def arkitekturens_matt(rot: Path) -> dict[str, Any]:
    """Antalet cykler, beroenden, par som ändras ihop och dubblerade block."""
    rapport = arkitekturmatt.mat(rot, PAKETET).rapport
    kontexterna = rapport["kontexter"].values()
    return {
        "cykler": len(rapport["cykler"]),
        "beroenden": sum(len(kontexten["fan_out"]) for kontexten in kontexterna),
        "par": len(rapport["historik"]["par"]),
        "dubbletter": sum(par["antal_block"] for par in rapport["dubbletter"]["par"]),
    }


def matten(rot: Path, data: Path) -> dict[str, Any]:
    return tackningens_matt(rot, data) | kravmatrisens_matt(rot) | arkitekturens_matt(rot)


def main() -> None:
    args = tackning.tolken("Skriver måtten i varje PR som JSON (research R43).").parse_args()
    data = tackning.datakatalogen(args)
    sys.stdout.write(json.dumps(matten(args.rot, data), indent=2) + "\n")


if __name__ == "__main__":
    main()
