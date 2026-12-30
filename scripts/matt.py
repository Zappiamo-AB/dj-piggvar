"""Måtten i varje PR och historiken efter merge (T292, spec 002 US5 scenario 12–14 och 21, R43).

Jobbet `tackning` i CI räknar fram måtten (research R43 punkt 12), och jobbet
`matt_kommentar` skriver en kommentar på PR:en med en tabell och trendgrafer i Mermaid. Det
jobbet kör skriptet från `main` och tar bara tal ur måtten (T316, research R48 punkt 4).
Kommentaren börjar med en dold markör, så att nästa push uppdaterar samma kommentar (punkt
13). *Bocka av* lägger efter varje merge till en rad i `docs/matt/historik.json` med måtten
från PR:ens sista körning (punkt 14). Ett mått som saknas, till exempel e2e när sajtjobbet
hoppades över, är `null` och står som "saknas".

Kommandona:

    uv run python scripts/matt_insamling.py [--rot KATALOG] [--data KATALOG] > matt.json
    python3 scripts/matt.py kommentar --matten matt.json --lanken URL > kommentar.md
    gh api ... --jq '.[] | {id, body, user: {login: .user.login}}' \
        | python3 scripts/matt.py kommentar-id
    python3 scripts/matt.py historik --matten matt.json --commit SHA --datum DATUM --pr NUMMER

Skriptet använder bara standardbiblioteket, så att *Bocka av* kan köra det med datorns Python
utan `uv sync`. Måtten räknas fram av `matt_insamling.py`, som läser täckningen, kravmatrisen
och arkitekturen med `tackning.py`, `kravmatris.py` och `arkitekturmatt.py`.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPOTS_ROT = Path(__file__).resolve().parents[1]
HISTORIKEN = Path("docs") / "matt" / "historik.json"
MARKOR = "<!-- djpiggvar-matt: täckning och arkitektur (research R43 punkt 13) -->"
FONSTRET = 20  # mergar i trenden (punkt 12)
SAKNAS = "saknas"
# Bara kommentarer från CI räknas, så att en kopierad markör inte tar över (T294).
CI_ANVANDAREN = "github-actions[bot]"

Varde = float | int | None


@dataclass(frozen=True)
class Matt:
    """Ett mått i kommentaren: nyckeln i historiken, namnet i tabellen och grafen det ritas i.
    Ett mått i en graf har också ett kort namn, till grafens förklaring (R43 punkt 23)."""

    nyckel: str
    namn: str
    procent: bool = False
    graf: str | None = None
    kort_namn: str = ""


TACKNINGEN = "tackning"
ARKITEKTUREN = "arkitektur"

MATTEN = (
    Matt(
        "tackning",
        "Täckning i Python, make test och make sajttest (grindens tal)",
        True,
        TACKNINGEN,
        "Python",
    ),
    Matt(
        "tackning_typescript",
        "Täckning av `frontend/src/*.ts` under e2e",
        True,
        TACKNINGEN,
        "TypeScript",
    ),
    Matt("scenarier_med_test", "Acceptansscenarier med test"),
    Matt("luckor", "Acceptansscenarier utan test (luckor)"),
    Matt("avvikelser", "Avvikelser i kravmatrisen"),
    Matt("cykler", "Cykler mellan kontexter", graf=ARKITEKTUREN, kort_namn="Cykler"),
    Matt("beroenden", "Beroenden mellan kontexter", graf=ARKITEKTUREN, kort_namn="Beroenden"),
    Matt(
        "par",
        "Par i olika kontexter som ändras ihop",
        graf=ARKITEKTUREN,
        kort_namn="Par som ändras ihop",
    ),
    Matt("dubbletter", "Dubblerade block", graf=ARKITEKTUREN, kort_namn="Dubbletter"),
)

GRAFERNA = {
    TACKNINGEN: ("Täckning i procent", 'y-axis "Procent" 0 --> 100'),
    ARKITEKTUREN: ("Arkitekturens antal", 'y-axis "Antal"'),
}


# --- Tabellen --------------------------------------------------------------------


def _talet(varde: float | int, matt: Matt) -> str:
    if matt.procent:
        return f"{varde:.1f}".replace(".", ",")
    return str(varde)


def _vardet(varde: Varde, matt: Matt) -> str:
    if varde is None:
        return SAKNAS
    return _talet(varde, matt) + (" %" if matt.procent else "")


def _skillnaden(pr_vardet: Varde, main_vardet: Varde, matt: Matt) -> str:
    if pr_vardet is None or main_vardet is None:
        return SAKNAS
    skillnad = round(pr_vardet - main_vardet, 1) if matt.procent else pr_vardet - main_vardet
    if skillnad == 0:
        return "±0"
    tecken = "+" if skillnad > 0 else "-"
    return tecken + _talet(abs(skillnad), matt)


def tabellen(matten: dict[str, Varde], main: dict[str, Varde]) -> list[str]:
    """En rad per mått med PR:ens värde, värdet på `main` och skillnaden."""
    rader = ["| Mått | PR | main | Skillnad |", "|------|---:|-----:|---------:|"]
    for matt in MATTEN:
        pr_vardet, main_vardet = matten.get(matt.nyckel), main.get(matt.nyckel)
        celler = [
            matt.namn,
            _vardet(pr_vardet, matt),
            _vardet(main_vardet, matt),
            _skillnaden(pr_vardet, main_vardet, matt),
        ]
        rader.append("| " + " | ".join(celler) + " |")
    return rader


# --- Trendgraferna ---------------------------------------------------------------


def _med_senaste_kanda(varden: list[Varde]) -> list[Varde]:
    """Ett värde som saknas får det senaste kända värdet före det (research R43 punkt 12)."""
    ifyllda: list[Varde] = []
    senaste: Varde = None
    for varde in varden:
        senaste = varde if varde is not None else senaste
        ifyllda.append(senaste)
    return ifyllda


def _med_forsta_kanda(varden: list[Varde]) -> list[Varde]:
    """Värdena som saknas i början får det första kända värdet."""
    forsta = next((varde for varde in varden if varde is not None), None)
    return [forsta if varde is None else varde for varde in varden]


def punkterna(
    matt: Matt, matten: dict[str, Varde], historiken: list[dict[str, Any]]
) -> list[Varde]:
    """Måttets punkter: mergarna i fönstret och PR:ens värde sist. Det senaste kända värdet
    söks i hela historiken, också före fönstret. Saknas måttet överallt är alla None."""
    alla = [rad["matt"].get(matt.nyckel) for rad in historiken] + [matten.get(matt.nyckel)]
    fonstret = _med_senaste_kanda(alla)[-(FONSTRET + 1) :]
    return _med_forsta_kanda(fonstret)


def _linjen(kort_namn: str, punkter: list[Varde]) -> str:
    """Linjen med sitt namn, som Mermaid visar i grafens förklaring (R43 punkt 23)."""
    vardena = ", ".join(str(punkt) for punkt in punkter)
    return f'    line "{kort_namn}" [{vardena}]'


def grafen(graf: str, matten: dict[str, Varde], historiken: list[dict[str, Any]]) -> list[str]:
    """En graf i Mermaid med en linje per mått: mergarna i fönstret och PR:ens värde sist.
    Ett mått som saknas i alla punkter får ingen linje."""
    titeln, y_axeln = GRAFERNA[graf]
    kategorier = [f'"#{rad["pr"]}"' for rad in historiken[-FONSTRET:]] + ['"PR"']
    linjerna = {
        matt.kort_namn: punkterna(matt, matten, historiken) for matt in MATTEN if matt.graf == graf
    }
    linjerna = {namn: punkter for namn, punkter in linjerna.items() if punkter[0] is not None}
    if not linjerna:
        return [f"{titeln}: inga mått att visa."]
    rader = ["```mermaid", "xychart-beta", f'    title "{titeln}"']
    rader += [f"    x-axis [{', '.join(kategorier)}]", f"    {y_axeln}"]
    rader += [_linjen(namn, punkter) for namn, punkter in linjerna.items()]
    ordningen = "; ".join(linjerna)
    return [*rader, "```", f"Linjerna i ordning: {ordningen}."]


def graferna(matten: dict[str, Varde], historiken: list[dict[str, Any]]) -> list[str]:
    """Trendgraferna över de senaste mergarna, eller inget när historiken är tom."""
    if not historiken:
        return ["Historiken är tom, så trenden visas från nästa merge."]
    rubrik = f"Trenden över mergarna till `main`, högst de senaste {FONSTRET}, och PR:ens värde:"
    return [
        rubrik,
        "",
        *grafen(TACKNINGEN, matten, historiken),
        "",
        *grafen(ARKITEKTUREN, matten, historiken),
    ]


# --- Kommentaren -----------------------------------------------------------------


def _main_raden(historiken: list[dict[str, Any]]) -> str:
    if not historiken:
        return "Historiken i `docs/matt/historik.json` är tom, så `main` saknas."
    senaste = historiken[-1]
    return f"`main` är måtten efter #{senaste['pr']} ({senaste['commit'][:7]}, {senaste['datum']})."


def kommentar(matten: dict[str, Varde], historiken: list[dict[str, Any]], lanken: str) -> str:
    """Kommentarens Markdown med markören, tabellen, graferna och länken till rapporterna."""
    main = historiken[-1]["matt"] if historiken else {}
    rader = [
        MARKOR,
        "### Täckning och arkitektur",
        "",
        _main_raden(historiken),
        "",
        *tabellen(matten, main),
        "",
        *graferna(matten, historiken),
        "",
        f"De fullständiga rapporterna står i [jobbets sammanfattning]({lanken}).",
    ]
    return "\n".join(rader) + "\n"


def _ar_mattens_kommentar(kommentaren: dict[str, Any]) -> bool:
    """Sant när kommentaren börjar med markören och är skriven av CI. En kommentar som bara
    citerar markören, som agentgranskningen, räknas inte (T317). En borttagen användare är
    `null`."""
    anvandaren = kommentaren.get("user") or {}
    texten = kommentaren.get("body") or ""
    return anvandaren.get("login") == CI_ANVANDAREN and texten.startswith(MARKOR)


def kommentar_att_uppdatera(kommentarerna: list[dict[str, Any]]) -> int | None:
    """Id:t för PR:ens kommentar som börjar med markören och är från `github-actions[bot]`,
    eller None när en ny ska skrivas (T294, T317)."""
    for kommentaren in kommentarerna:
        if _ar_mattens_kommentar(kommentaren):
            identitet: int = kommentaren["id"]
            return identitet
    return None


# --- Historiken ------------------------------------------------------------------


def las_historiken(fil: Path) -> list[dict[str, Any]]:
    if not fil.exists():
        return []
    historiken: list[dict[str, Any]] = json.loads(fil.read_text(encoding="utf-8"))
    return historiken


def lagg_till_i_historiken(fil: Path, **raden: Any) -> None:
    """Lägger till en rad i historiken. Raden anges med nyckelorden `commit` (merge-commiten),
    `datum`, `pr` (PR:ens nummer) och `matten`."""
    historiken = las_historiken(fil)
    historiken.append(
        {
            "commit": raden["commit"],
            "datum": raden["datum"],
            "pr": raden["pr"],
            "matt": raden["matten"],
        }
    )
    fil.write_text(json.dumps(historiken, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# --- Kommandona ------------------------------------------------------------------


# --- Måtten från jobbet som kör PR:ens kod ---------------------------------------------
#
# Måtten kommer som en artefakt från ett jobb som kör PR:ens kod. Kommentaren får markören och
# räknas därför som betrodd text, så bara kända mått med tal eller `null` släpps igenom (T316,
# spec 002 US6 scenario 9, research R48 punkt 4).

KANDA_MATT = frozenset(matt.nyckel for matt in MATTEN)


def _ar_ett_tal(varde: object) -> bool:
    """Sant för ett heltal eller decimaltal. `True` och `False` räknas inte, fast de är `int`."""
    return isinstance(varde, (int, float)) and not isinstance(varde, bool)


def _kontrollera_mattet(nyckel: str, varde: object) -> None:
    if nyckel not in KANDA_MATT:
        raise ValueError(f"okänt mått i måtten: {nyckel!r}")
    if varde is not None and not _ar_ett_tal(varde):
        raise ValueError(f"måttet {nyckel!r} är inte ett tal: {varde!r}")


def kontrollera_matten(matten: object) -> dict[str, Varde]:
    """Måtten tillbaka när varje mått är känt och dess värde ett tal eller `None`, annars ett
    `ValueError` som namnger värdet."""
    if not isinstance(matten, dict):
        raise ValueError(f"måtten är inte ett objekt: {matten!r}")
    for nyckel, varde in matten.items():
        _kontrollera_mattet(str(nyckel), varde)
    return matten


def _las_matten(fil: Path) -> dict[str, Varde]:
    return kontrollera_matten(json.loads(fil.read_text(encoding="utf-8")))


def _kor_kommentar(args: argparse.Namespace) -> None:
    historiken = las_historiken(args.rot / HISTORIKEN)
    sys.stdout.write(kommentar(_las_matten(args.matten), historiken, args.lanken))


def _kor_kommentar_id(args: argparse.Namespace) -> None:
    del args
    kommentarerna = [json.loads(rad) for rad in sys.stdin if rad.strip()]
    identitet = kommentar_att_uppdatera(kommentarerna)
    print("" if identitet is None else identitet)


def _kor_historik(args: argparse.Namespace) -> None:
    lagg_till_i_historiken(
        args.rot / HISTORIKEN,
        commit=args.commit,
        datum=args.datum,
        pr=args.pr,
        matten=_las_matten(args.matten),
    )


def tolken() -> argparse.ArgumentParser:
    tolk = argparse.ArgumentParser(description="Måtten i varje PR och historiken (research R43).")
    tolk.add_argument("--rot", type=Path, default=REPOTS_ROT, help="projektets rot")
    kommandon = tolk.add_subparsers(required=True)
    text = kommandon.add_parser("kommentar", help="skriv kommentaren till PR:en")
    text.add_argument("--matten", type=Path, required=True, help="måtten från matt_insamling.py")
    text.add_argument("--lanken", required=True, help="länken till jobbets sammanfattning")
    text.set_defaults(kor=_kor_kommentar)
    identitet = kommandon.add_parser("kommentar-id", help="id:t för kommentaren att uppdatera")
    identitet.set_defaults(kor=_kor_kommentar_id)
    rad = kommandon.add_parser("historik", help="lägg till en rad i historiken")
    rad.add_argument("--matten", type=Path, required=True, help="måtten från matt_insamling.py")
    rad.add_argument("--commit", required=True, help="merge-commiten")
    rad.add_argument("--datum", required=True, help="datumet, ÅÅÅÅ-MM-DD")
    rad.add_argument("--pr", type=int, required=True, help="PR:ens nummer")
    rad.set_defaults(kor=_kor_historik)
    return tolk


def main() -> None:
    args = tolken().parse_args()
    try:
        args.kor(args)
    except ValueError as fel:
        sys.exit(f"matt.py: {fel}")


if __name__ == "__main__":
    main()
