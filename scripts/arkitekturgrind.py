"""Arkitekturgrinden: måtten jämförs med baslinjen (T273, T276, research R42 punkt 2 och 3).

Grinden räknar fram rapporten med `arkitekturmatt.py` och jämför den med
`config/arkitektur-baslinje.json`. Varje försämring blir ett fynd som namnger kontexten,
cykeln eller filerna, värdet och baslinjens värde:

- en kontext som inte finns i baslinjen,
- en ny kontext bland dem som importerar en kontext (fan-in) eller som den importerar (fan-out),
- en ny cykel mellan kontexter,
- ett nytt filpar med dubbletter, eller fler block i ett par än i baslinjen.

Instabiliteten, de publicerade modulernas användare och kompositionsroten styr inte grinden
(research R42 punkt 7 och 10). Det som blev bättre skrivs ut med ett förslag att uppdatera
baslinjen, men grinden ändrar den aldrig själv. Returkoden är 1 när något blev sämre.

    uv run python scripts/arkitekturgrind.py [--rot KATALOG] [--paket NAMN]
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from arkitekturmatt import BASLINJEN, Dubblettblock, argumenten, mat

UPPDATERA = (
    "Uppdatera baslinjen med `make arkitekturmatt > config/arkitektur-baslinje.json` och "
    "motivera ändringen i PR:en."
)


@dataclass
class Jamforelsen:
    """Fynden: det som blev sämre och det som blev bättre än baslinjen."""

    samre: list[str] = field(default_factory=list)
    battre: list[str] = field(default_factory=list)


# --- Kontexterna -------------------------------------------------------------


@dataclass(frozen=True)
class Mangden:
    """Kontexterna i ett mått för en kontext, nu och i baslinjen.

    `namn` är måttet (`fan-in` eller `fan-out`) och `relation` vad kontexterna i mängden gör,
    till exempel "importerar den".
    """

    kontext: str
    namn: str
    relation: str
    nu: list[str]
    bas: list[str]


def _jamfor_mangd(mangden: Mangden, fynd: Jamforelsen) -> None:
    """Jämför en mängd kontexter (fan-in eller fan-out) med baslinjen."""
    nu, bas = set(mangden.nu), set(mangden.bas)
    varden = f"{mangden.kontext} har {mangden.namn} {len(nu)} (baslinjen {len(bas)})"
    nya = ", ".join(sorted(nu - bas))
    borta = ", ".join(sorted(bas - nu))
    if nya:
        fynd.samre.append(f"Försämring: {varden}, nya som {mangden.relation}: {nya}")
    if borta:
        fynd.battre.append(f"Bättre: {varden}, {mangden.relation} inte längre: {borta}")


def _jamfor_kontext(
    kontext: str, nu: dict[str, Any], bas: dict[str, Any], fynd: Jamforelsen
) -> None:
    fan_in = Mangden(kontext, "fan-in", "importerar den", nu["fan_in"], bas["fan_in"])
    fan_out = Mangden(kontext, "fan-out", "den importerar", nu["fan_out"], bas["fan_out"])
    _jamfor_mangd(fan_in, fynd)
    _jamfor_mangd(fan_out, fynd)


def jamfor_kontexterna(nu: dict[str, Any], bas: dict[str, Any], fynd: Jamforelsen) -> None:
    """En ny kontext är en försämring tills baslinjen har uppdaterats (spec 002 US4)."""
    tom: dict[str, list[str]] = {"fan_in": [], "fan_out": []}
    for kontext in sorted(nu):
        if kontext not in bas:
            fynd.samre.append(f"Försämring: kontexten {kontext} finns inte i baslinjen")
        _jamfor_kontext(kontext, nu[kontext], bas.get(kontext, tom), fynd)
    for kontext in sorted(set(bas) - set(nu)):
        fynd.battre.append(f"Bättre: kontexten {kontext} i baslinjen finns inte längre")


# --- Cyklerna ----------------------------------------------------------------


def jamfor_cyklerna(nu: list[list[str]], bas: list[list[str]], fynd: Jamforelsen) -> None:
    cykler_nu = {tuple(sorted(cykel)) for cykel in nu}
    cykler_bas = {tuple(sorted(cykel)) for cykel in bas}
    for cykel in sorted(cykler_nu - cykler_bas):
        fynd.samre.append(f"Försämring: ny cykel mellan kontexterna {', '.join(cykel)}")
    for cykel in sorted(cykler_bas - cykler_nu):
        fynd.battre.append(
            f"Bättre: cykeln mellan kontexterna {', '.join(cykel)} finns inte längre"
        )


# --- Dubbletterna ------------------------------------------------------------


def _antal_per_par(par: list[dict[str, Any]]) -> dict[tuple[str, ...], int]:
    return {tuple(sorted(rad["filer"])): int(rad["antal_block"]) for rad in par}


def _raderna_per_par(blocken: list[Dubblettblock]) -> dict[tuple[str, ...], list[str]]:
    rader: dict[tuple[str, ...], list[str]] = defaultdict(list)
    for block in blocken:
        rader[block.filer].append(" och ".join(block.rader))
    return rader


def jamfor_dubbletterna(
    nu: list[dict[str, Any]],
    bas: list[dict[str, Any]],
    blocken: list[Dubblettblock],
    fynd: Jamforelsen,
) -> None:
    """Ett nytt filpar eller fler block i ett par är en försämring, och fynden har raderna."""
    antal_nu = _antal_per_par(nu)
    antal_bas = _antal_per_par(bas)
    rader = _raderna_per_par(blocken)
    for par in sorted(set(antal_nu) | set(antal_bas)):
        varden = (
            f"dubblett mellan {' och '.join(par)}: {antal_nu.get(par, 0)} block "
            f"(baslinjen {antal_bas.get(par, 0)})"
        )
        if antal_nu.get(par, 0) > antal_bas.get(par, 0):
            fynd.samre.append(f"Försämring: {varden}: {'; '.join(rader[par])}")
        elif antal_nu.get(par, 0) < antal_bas.get(par, 0):
            fynd.battre.append(f"Bättre: {varden}")


# --- Grinden -----------------------------------------------------------------


def las_baslinjen(rot: Path) -> dict[str, Any]:
    fil = rot / BASLINJEN
    if not fil.exists():
        raise SystemExit(f"Baslinjen {fil} saknas. Skapa den med `make arkitekturmatt`.")
    baslinjen: dict[str, Any] = json.loads(fil.read_text(encoding="utf-8"))
    return baslinjen


def jamfor(nu: dict[str, Any], bas: dict[str, Any], blocken: list[Dubblettblock]) -> Jamforelsen:
    """Jämför rapporten med baslinjen, mått för mått."""
    fynd = Jamforelsen()
    jamfor_kontexterna(nu["kontexter"], bas["kontexter"], fynd)
    jamfor_cyklerna(nu["cykler"], bas["cykler"], fynd)
    jamfor_dubbletterna(nu["dubbletter"]["par"], bas["dubbletter"]["par"], blocken, fynd)
    return fynd


def skriv_ut(fynd: Jamforelsen) -> None:
    for rad in [*fynd.samre, *fynd.battre]:
        print(rad)
    if fynd.battre:
        print(f"Måtten är bättre än baslinjen. {UPPDATERA}")
    if fynd.samre:
        print(f"Arkitekturgrinden: {len(fynd.samre)} försämringar mot baslinjen.")
    else:
        print("Arkitekturgrinden: inga försämringar mot baslinjen.")


def main() -> None:
    args = argumenten("Jämför arkitekturmåtten med baslinjen (research R42).")
    baslinjen = las_baslinjen(args.rot)
    matningen = mat(args.rot, args.paket)
    fynd = jamfor(matningen.rapport, baslinjen, matningen.dubblettblock)
    skriv_ut(fynd)
    sys.exit(1 if fynd.samre else 0)


if __name__ == "__main__":
    main()
