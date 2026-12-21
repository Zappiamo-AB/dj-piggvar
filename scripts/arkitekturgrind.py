"""Arkitekturgrinden: måtten jämförs med baslinjen (T273, T274, T276, T280, T282, R42).

Grinden räknar fram rapporten med `arkitekturmatt.py` och jämför den med
`config/arkitektur-baslinje.json`. Varje försämring blir ett fynd som namnger kontexten,
cykeln eller filerna, värdet och baslinjens värde:

- en kontext som inte finns i baslinjen,
- en ny kontext bland dem som importerar en kontext (fan-in) eller som den importerar (fan-out),
- en ny cykel mellan kontexter, eller en ny kontext i en cykel som finns i baslinjen,
- ett nytt filpar med dubbletter, eller fler block i ett par än i baslinjen,
- en kommentar `jscpd:ignore-start` eller `jscpd:ignore-end`, som gömmer dubbletter för jscpd,
- ett nytt par filer i olika kontexter som ändras ihop minst så ofta som tröskeln anger, utom
  i ett kontextpar med ett undantag som gäller (T327, research R42 punkt 16),
- ett undantag i baslinjen som har gått ut och ska tas bort.

Instabiliteten, de publicerade modulernas användare, kompositionsroten, ändringsfrekvensen och
de ofta ändrade testfilerna styr inte grinden (research R42 punkt 7, 10 och 13). Det som blev
bättre skrivs ut med ett förslag att uppdatera baslinjen, men grinden ändrar den aldrig själv.
Returkoden är 1 när något blev sämre.

    uv run python scripts/arkitekturgrind.py [--rot KATALOG] [--paket NAMN]
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from arkitekturmatt import BASLINJEN, Dubblettblock, Matningen, argumenten, mat
from arkitekturundantag import Undantagen, Undantaget, las_undantagen

UPPDATERA = "Uppdatera baslinjen med `make arkitekturbaslinje` och motivera ändringen i PR:en."


@dataclass
class Jamforelsen:
    """Fynden: undantagen som gäller, det som blev sämre och det som blev bättre."""

    undantag: list[str] = field(default_factory=list)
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


Cykel = frozenset[str]


def _namnen(cykel: Cykel) -> str:
    return ", ".join(sorted(cykel))


def _jamfor_ny_cykel(cykel: Cykel, cykler_bas: set[Cykel], fynd: Jamforelsen) -> None:
    """En cykel som inte finns i baslinjen: helt ny, större eller mindre än en i baslinjen."""
    mindre = [gammal for gammal in cykler_bas if gammal < cykel]
    storre = [gammal for gammal in cykler_bas if cykel < gammal]
    if storre:
        fynd.battre.append(
            f"Bättre: cykeln mellan kontexterna {_namnen(storre[0])} har krympt till "
            f"{_namnen(cykel)}"
        )
    elif mindre:
        nya = cykel - frozenset().union(*mindre)
        fynd.samre.append(
            f"Försämring: cykeln mellan kontexterna {'; '.join(sorted(map(_namnen, mindre)))} "
            f"har vuxit till {_namnen(cykel)}, nya kontexter i cykeln: {_namnen(nya) or 'inga'}"
        )
    else:
        fynd.samre.append(f"Försämring: ny cykel mellan kontexterna {_namnen(cykel)}")


def _finns_kvar_i_nagon(cykel: Cykel, cykler: set[Cykel]) -> bool:
    """Om cykeln, eller en större eller mindre cykel med samma kontexter, finns bland cyklerna."""
    return any(cykel <= annan or annan <= cykel for annan in cykler)


def jamfor_cyklerna(nu: list[list[str]], bas: list[list[str]], fynd: Jamforelsen) -> None:
    """Jämför cyklerna. En cykel som har vuxit eller krympt jämförs med den gamla (T282)."""
    cykler_nu = {frozenset(cykel) for cykel in nu}
    cykler_bas = {frozenset(cykel) for cykel in bas}
    for cykel in sorted(cykler_nu - cykler_bas, key=_namnen):
        _jamfor_ny_cykel(cykel, cykler_bas, fynd)
    for cykel in sorted(cykler_bas - cykler_nu, key=_namnen):
        if not _finns_kvar_i_nagon(cykel, cykler_nu):
            fynd.battre.append(
                f"Bättre: cykeln mellan kontexterna {_namnen(cykel)} finns inte längre"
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


def jamfor_ignore(ignorerade: list[str], fynd: Jamforelsen) -> None:
    """Varje kommentar som gömmer dubbletter för jscpd är en försämring (T280)."""
    for rad in ignorerade:
        fynd.samre.append(
            f"Försämring: {rad} har jscpd:ignore, som gömmer dubbletter för grinden. "
            "Ta bort kommentaren och rätta dubbletten."
        )


# --- Historiken --------------------------------------------------------------


def _antal_commits_per_par(par: list[dict[str, Any]]) -> dict[tuple[str, ...], int]:
    return {tuple(sorted(rad["filer"])): int(rad["antal_commits"]) for rad in par}


def jamfor_historiken(
    nu: list[dict[str, Any]], bas: list[dict[str, Any]], undantagen: Undantagen, fynd: Jamforelsen
) -> None:
    """Ett nytt par filer i olika kontexter över tröskeln är en försämring (R42 punkt 13).

    Ett nytt par i ett kontextpar med ett undantag som gäller prövas inte (R42 punkt 16).
    """
    antal_nu = _antal_commits_per_par(nu)
    antal_bas = _antal_commits_per_par(bas)
    nya = [par for par in set(antal_nu) - set(antal_bas) if not undantagen.galler_for(par)]
    for par in sorted(nya):
        fynd.samre.append(
            f"Försämring: {' och '.join(par)} ligger i olika kontexter och har ändrats i samma "
            f"commit {antal_nu[par]} gånger (baslinjen 0)"
        )
    for par in sorted(set(antal_bas) - set(antal_nu)):
        fynd.battre.append(
            f"Bättre: {' och '.join(par)} ändras inte längre ihop så ofta som tröskeln anger"
        )


def jamfor_undantagen(undantagen: list[Undantaget], fynd: Jamforelsen) -> None:
    """Undantagen som gäller skrivs ut, och ett som har gått ut är en försämring."""
    for undantaget in undantagen:
        if undantaget.galler:
            fynd.undantag.append(undantaget.galler_text())
        else:
            fynd.samre.append(undantaget.gatt_ut_text())


# --- Grinden -----------------------------------------------------------------


def las_baslinjen(rot: Path) -> dict[str, Any]:
    fil = rot / BASLINJEN
    if not fil.exists():
        raise SystemExit(f"Baslinjen {fil} saknas. Skapa den med `make arkitekturbaslinje`.")
    baslinjen: dict[str, Any] = json.loads(fil.read_text(encoding="utf-8"))
    return baslinjen


def jamfor(
    matningen: Matningen, bas: dict[str, Any], undantagen: list[Undantaget], paket: str
) -> Jamforelsen:
    """Jämför mätningen med baslinjen, mått för mått."""
    nu = matningen.rapport
    fynd = Jamforelsen()
    jamfor_undantagen(undantagen, fynd)
    jamfor_kontexterna(nu["kontexter"], bas["kontexter"], fynd)
    jamfor_cyklerna(nu["cykler"], bas["cykler"], fynd)
    jamfor_dubbletterna(
        nu["dubbletter"]["par"], bas["dubbletter"]["par"], matningen.dubblettblock, fynd
    )
    jamfor_ignore(matningen.ignorerade, fynd)
    jamfor_historiken(
        nu["historik"]["par"],
        bas.get("historik", {}).get("par", []),
        Undantagen.som_galler(undantagen, paket),
        fynd,
    )
    return fynd


def skriv_ut(fynd: Jamforelsen) -> None:
    for rad in [*fynd.undantag, *fynd.samre, *fynd.battre]:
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
    undantagen = las_undantagen(args.rot, baslinjen.get("historik", {}))
    matningen = mat(args.rot, args.paket)
    fynd = jamfor(matningen, baslinjen, undantagen, args.paket)
    skriv_ut(fynd)
    sys.exit(1 if fynd.samre else 0)


if __name__ == "__main__":
    main()
