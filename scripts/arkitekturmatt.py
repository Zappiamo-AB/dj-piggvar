"""Arkitekturmåtten: beroenden, cykler, dubbletter och historik (T272, T274, T276, R42).

Skriptet läser importgrafen för `src/<paket>` med grimp och räknar per kontext fan-in
(kontexterna som importerar den), fan-out (kontexterna den importerar) och instabiliteten
I = fan-out / (fan-in + fan-out), och vilka cykler som finns mellan kontexterna. För varje
publicerad modul (`<paket>.<kontext>`) listas kontexterna som använder den direkt och indirekt.
Kompositionsroten `ingangar` är ingen kontext, men rapporten listar vilka kontexter den
importerar. Importer under `TYPE_CHECKING` räknas inte, som i import-linter.

Dubbletterna hittas med jscpd över `src/` och `frontend/src/`, med tröskeln (antal tokens) ur
baslinjen och utan jscpd:s gränser för stora filer (T283). Kommentarerna `jscpd:ignore-start`
och `jscpd:ignore-end` listas, så att grinden kan säga till om dem (T280). Historiken ur
gitloggen räknas i `arkitekturhistorik.py`, med trösklarna ur baslinjen (T274).

Rapporten är JSON med sorterade nycklar på stdout. Med `--skriv-baslinjen` skrivs den i stället
till baslinjen, utan historikens ändringsfrekvens och ofta ändrade testfiler, som bara står i
rapporten. Trösklarna och undantagen i historiken läses innan baslinjen skrivs, så de behålls
(T281, T327).

    uv run python scripts/arkitekturmatt.py [--rot KATALOG] [--paket NAMN] [--skriv-baslinjen]
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import grimp

from arkitekturhistorik import KOMPOSITIONSROTEN, Trosklarna, historiken

REPOTS_ROT = Path(__file__).resolve().parents[1]
BASLINJEN = Path("config") / "arkitektur-baslinje.json"
STANDARD_MIN_TOKENS = 50  # jscpd:s standard (research R42 punkt 8)
KATALOGER_FOR_DUBBLETTER = ("src", "frontend/src")
# jscpd 5.4.4 hoppar tyst över filer över 1mb (T283). Gränserna anges uttryckligen och så
# högt att ingen fil i projektet når dem.
JSCPD_MAX_STORLEK = "100mb"
JSCPD_MAX_RADER = "1000000"
FILERNA_SOM_JSCPD_LASER = (".py", ".ts", ".tsx")
IGNORE_KOMMENTAR = re.compile(r"jscpd:ignore-(start|end)")
# Delarna av historiken som bara står i rapporten och inte i baslinjen (research R42 punkt 13).
BARA_I_RAPPORTEN = ("andringsfrekvens", "ofta_andrade_testfiler")

Beroenden = dict[str, set[str]]


@dataclass(frozen=True)
class Dubblettblock:
    """Ett block som finns i två filer, med raderna i varje fil."""

    filer: tuple[str, str]
    rader: tuple[str, str]


@dataclass(frozen=True)
class Matningen:
    """Rapporten som JSON-data, och det som grinden namnger utöver rapporten.

    `dubblettblock` är dubbletternas block med rader, och `ignorerade` raderna (`fil:rad`) med
    `jscpd:ignore-start` eller `jscpd:ignore-end`.
    """

    rapport: dict[str, Any]
    dubblettblock: list[Dubblettblock]
    ignorerade: list[str]


# --- Strukturen (grimp) ------------------------------------------------------


def las_importgrafen(rot: Path, paket: str) -> grimp.ImportGraph:
    """Importgrafen för `<rot>/src/<paket>`, utan importer under TYPE_CHECKING och utan cache."""
    sys.path.insert(0, str(rot / "src"))
    return grimp.build_graph(paket, exclude_type_checking_imports=True, cache_dir=None)


def kontexten_for(modul: str, paket: str) -> str | None:
    """Kontexten som modulen ligger i, eller None för rotpaketet."""
    delar = modul.split(".")
    if len(delar) < 2 or delar[0] != paket:
        return None
    return delar[1]


def _andra_kontexter_som_modulen_importerar(
    graf: grimp.ImportGraph, modul: str, paket: str
) -> set[str]:
    kontext = kontexten_for(modul, paket)
    importerade = {
        kontexten_for(importerad, paket)
        for importerad in graf.find_modules_directly_imported_by(modul)
    }
    return {annan for annan in importerade if annan is not None and annan != kontext}


def kontexternas_beroenden(graf: grimp.ImportGraph, paket: str) -> Beroenden:
    """Per kontext (och kompositionsroten): de andra kontexterna som den importerar."""
    beroenden: Beroenden = {
        kontext: set()
        for barn in graf.find_children(paket)
        if (kontext := kontexten_for(barn, paket)) is not None
    }
    for modul in graf.modules:
        kontext = kontexten_for(modul, paket)
        if kontext is not None:
            beroenden[kontext] |= _andra_kontexter_som_modulen_importerar(graf, modul, paket)
    return beroenden


def _utan_kompositionsroten(beroenden: Beroenden) -> Beroenden:
    return {
        kontext: importerade - {KOMPOSITIONSROTEN}
        for kontext, importerade in beroenden.items()
        if kontext != KOMPOSITIONSROTEN
    }


def _importerande(beroenden: Beroenden, kontext: str) -> set[str]:
    return {annan for annan, importerade in beroenden.items() if kontext in importerade}


def _instabilitet(fan_in: int, fan_out: int) -> float:
    """I = fan-out / (fan-in + fan-out), och 0.0 för en kontext utan beroenden."""
    if fan_in + fan_out == 0:
        return 0.0
    return round(fan_out / (fan_in + fan_out), 2)


def _kontexternas_matt(beroenden: Beroenden) -> dict[str, Any]:
    matten = {}
    for kontext, importerade in beroenden.items():
        importerande = _importerande(beroenden, kontext)
        matten[kontext] = {
            "fan_in": sorted(importerande),
            "fan_out": sorted(importerade),
            "instabilitet": _instabilitet(len(importerande), len(importerade)),
        }
    return matten


def _nar(beroenden: Beroenden, start: str) -> set[str]:
    """Kontexterna som `start` importerar direkt eller genom andra kontexter."""
    nadda: set[str] = set()
    att_besoka = list(beroenden[start])
    while att_besoka:
        kontext = att_besoka.pop()
        if kontext in nadda:
            continue
        nadda.add(kontext)
        att_besoka.extend(beroenden.get(kontext, set()))
    return nadda


def _cykler(beroenden: Beroenden) -> list[list[str]]:
    """Grupperna av kontexter som når varandra, sorterade. En grupp är en cykel."""
    nar = {kontext: _nar(beroenden, kontext) for kontext in beroenden}
    grupper = set()
    for kontext, nadda in nar.items():
        grupp = {kontext} | {annan for annan in nadda if kontext in nar[annan]}
        if len(grupp) > 1:
            grupper.add(tuple(sorted(grupp)))
    return [list(grupp) for grupp in sorted(grupper)]


def _publicerade_moduler(beroenden: Beroenden, paket: str) -> dict[str, Any]:
    """Per publicerad modul: kontexterna som importerar den direkt och genom andra kontexter."""
    nar = {kontext: _nar(beroenden, kontext) for kontext in beroenden}
    moduler = {}
    for kontext in beroenden:
        direkt = _importerande(beroenden, kontext)
        alla = {annan for annan, nadda in nar.items() if kontext in nadda}
        moduler[f"{paket}.{kontext}"] = {
            "direkt": sorted(direkt),
            "indirekt": sorted(alla - direkt - {kontext}),
        }
    return moduler


def strukturen(beroenden: Beroenden, paket: str) -> dict[str, Any]:
    """Rapportens del om strukturen: kontexterna, cyklerna, modulerna och kompositionsroten."""
    kontexterna = _utan_kompositionsroten(beroenden)
    return {
        "cykler": _cykler(kontexterna),
        "ingangar": {"importerar": sorted(beroenden.get(KOMPOSITIONSROTEN, set()))},
        "kontexter": _kontexternas_matt(kontexterna),
        "publicerade_moduler": _publicerade_moduler(kontexterna, paket),
    }


# --- Dubbletterna (jscpd) ----------------------------------------------------


def min_tokens_ur_baslinjen(baslinjen: dict[str, Any]) -> int:
    """Tröskeln för jscpd ur baslinjen, eller standardvärdet när den saknas."""
    return int(baslinjen.get("dubbletter", {}).get("min_tokens", STANDARD_MIN_TOKENS))


def _kor_jscpd(kataloger: list[Path], min_tokens: int, utkatalog: Path) -> dict[str, Any]:
    """Kör jscpd från repots node_modules, utan att hämta paket (T228), och läser JSON-rapporten.

    jscpd läser själv en konfigfil i arbetskatalogen och följer `.gitignore`. Ingen av dem
    får gömma dubbletter (T276), så jscpd körs i den tomma utkatalogen med `--no-gitignore`.
    """
    kommando = [
        "npx",
        "--prefix",
        str(REPOTS_ROT),
        "--no-install",
        "jscpd",
        "--silent",
        "--no-gitignore",
        "--absolute",
        "--format",
        "python,typescript",
        "--min-tokens",
        str(min_tokens),
        "--max-size",
        JSCPD_MAX_STORLEK,
        "--max-lines",
        JSCPD_MAX_RADER,
        "--reporters",
        "json",
        "--output",
        str(utkatalog),
        *(str(katalog) for katalog in kataloger),
    ]
    resultat = subprocess.run(kommando, cwd=utkatalog, capture_output=True, text=True, check=False)
    if resultat.returncode != 0:
        raise SystemExit(f"jscpd misslyckades:\n{resultat.stdout}{resultat.stderr}")
    rapport: dict[str, Any] = json.loads(
        (utkatalog / "jscpd-report.json").read_text(encoding="utf-8")
    )
    return rapport


def _relativ(sokvag: str, rot: Path) -> str:
    return Path(sokvag).resolve().relative_to(rot.resolve()).as_posix()


def _blocket(dubblett: dict[str, Any], rot: Path) -> Dubblettblock:
    """Ett block ur jscpd:s rapport, med filerna i bokstavsordning."""
    sidor = sorted(
        (
            _relativ(fil["name"], rot),
            f"{fil['startLoc']['line']}-{fil['endLoc']['line']}",
        )
        for fil in (dubblett["firstFile"], dubblett["secondFile"])
    )
    return Dubblettblock(
        filer=(sidor[0][0], sidor[1][0]),
        rader=(f"{sidor[0][0]}:{sidor[0][1]}", f"{sidor[1][0]}:{sidor[1][1]}"),
    )


def dubblettblocken(rot: Path, min_tokens: int) -> list[Dubblettblock]:
    """Blocken som finns i två olika filer. Dubbletter inom en fil ser CodeScene redan."""
    kataloger = [rot / namn for namn in KATALOGER_FOR_DUBBLETTER if (rot / namn).is_dir()]
    if not kataloger:
        return []
    with tempfile.TemporaryDirectory() as utkatalog:
        rapport = _kor_jscpd(kataloger, min_tokens, Path(utkatalog))
    blocken = [_blocket(dubblett, rot) for dubblett in rapport.get("duplicates", [])]
    return sorted(
        (block for block in blocken if block.filer[0] != block.filer[1]),
        key=lambda block: block.rader,
    )


def dubbletterna(blocken: list[Dubblettblock], min_tokens: int) -> dict[str, Any]:
    """Rapportens del om dubbletterna: tröskeln och antalet block per filpar."""
    per_par = Counter(block.filer for block in blocken)
    return {
        "min_tokens": min_tokens,
        "par": [
            {"filer": list(filer), "antal_block": antal} for filer, antal in sorted(per_par.items())
        ],
    }


def _ignore_i_filen(fil: Path, rot: Path) -> list[str]:
    rader = fil.read_text(encoding="utf-8", errors="replace").splitlines()
    return [
        f"{_relativ(str(fil), rot)}:{nummer}"
        for nummer, rad in enumerate(rader, start=1)
        if IGNORE_KOMMENTAR.search(rad)
    ]


def ignorerade_rader(rot: Path) -> list[str]:
    """Raderna (`fil:rad`) med `jscpd:ignore-start` eller `jscpd:ignore-end` (T280)."""
    filerna = sorted(
        fil
        for namn in KATALOGER_FOR_DUBBLETTER
        for fil in (rot / namn).rglob("*")
        if fil.suffix in FILERNA_SOM_JSCPD_LASER and fil.is_file()
    )
    return [rad for fil in filerna for rad in _ignore_i_filen(fil, rot)]


# --- Rapporten ---------------------------------------------------------------


def las_baslinjen_om_den_finns(rot: Path) -> dict[str, Any]:
    """Baslinjen, eller en tom baslinje när filen saknas eller är tom."""
    fil = rot / BASLINJEN
    if not fil.exists() or not fil.read_text(encoding="utf-8").strip():
        return {}
    baslinjen: dict[str, Any] = json.loads(fil.read_text(encoding="utf-8"))
    return baslinjen


def undantagen_i_baslinjen(baslinjen: dict[str, Any]) -> dict[str, Any]:
    """Undantagen i historiken, som behålls när baslinjen skrivs om (T327, R42 punkt 16)."""
    historik = baslinjen.get("historik", {})
    if "undantag" not in historik:
        return {}
    return {"undantag": historik["undantag"]}


def mat(rot: Path, paket: str) -> Matningen:
    """Räknar fram rapporten för paketet under `<rot>/src`, och dubbletterna och historiken."""
    baslinjen = las_baslinjen_om_den_finns(rot)
    beroenden = kontexternas_beroenden(las_importgrafen(rot, paket), paket)
    min_tokens = min_tokens_ur_baslinjen(baslinjen)
    trosklarna = Trosklarna.ur_baslinjen(baslinjen.get("historik", {}))
    blocken = dubblettblocken(rot, min_tokens)
    rapport = strukturen(beroenden, paket) | {
        "dubbletter": dubbletterna(blocken, min_tokens),
        "historik": historiken(rot, paket, trosklarna) | undantagen_i_baslinjen(baslinjen),
    }
    return Matningen(rapport=rapport, dubblettblock=blocken, ignorerade=ignorerade_rader(rot))


def som_baslinje(rapport: dict[str, Any]) -> dict[str, Any]:
    """Rapporten utan de delar av historiken som bara står i rapporten."""
    historik = {
        nyckel: varde
        for nyckel, varde in rapport["historik"].items()
        if nyckel not in BARA_I_RAPPORTEN
    }
    return rapport | {"historik": historik}


def som_json(rapport: dict[str, Any]) -> str:
    """Rapporten som JSON med sorterade nycklar, så att samma kod ger samma text."""
    return json.dumps(rapport, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def tolken(beskrivning: str) -> argparse.ArgumentParser:
    """Tolken för argumenten som måtten, grinden och spårningen tar."""
    tolk = argparse.ArgumentParser(description=beskrivning)
    tolk.add_argument("--rot", type=Path, default=REPOTS_ROT, help="projektets rot")
    tolk.add_argument("--paket", default="djpiggvar", help="paketet under <rot>/src")
    return tolk


def argumenten(beskrivning: str) -> argparse.Namespace:
    """Argumenten som både måtten och grinden tar."""
    return tolken(beskrivning).parse_args()


def main() -> None:
    tolk = tolken("Skriver arkitekturmåtten som JSON (research R42).")
    tolk.add_argument(
        "--skriv-baslinjen",
        action="store_true",
        help="skriv måtten till baslinjen i stället för till stdout (make arkitekturbaslinje)",
    )
    args = tolk.parse_args()
    rapport = mat(args.rot, args.paket).rapport
    if args.skriv_baslinjen:
        (args.rot / BASLINJEN).write_text(som_json(som_baslinje(rapport)), encoding="utf-8")
    else:
        sys.stdout.write(som_json(rapport))


if __name__ == "__main__":
    main()
