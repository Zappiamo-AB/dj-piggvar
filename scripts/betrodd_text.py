"""Text från betrodda avsändare (T309, spec 002 US6, research R48).

Agenterna läser issues, PR-texter och kommentarer med det här skriptet, inte med `gh` direkt.
Text från en avsändare som inte står i `config/betrodda.toml` ersätts med en rad som säger att
den är utelämnad och namnger avsändaren. En avsändare räknas på sitt inloggningsnamn hos
GitHub, inte på commitens författare, som går att förfalska.

    uv run python scripts/betrodd_text.py issue 12   # issuen med kommentarerna
    uv run python scripts/betrodd_text.py pr 12      # PR:en med commits, kommentarer, granskningar
    python3 scripts/betrodd_text.py granskas 12      # 0 när all text är betrodd, annars 3 och skäl
    uv run python scripts/betrodd_text.py kort 12    # id:t för issuens kort på projektboarden
    uv run python scripts/betrodd_text.py status 12  # kortets id och fältet Status på boarden
    python3 scripts/betrodd_text.py hook             # PreToolUse-hook, anropet som JSON på stdin

Listan läses bredvid skriptet (`LISTAN`), så jobbet `granska` får listan från `main` när det
kör skriptet från sin utcheckning av `main` (R48 punkt 3).

Hooken nekar `gh`-kommandon och `WebFetch`-anrop som läser sådan text direkt, och hänvisar hit
(R48 punkt 2). Hooken körs med datorns `python3` (3.9), så modulen använder bara
standardbiblioteket och ingen syntax från senare versioner. `tomllib` (3.11) hämtas först när
listan läses, vilket hooken inte gör.
"""

from __future__ import annotations

import argparse
import importlib
import json
import re
import shlex
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

LISTAN = Path(__file__).resolve().parents[1] / "config" / "betrodda.toml"
REPOT = "repos/{owner}/{repo}"
REPOTS_NAMN = "Zappiamo-AB/dj-piggvar"
PROJEKTET = ("1", "--owner", "Zappiamo-AB")
KORT_GRANS = "1000"  # fler kort än boarden har, så att `gh` hämtar alla

TILLAT = 0
NEKA = 2  # hooken nekar anropet
OBETRODD = 3  # `granskas`: PR:en har text från en obetrodd avsändare

UTELAMNAD = "*Texten är utelämnad: den är från en obetrodd avsändare ({avsandare}).*"
OKAND_AVSANDARE = "en borttagen användare"


# --- Listan ----------------------------------------------------------------------


@dataclass(frozen=True)
class Betrodda:
    """De betrodda avsändarna (R48 punkt 1).

    `avsandare` är betrodda för all text. `med_markor` är betrodda bara för en kommentar som
    börjar med en av `markorer`, och för radkommentarer och granskningar med tom text.
    `verktygsbotar` är inte betrodda, så deras text utelämnas, men de gör inte att
    agentgranskningen hoppas över (R48 punkt 1, *Verktygsbotar*).
    """

    avsandare: frozenset[str]
    med_markor: frozenset[str]
    markorer: tuple[str, ...]
    verktygsbotar: frozenset[str] = frozenset()


def las_betrodda(fil: Path = LISTAN) -> Betrodda:
    """Listan i `config/betrodda.toml`. Kräver Python 3.11 eller senare, till exempel med `uv`.

    `tomllib` hämtas här och inte överst i filen, eftersom hooken körs med Python 3.9, där
    modulen saknas."""
    tomllib = importlib.import_module("tomllib")
    with fil.open("rb") as innehall:
        listan = tomllib.load(innehall)
    return Betrodda(
        avsandare=frozenset(listan["avsandare"]),
        med_markor=frozenset(listan["med_markor"]),
        markorer=tuple(listan["markorer"]),
        verktygsbotar=frozenset(listan.get("verktygsbotar", [])),
    )


# --- Svaren från GitHub ------------------------------------------------------------


@dataclass(frozen=True)
class IssueSvaren:
    """Svaren från `issues/<n>` och `issues/<n>/comments`."""

    issue: dict[str, Any]
    kommentarer: list[dict[str, Any]]


@dataclass(frozen=True)
class PrSvaren:
    """Svaren från `pulls/<n>`, `issues/<n>/comments`, `pulls/<n>/reviews`,
    `pulls/<n>/comments` (radkommentarerna) och `pulls/<n>/commits`."""

    pr: dict[str, Any]
    kommentarer: list[dict[str, Any]]
    granskningar: list[dict[str, Any]]
    radkommentarer: list[dict[str, Any]]
    commits: list[dict[str, Any]]


@dataclass(frozen=True)
class Inlagg:
    """En kommentar, granskning eller radkommentar. `utan_markor` är sant när en avsändare i
    `med_markor` är betrodd för inlägget utan markör."""

    slag: str
    avsandare: str | None
    text: str
    utan_markor: bool = False


def _avsandaren(svar: dict[str, Any]) -> str | None:
    """Inloggningsnamnet. GitHub ger `null` för en borttagen användare."""
    anvandaren = svar.get("user") or {}
    login = anvandaren.get("login")
    return None if login is None else str(login)


def _texten(svar: dict[str, Any]) -> str:
    return str(svar.get("body") or "")


def _kommentaren(svar: dict[str, Any]) -> Inlagg:
    return Inlagg("Kommentar", _avsandaren(svar), _texten(svar))


def _granskningen(svar: dict[str, Any]) -> Inlagg:
    """Granskningen som GitHub skapar runt radkommentarer har tom text (R48 punkt 1)."""
    texten = _texten(svar)
    slag = f"Granskning ({svar.get('state', '')})"
    return Inlagg(slag, _avsandaren(svar), texten, utan_markor=texten.strip() == "")


def _radkommentaren(svar: dict[str, Any]) -> Inlagg:
    """Radkommentarer från `med_markor` är betrodda utan markör (R48 punkt 1)."""
    platsen = f"`{svar.get('path', '')}`, rad {svar.get('line')}"
    texten = f"{platsen}:\n{_texten(svar)}"
    return Inlagg("Radkommentar", _avsandaren(svar), texten, utan_markor=True)


# --- Vem är betrodd ----------------------------------------------------------------


def _ar_betrott(inlagg: Inlagg, betrodda: Betrodda) -> bool:
    if inlagg.avsandare in betrodda.avsandare:
        return True
    if inlagg.avsandare not in betrodda.med_markor:
        return False
    return inlagg.utan_markor or inlagg.text.startswith(betrodda.markorer)


def _ar_betrodd_forfattare(svar: dict[str, Any], betrodda: Betrodda) -> bool:
    """Titeln, texten och commit-meddelandena är författarens. Ingen markör gäller för dem."""
    return _avsandaren(svar) in betrodda.avsandare


def _namnet(avsandare: str | None) -> str:
    return OKAND_AVSANDARE if avsandare is None else avsandare


def _utelamnad(avsandare: str | None) -> str:
    return UTELAMNAD.format(avsandare=_namnet(avsandare))


# --- Texten ------------------------------------------------------------------------


def _inlagget(inlagg: Inlagg, betrodda: Betrodda) -> list[str]:
    rubrik = f"### {inlagg.slag} från {_namnet(inlagg.avsandare)}"
    text = inlagg.text if _ar_betrott(inlagg, betrodda) else _utelamnad(inlagg.avsandare)
    return [rubrik, "", text, ""]


def _avsnitt(rubrik: str, inlaggen: list[Inlagg], betrodda: Betrodda) -> list[str]:
    if not inlaggen:
        return []
    rader = [f"## {rubrik}", ""]
    for inlagg in inlaggen:
        rader += _inlagget(inlagg, betrodda)
    return rader


def _huvudet(slag: str, svar: dict[str, Any], betrodda: Betrodda) -> list[str]:
    """Rubriken med titeln och texten, eller en rad om att de är utelämnade."""
    avsandare = _avsandaren(svar)
    forfattaren = f"Författare: {_namnet(avsandare)}"
    if not _ar_betrodd_forfattare(svar, betrodda):
        return [f"# {slag} #{svar.get('number')}", forfattaren, "", _utelamnad(avsandare), ""]
    titeln = f"# {slag} #{svar.get('number')}: {svar.get('title') or ''}"
    return [titeln, forfattaren, "", _texten(svar), ""]


def _commitsen(svaren: PrSvaren, betrodda: Betrodda) -> list[str]:
    """Commit-meddelandena räknas som PR-författarens, eftersom commitens författare går att
    förfalska (R48 punkt 1)."""
    if not svaren.commits or not _ar_betrodd_forfattare(svaren.pr, betrodda):
        return []
    rader = ["## Commits", ""]
    for commit in svaren.commits:
        rader += [f"### {str(commit.get('sha', ''))[:7]}", "", commit["commit"]["message"], ""]
    return rader


def _text(rader: list[str]) -> str:
    return "\n".join(rader).rstrip() + "\n"


def issue_text(svaren: IssueSvaren, betrodda: Betrodda) -> str:
    """Issuen med kommentarerna. Text från en obetrodd avsändare är utelämnad."""
    kommentarerna = [_kommentaren(svar) for svar in svaren.kommentarer]
    return _text(
        [
            *_huvudet("Issue", svaren.issue, betrodda),
            *_avsnitt("Kommentarer", kommentarerna, betrodda),
        ]
    )


def _pr_ens_inlagg(svaren: PrSvaren) -> dict[str, list[Inlagg]]:
    return {
        "Kommentarer": [_kommentaren(svar) for svar in svaren.kommentarer],
        "Granskningar": [_granskningen(svar) for svar in svaren.granskningar],
        "Radkommentarer": [_radkommentaren(svar) for svar in svaren.radkommentarer],
    }


def pr_text(svaren: PrSvaren, betrodda: Betrodda) -> str:
    """PR:en med commits, kommentarer, granskningar och radkommentarer. Text från en obetrodd
    avsändare är utelämnad."""
    rader = [*_huvudet("PR", svaren.pr, betrodda), *_commitsen(svaren, betrodda)]
    for rubrik, inlaggen in _pr_ens_inlagg(svaren).items():
        rader += _avsnitt(rubrik, inlaggen, betrodda)
    return _text(rader)


def _stoppar_granskningen(inlagg: Inlagg, betrodda: Betrodda) -> bool:
    """Obetrodd text stoppar granskningen, utom text från en verktygsbot (R48 punkt 1)."""
    if inlagg.avsandare in betrodda.verktygsbotar:
        return False
    return not _ar_betrott(inlagg, betrodda)


def _obetrodda_avsandare(svaren: PrSvaren, betrodda: Betrodda) -> list[str]:
    """Författaren och de som har skrivit på PR:en vars text stoppar granskningen."""
    obetrodda = [
        _namnet(inlagg.avsandare)
        for inlaggen in _pr_ens_inlagg(svaren).values()
        for inlagg in inlaggen
        if _stoppar_granskningen(inlagg, betrodda)
    ]
    if not _ar_betrodd_forfattare(svaren.pr, betrodda):
        obetrodda.append(_namnet(_avsandaren(svaren.pr)))
    return sorted(set(obetrodda))


def skal_att_inte_granska(svaren: PrSvaren, betrodda: Betrodda) -> str | None:
    """`None` när författaren och alla som har kommenterat eller granskat PR:en är betrodda,
    annars skälet att agentgranskningen i CI hoppas över (R48 punkt 3)."""
    obetrodda = _obetrodda_avsandare(svaren, betrodda)
    if not obetrodda:
        return None
    return (
        f"PR:en har text från en obetrodd avsändare ({', '.join(obetrodda)}), så "
        "agentgranskningen i CI hoppas över. Granska PR:en med /granska-pr i en lokal session."
    )


# --- Hämtningen från GitHub ----------------------------------------------------------


def _gh(*argument: str) -> str:
    return subprocess.run(("gh", *argument), check=True, capture_output=True, text=True).stdout


def _alla_sidor(sokvag: str) -> list[dict[str, Any]]:
    """Alla sidor från `gh api --paginate --slurp`, ihopslagna till en lista."""
    sidorna = json.loads(_gh("api", "--paginate", "--slurp", f"{REPOT}/{sokvag}"))
    return [svar for sida in sidorna for svar in sida]


def hamta_issue(nummer: int) -> IssueSvaren:
    return IssueSvaren(
        issue=json.loads(_gh("api", f"{REPOT}/issues/{nummer}")),
        kommentarer=_alla_sidor(f"issues/{nummer}/comments"),
    )


def hamta_pr(nummer: int) -> PrSvaren:
    return PrSvaren(
        pr=json.loads(_gh("api", f"{REPOT}/pulls/{nummer}")),
        kommentarer=_alla_sidor(f"issues/{nummer}/comments"),
        granskningar=_alla_sidor(f"pulls/{nummer}/reviews"),
        radkommentarer=_alla_sidor(f"pulls/{nummer}/comments"),
        commits=_alla_sidor(f"pulls/{nummer}/commits"),
    )


# --- Kortet på boarden (R48 punkt 2, *Kortets id på boarden*) ------------------------


# Svaret är det som `gh project item-list --format json` ger. Funktionerna nedan läser bara
# kortets id och fältet Status, aldrig titeln eller texten, och ger `ValueError` när issuen
# inte har något kort på boarden.


# Issuens kort: kortet vars innehåll är issuen i det här repot.
def _issuens_kort(svaret: dict[str, Any], issue: int) -> dict[str, Any]:
    issuen = ("Issue", issue, REPOTS_NAMN)
    korten: list[dict[str, Any]] = svaret.get("items", [])
    for kortet in korten:
        innehallet = kortet.get("content") or {}
        typ_nummer_repo = (
            innehallet.get("type"),
            innehallet.get("number"),
            innehallet.get("repository"),
        )
        if typ_nummer_repo == issuen:
            return kortet
    raise ValueError(f"Issue #{issue} har inget kort på projektboarden.")


def kortets_id(svaret: dict[str, Any], issue: int) -> str:
    return str(_issuens_kort(svaret, issue)["id"])


# Kortets id och värdet i fältet Status (T392). `gh` skriver fältet som nyckeln `status`, som
# saknas när kortet inte har någon status.
def kortets_status(svaret: dict[str, Any], issue: int) -> str:
    kortet = _issuens_kort(svaret, issue)
    return f"{kortet['id']} Status: {kortet.get('status', 'saknas')}"


# Underkommandona som läser issuens kort på boarden, och funktionen som ger raden de skriver.
LAS_KORTET = {"kort": kortets_id, "status": kortets_status}


def hamta_boarden() -> dict[str, Any]:
    argumenten = ("project", "item-list", *PROJEKTET, "--limit", KORT_GRANS, "--format", "json")
    svaret: dict[str, Any] = json.loads(_gh(*argumenten))
    return svaret


# --- Hooken (R48 punkt 2) ------------------------------------------------------------

HANVISNINGEN = (
    "Kommandot läser text som kan komma från obetrodda avsändare (spec 002 US6, research R48 "
    "punkt 2). Läs issues och PR:er med `uv run python scripts/betrodd_text.py issue <nummer>` "
    "eller `uv run python scripts/betrodd_text.py pr <nummer>`, som utelämnar text från andra "
    "än ägaren och projektets botar. `gh pr view` och `gh issue view` med `--json` och fält "
    "som inte är text, till exempel `number,state,headRefName`, går också. Kortets id på "
    "projektboarden ger `uv run python scripts/betrodd_text.py kort <issue>`, och kortets id "
    "och status `uv run python scripts/betrodd_text.py status <issue>`."
)
SKALET_VID_SKRIVNING = (
    "GitHubs svar på ett skrivande `gh api`-anrop mot en issue eller PR har hela objektet, med "
    "titel och text som kan komma från obetrodda avsändare (T322, research R48 punkt 5). Lägg "
    "till `--silent`, eller `--jq` med de fält du behöver, till exempel `--jq .number`."
)

# `gh pr view`, `gh issue list` och de andra som visar titlar och texter utan `--json`.
LASANDE_KOMMANDON = frozenset(
    {
        ("pr", "view"),
        ("pr", "list"),
        ("pr", "status"),
        ("issue", "view"),
        ("issue", "list"),
        ("issue", "status"),
    }
)
# Korten på boarden visar titlar och texter i issues, också med `--format json`.
KORTKOMMANDON = frozenset({("project", "item-list"), ("project", "item-view")})
TEXTFALTEN = frozenset({"title", "body", "comments", "reviews", "latestReviews", "commits"})
KOMMENTARSFLAGGOR = frozenset({"-c", "--comments"})
# Ändpunkter i `gh api` som ger issues, PR:er, kommentarer, granskningar, sökning och GraphQL.
API_MED_TEXT = re.compile(r"(^|/)(issues|pulls|comments|reviews|search|graphql)(/|\?|$)")
SKRIVANDE_METODER = frozenset({"POST", "PATCH", "PUT", "DELETE"})
# Metoderna där GitHub svarar med hela objektet. DELETE svarar utan innehåll.
METODER_SOM_SVARAR_MED_OBJEKTET = frozenset({"POST", "PATCH", "PUT"})
METODFLAGGOR = frozenset({"-X", "--method"})
# Med någon av de här utan metod skickar `gh api` en POST.
FALTFLAGGOR = frozenset({"-f", "--raw-field", "-F", "--field", "--input"})
# Flaggorna som gör att `gh api` inte visar hela svaret.
TYSTA_FLAGGOR = frozenset({"--silent", "--jq", "-q"})
# Flaggor i `gh api` som tar ett värde, så att värdet inte tas för ändpunkten.
API_FLAGGOR_MED_VARDE = frozenset(
    {
        *METODFLAGGOR,
        *("-f", "--raw-field", "-F", "--field", "-H", "--header", "-q", "--jq"),
        *("-t", "--template", "--input", "--hostname", "--cache", "-p", "--preview"),
    }
)
# Ett kommando som inte går att läsa delas vid ;, &, |, radbrytningar, parenteser, backticks
# och $( ), också inom citattecken.
SKILJETECKEN = re.compile(r"\$\(|[;&|\n()`]")
# Början på en kommandosubstitution, som skalet kör också inom dubbla citattecken.
KOMMANDOSUBSTITUTION = re.compile(r"\$\(|`")
# Skiljetecknen som `shlex` lämnar som egna ord, när kommandot delas i delkommandon.
# Radbrytningen och backticken delar också, men inte inuti citattecken.
SKALETS_SKILJETECKEN = "();<>|&\n`"
# Blanksteg som `shlex` delar orden vid. Radbrytningen är ett skiljetecken i stället.
SKALETS_BLANKSTEG = " \t\r"
# Tecknen som avslutar ett ord, så att ett # efter dem börjar en kommentar i skalet.
ORDETS_SLUT = SKALETS_BLANKSTEG + SKALETS_SKILJETECKEN
# Ett bakstreck i ett ANSI-C-citat ($'…') och tecknet, \xHH, \uHHHH eller ett oktalt tal
# med en till tre siffror efter det (T364).
ANSI_C_BAKSTRECK = re.compile(r"\\(x[0-9A-Fa-f]{1,2}|u[0-9A-Fa-f]{1,4}|[0-7]{1,3}|.)", re.DOTALL)
# Det som bakstrecket ger i ett ANSI-C-citat. Andra tecken efter bakstrecket lämnas som de är.
ANSI_C_TECKEN = {
    "'": "'",
    '"': '"',
    "\\": "\\",
    "n": "\n",
    "t": "\t",
    "r": "\r",
    "a": "\a",
    "b": "\b",
    "f": "\f",
    "v": "\v",
    "e": "\x1b",
    "E": "\x1b",
}
# Ett bakstreck inom dubbla citattecken gömmer de här tecknen. Framför en radbrytning tas
# både bakstrecket och radbrytningen bort.
DUBBLA_CITATETS_BAKSTRECK = re.compile(r'\\([$`"\\\n])')
# Parenteserna som öppnar och stänger en nivå i en kommandosubstitution.
PARENTESERNA = {"(": 1, ")": -1}
# Ett här-dokument (<<) eller en här-sträng (<<<), som läses som en del.
OMDIRIGERING_FRAN_TEXT = re.compile(r"<<<?")
# Avgränsaren efter << i ett här-dokument, med - före när tabbarna först på raderna tas bort.
HAR_DOKUMENTETS_AVGRANSARE = re.compile(r"(-?)[ \t]*([^ \t\r\n;&|<>()`]+)")
# Citattecken och bakstreck i avgränsaren, som skalet tar bort.
AVGRANSARENS_CITAT = re.compile(r"[\"'\\]")
# Ett oktalt tal i ett ANSI-C-citat ger en byte, så skalet behåller bara de åtta lägsta bitarna.
EN_BYTE = 0xFF
# Skalen vars sträng efter `-c` prövas som ett eget kommando (T321).
SKALEN = frozenset({"bash", "sh", "zsh"})
# `-c`, eller en kort flagga med c som `-lc`.
KORT_FLAGGA_MED_C = re.compile(r"^-[^-]*c")
GITHUB_SIDA_MED_TEXT = re.compile(
    r"^https?://(www\.)?github\.com/[^/]+/[^/]+/(issues|pull|pulls|discussions)([/?#]|$)"
)
GITHUBS_API = re.compile(r"^https?://api\.github\.com/(?P<sokvag>.*)$")


def _orden(delkommando: str) -> list[str]:
    """Orden i delkommandot. Går det inte att läsa, till exempel för att ett citattecken
    står öppet, delas det vid blanksteg och citattecknen tas bort ur orden, så att `"gh`
    blir `gh`."""
    try:
        return shlex.split(delkommando)
    except ValueError:
        return [ordet.strip("\"'") for ordet in delkommando.split()]


def _gh_argumenten(orden: list[str]) -> list[str] | None:
    """Argumenten efter `gh`, eller `None` när delkommandot inte kör `gh`."""
    for plats, ordet in enumerate(orden):
        if ordet == "gh" or ordet.endswith("/gh"):
            return orden[plats + 1 :]
    return None


def _json_falten(argument: list[str]) -> list[str] | None:
    """Fälten i `--json`, eller `None` när flaggan saknas."""
    for plats, ordet in enumerate(argument):
        if ordet.startswith("--json="):
            return ordet.split("=", 1)[1].split(",")
        if ordet == "--json":
            return argument[plats + 1].split(",") if plats + 1 < len(argument) else []
    return None


def _visar_text(argument: list[str]) -> bool:
    """Sant för `gh pr view` och de andra utan `--json`, med ett textfält eller `--comments`."""
    falten = _json_falten(argument)
    if falten is None or KOMMENTARSFLAGGOR.intersection(argument):
        return True
    return bool(TEXTFALTEN.intersection(falten))


def _api_adressen(argument: list[str]) -> str | None:
    """Ändpunkten i `gh api`: det första argumentet som inte är en flagga eller dess värde."""
    hoppa_over = False
    for ordet in argument:
        if hoppa_over:
            hoppa_over = False
        elif ordet in API_FLAGGOR_MED_VARDE:
            hoppa_over = True
        elif not ordet.startswith("-"):
            return ordet
    return None


def _metoden_i_flaggan(ordet: str, nasta: str) -> str:
    """Metoden när `ordet` är en metodflagga, annars en tom sträng."""
    if ordet in METODFLAGGOR:
        return nasta
    if ordet.startswith("--method="):
        return ordet.split("=", 1)[1]
    return ""


def _api_flaggorna(argument: list[str]) -> set[str]:
    """Flaggornas namn i `gh api`, utan värdena. `--jq=.id` ger `--jq`."""
    flaggorna: set[str] = set()
    hoppa_over = False
    for ordet in argument:
        if hoppa_over:
            hoppa_over = False
        elif ordet.startswith("-"):
            flaggorna.add(ordet.split("=", 1)[0])
            hoppa_over = ordet in API_FLAGGOR_MED_VARDE
    return flaggorna


def _api_metoden(argument: list[str]) -> str:
    """Metoden i `-X POST`, `--method POST` eller `--method=POST`. Utan flaggan POST när
    anropet har fält (`-f`, `-F`) eller `--input`, som i `gh api`, och annars GET."""
    nasta_ord = [*argument[1:], ""]  # ordet efter varje ord, så att -X POST hittas
    for plats, ordet in enumerate(argument):
        metoden = _metoden_i_flaggan(ordet, nasta_ord[plats])
        if metoden:
            return metoden.upper()
    return "POST" if FALTFLAGGOR & _api_flaggorna(argument) else "GET"


def _api_adressen_med_text(argument: list[str]) -> str | None:
    """Ändpunkten i `gh api` när den har text, annars `None`."""
    adressen = _api_adressen(argument)
    if adressen is None or not API_MED_TEXT.search(adressen):
        return None
    return adressen


def _api_laser_text(argument: list[str]) -> bool:
    """Sant när `gh api` läser en ändpunkt med text. Att skriva, till exempel en kommentar med
    `-X POST`, är ingen läsning, men GraphQL är det, där en läsning också är en POST."""
    adressen = _api_adressen_med_text(argument)
    if adressen is None:
        return False
    return adressen == "graphql" or _api_metoden(argument) not in SKRIVANDE_METODER


def _api_visar_svaret_pa_en_skrivning(argument: list[str]) -> bool:
    """Sant när `gh api` skriver till en ändpunkt med text utan `--silent` eller `--jq`, så att
    GitHubs svar med titel och text visas (T322)."""
    adressen = _api_adressen_med_text(argument)
    if adressen is None or adressen == "graphql":
        return False
    skriver = _api_metoden(argument) in METODER_SOM_SVARAR_MED_OBJEKTET
    return skriver and not TYSTA_FLAGGOR & _api_flaggorna(argument)


def _gh_laser_text(argument: list[str]) -> bool:
    if argument[:1] == ["api"]:
        return _api_laser_text(argument[1:])
    if argument[:1] == ["search"] or tuple(argument[:2]) in KORTKOMMANDON:
        return True
    if tuple(argument[:2]) in LASANDE_KOMMANDON:
        return _visar_text(argument[2:])
    return False


def _gh_visar_svaret_pa_en_skrivning(argument: list[str]) -> bool:
    return argument[:1] == ["api"] and _api_visar_svaret_pa_en_skrivning(argument[1:])


def _ar_skiljetecken(ordet: str) -> bool:
    return all(tecknet in SKALETS_SKILJETECKEN for tecknet in ordet)


def _slutet_pa_citatet(kommando: str, start: int, citattecknet: str) -> int | None:
    """Platsen efter citattecknet som stänger citatet som börjar vid `start`, eller `None`
    när citatet står öppet. Ett bakstreck gömmer tecknet efter sig, utom i enkla citat."""
    plats: int | None = start
    gommer = citattecknet != "'" or kommando[start - 2 : start] == "$'"
    while plats is not None and plats < len(kommando):
        if kommando[plats] == citattecknet:
            return plats + 1
        plats = _efter_tecknet_i_citatet(kommando, plats, citattecknet, gommer)
    return None


def _efter_tecknet_i_citatet(
    kommando: str, plats: int, citattecknet: str, gommer: bool
) -> int | None:
    """Platsen efter tecknet vid `plats` i ett citat. Inom dubbla citattecken hoppar den över
    en hel kommandosubstitution, där skalet börjar nya citat (T365)."""
    if gommer and kommando[plats] == "\\":
        return plats + 2
    if citattecknet == '"' and KOMMANDOSUBSTITUTION.match(kommando, plats):
        return _slutet_pa_substitutionen(kommando, plats)
    return plats + 1


def _slutet_pa_substitutionen(kommando: str, plats: int) -> int | None:
    """Platsen efter backticken eller parentesen som stänger kommandosubstitutionen som
    börjar vid `plats`, eller `None` när den står öppen."""
    if kommando[plats] == "`":
        return _slutet_pa_citatet(kommando, plats + 1, "`")
    return _slutet_pa_parentesen(kommando, plats + 2)


def _slutet_pa_parentesen(kommando: str, start: int) -> int | None:
    """Platsen efter parentesen som stänger `$(` före `start`, eller `None`. Parenteser i
    citat och efter ett bakstreck räknas inte."""
    djup = 1
    plats: int | None = start
    while plats is not None and plats < len(kommando):
        djup += PARENTESERNA.get(kommando[plats], 0)
        if djup == 0:
            return plats + 1
        plats = _efter_tecknet_i_substitutionen(kommando, plats)
    return None


def _efter_tecknet_i_substitutionen(kommando: str, plats: int) -> int | None:
    """Platsen efter tecknet vid `plats` i en kommandosubstitution, efter hela citatet när ett
    citat börjar där."""
    tecknet = kommando[plats]
    if tecknet in "'\"`":
        return _slutet_pa_citatet(kommando, plats + 1, tecknet)
    if tecknet == "\\":
        return plats + 2
    return plats + 1


def _ansi_c_tecknet(traffen: re.Match[str]) -> str:
    """Tecknet som skalet gör av bakstrecket och det som följer: `\\xHH` och `\\uHHHH`
    är hexadecimala, `\\151` är oktalt (T364)."""
    koden = traffen.group(1)
    if koden[0] in "xu" and len(koden) > 1:
        return chr(int(koden[1:], 16))
    if koden[0] in "01234567":
        return chr(int(koden, 8) & EN_BYTE)
    return ANSI_C_TECKEN.get(koden, traffen.group(0))


def _ansi_c_citatet(innehallet: str) -> str:
    """Innehållet i ett ANSI-C-citat ($'…') som ett vanligt citat, som `shlex` läser."""
    return shlex.quote(ANSI_C_BAKSTRECK.sub(_ansi_c_tecknet, innehallet))


def _utan_bakstreck(traffen: re.Match[str]) -> str:
    tecknet = traffen.group(1)
    return "" if tecknet == "\n" else tecknet


def _dubbla_citatet(innehallet: str) -> str:
    """Innehållet i ett citat inom dubbla citattecken som ett enkelt citat, som `shlex` läser
    som skalet också när en kommandosubstitution i citatet har egna citattecken (T365).
    Kommandosubstitutionerna prövas för sig (T353)."""
    return shlex.quote(DUBBLA_CITATETS_BAKSTRECK.sub(_utan_bakstreck, innehallet))


def _avslutar_ett_ord(delen: str) -> bool:
    """Sant när delen är blanksteg eller skiljetecken som skalet läser som slutet på ett ord,
    som `<<`. Ett citat eller en del som börjar med bakstreck avslutar aldrig ett ord (T363)."""
    return delen != "" and all(tecknet in ORDETS_SLUT for tecknet in delen)


def _citatet(kommando: str, plats: int) -> tuple[str, int]:
    """Citatet som börjar vid `plats`, och platsen efter. Ett ANSI-C-citat skrivs om till ett
    vanligt citat. Står citatet öppet blir resten av kommandot kvar som det är, så att
    `shlex` inte kan läsa det."""
    ansi_c = kommando.startswith("$'", plats)
    start = plats + 2 if ansi_c else plats + 1
    slut = _slutet_pa_citatet(kommando, start, kommando[start - 1])
    if slut is None:
        return kommando[plats:], len(kommando)
    if ansi_c:
        return _ansi_c_citatet(kommando[start : slut - 1]), slut
    if kommando[plats] == '"':
        return _dubbla_citatet(kommando[start : slut - 1]), slut
    return kommando[plats:slut], slut


def _nasta_del(kommando: str, plats: int, i_borjan_av_ett_ord: bool) -> tuple[str, int]:
    """Delen av kommandot som börjar vid `plats`, som skalet läser den, och platsen efter.
    Ett # är en kommentar bara i början av ett ord. Skalet tar bort en fortsättningsrad
    (bakstreck och radbrytning) innan det läser raden, så den blir en tom del."""
    if kommando[plats] in "'\"" or kommando.startswith("$'", plats):
        return _citatet(kommando, plats)
    if kommando.startswith("\\\n", plats):
        return "", plats + 2
    omdirigeringen = OMDIRIGERING_FRAN_TEXT.match(kommando, plats)
    if omdirigeringen:
        return omdirigeringen.group(0), omdirigeringen.end()
    if kommando[plats] == "\\":
        return kommando[plats : plats + 2], plats + 2
    if i_borjan_av_ett_ord and kommando[plats] == "#":
        radslut = kommando.find("\n", plats)
        return "", len(kommando) if radslut == -1 else radslut
    return kommando[plats], plats + 1


@dataclass(frozen=True)
class Avgransare:
    """Avgränsaren för ett här-dokument (`cat <<E`). Med `<<-` tar skalet bort tabbarna först
    på raderna, också på raden med avgränsaren."""

    ordet: str
    utan_tabbar: bool

    def slutet(self, kommando: str, plats: int) -> int | None:
        """Platsen efter raden med avgränsaren, när här-dokumentets rader börjar vid `plats`,
        eller `None` när den raden saknas."""
        tabbar = "\t*" if self.utan_tabbar else ""
        raden = re.compile(f"^{tabbar}{re.escape(self.ordet)}$", re.MULTILINE)
        traffen = raden.search(kommando, plats)
        if traffen is None:
            return None
        return min(traffen.end() + 1, len(kommando))


def _avgransaren(kommando: str, plats: int) -> Avgransare | None:
    """Avgränsaren efter `<<` som slutar före `plats`, utan citattecken och bakstreck."""
    traffen = HAR_DOKUMENTETS_AVGRANSARE.match(kommando, plats)
    if traffen is None:
        return None
    ordet = AVGRANSARENS_CITAT.sub("", traffen.group(2))
    return Avgransare(ordet, utan_tabbar=traffen.group(1) == "-")


@dataclass
class Lasningen:
    """Läsningen av ett kommando som skalet läser det, en del i taget."""

    kommando: str
    plats: int = 0
    i_borjan_av_ett_ord: bool = True
    delarna: list[str] = field(default_factory=list)
    avgransarna: list[Avgransare] = field(default_factory=list)
    hoppar_over_har_dokumenten: bool = True

    def las_nasta_del(self) -> None:
        """En tom del, som en borttagen fortsättningsrad, ändrar inte om nästa tecken står i
        början av ett ord."""
        delen, self.plats = _nasta_del(self.kommando, self.plats, self.i_borjan_av_ett_ord)
        self.delarna.append(delen)
        if delen:
            self.i_borjan_av_ett_ord = _avslutar_ett_ord(delen)
        if delen == "<<":
            self._las_avgransaren()
        if delen == "\n" and self.hoppar_over_har_dokumenten:
            self._hoppa_over_har_dokumenten()

    def _las_avgransaren(self) -> None:
        avgransaren = _avgransaren(self.kommando, self.plats)
        if avgransaren is not None:
            self.avgransarna.append(avgransaren)

    def _hoppa_over_har_dokumenten(self) -> None:
        """Raderna i här-dokumenten som börjar på raden efter `<<` är data, inte kod (T366).
        Saknas raden med avgränsaren läses resten som kod."""
        for avgransaren in self.avgransarna:
            slutet = avgransaren.slutet(self.kommando, self.plats)
            if slutet is None:
                break
            self.plats = slutet
        self.avgransarna = []


def _som_skalet_laser(kommando: str, utan_har_dokumenten: bool) -> str:
    """Kommandot utan kommentarer, med ANSI-C-citaten ($'…') och citaten inom dubbla
    citattecken som enkla citat. Där läser skalet citattecken på ett annat sätt än `shlex`
    (T363, T365, T366, issue #194). Med `utan_har_dokumenten` tas här-dokumentens rader bort."""
    lasningen = Lasningen(kommando, hoppar_over_har_dokumenten=utan_har_dokumenten)
    while lasningen.plats < len(kommando):
        lasningen.las_nasta_del()
    return "".join(lasningen.delarna)


def _lasningarna(kommando: str) -> list[str]:
    """Skalets läsning av kommandot både utan och med här-dokumentens rader. Hooken kan läsa
    `<<` som ett här-dokument där skalet inte gör det, som i `((1<<2))`, så båda läsningarna
    prövas. Då kan borttagningen av raderna bara ge fler nekanden (agentgranskningen av #199)."""
    lasningarna = [
        _som_skalet_laser(kommando, utan_har_dokumenten=True),
        _som_skalet_laser(kommando, utan_har_dokumenten=False),
    ]
    return list(dict.fromkeys(lasningarna))


def _ordgrupperna(kommando: str) -> list[list[str]]:
    """Orden i varje delkommando, i båda läsningarna av kommandot."""
    grupperna: list[list[str]] = []
    for lasningen in _lasningarna(kommando):
        grupperna.extend(_ordgrupperna_i_lasningen(lasningen, kommando))
    return grupperna


def _ordgrupperna_i_lasningen(lasningen: str, kommando: str) -> list[list[str]]:
    """Orden i varje delkommando, delat vid ;, &, |, < , >, parenteser, radbrytningar och
    backticks utanför citattecken. Går läsningen inte att läsa, till exempel för att ett
    citattecken står öppet, delas kommandot vid skiljetecknen också inom citattecken."""
    lasaren = shlex.shlex(lasningen, posix=True, punctuation_chars=SKALETS_SKILJETECKEN)
    lasaren.whitespace = SKALETS_BLANKSTEG
    lasaren.whitespace_split = True
    lasaren.commenters = ""  # kommentarerna är redan borttagna
    try:
        orden = list(lasaren)
    except ValueError:
        return _delkommandona(kommando)
    grupperna: list[list[str]] = [[]]
    for ordet in orden:
        if _ar_skiljetecken(ordet):
            grupperna.append([])
        else:
            grupperna[-1].append(ordet)
    return grupperna


def _strangen_efter_c(argument: list[str]) -> str | None:
    """Strängen efter `-c`, eller efter en kort flagga med c som `-lc`."""
    for plats, ordet in enumerate(argument[:-1]):
        if KORT_FLAGGA_MED_C.match(ordet):
            return argument[plats + 1]
    return None


def _strangen_efter_ordet(ordet: str, resten: list[str]) -> str | None:
    """Strängen som `ordet` kör när det är `eval` eller ett skal med `-c`, annars `None`."""
    if ordet == "eval":
        return " ".join(resten)
    if ordet.rsplit("/", 1)[-1] in SKALEN:
        return _strangen_efter_c(resten)
    return None


def _strangarna_till_skalen(orden: list[str]) -> list[str]:
    """Strängarna som varje `bash`, `sh` eller `zsh -c` i gruppen kör, fram till och med
    det första `eval` (T321). Resten av gruppen ingår i strängen till det första `eval`, så
    ett senare `eval` prövas när den strängen prövas, och en kedja av `eval` tar inte
    exponentiell tid."""
    strangarna = []
    for plats, ordet in enumerate(orden):
        strangen = _strangen_efter_ordet(ordet, orden[plats + 1 :])
        if strangen:
            strangarna.append(strangen)
        if ordet == "eval":
            break
    return strangarna


def _strangarna_i_kommandot(kommando: str) -> list[str]:
    """Strängarna till alla skal och alla `eval` i kommandot, grupp för grupp, också i
    kommandosubstitutionerna inom dubbla citattecken (T362)."""
    strangarna: list[str] = []
    for orden in _ordgrupperna_med_substitutionerna(kommando):
        strangarna.extend(_strangarna_till_skalen(orden))
    return list(dict.fromkeys(strangarna))  # samma sträng i båda läsningarna prövas en gång


def _delkommandona(kommando: str) -> list[list[str]]:
    """Orden i varje delkommando, delat vid skiljetecknen också inom citattecken. Skalet
    läser citattecken på ett annat sätt än `shlex` i ANSI-C-citat och i kommentarer, så en
    läsning prövas med den här delningen (förgranskningen av PR #190)."""
    return [_orden(delkommando) for delkommando in SKILJETECKEN.split(kommando)]


def _texten_efter_varje_substitution(kommando: str) -> list[str]:
    """Texten efter varje `$(` och backtick, också inom citattecken. Skalet kör
    kommandosubstitutionen inom dubbla citattecken, men `shlex` ser den som en del av ett
    ord. Texten börjar med kommandot som substitutionen kör (T353)."""
    return [kommando[traffen.end() :] for traffen in KOMMANDOSUBSTITUTION.finditer(kommando)]


def _ordgrupperna_med_substitutionerna(kommando: str) -> list[list[str]]:
    """Ordgrupperna i kommandot och i varje kommandosubstitution. En skrivning prövas med
    den här delningen, så att `--jq` och `--silent` hör till `gh api` också när en titel har
    skiljetecken inom citattecken (T353)."""
    grupperna = _ordgrupperna(kommando)
    for texten in _texten_efter_varje_substitution(kommando):
        grupperna.extend(_ordgrupperna(texten))
    return grupperna


def _alla_ordgrupperna(kommando: str) -> list[list[str]]:
    """Ordgrupperna både delade vid skiljetecknen och som skalet läser kommandot. En läsning
    prövas med båda, så att en adress i ett ANSI-C-citat känns igen (T364)."""
    return _delkommandona(kommando) + _ordgrupperna_med_substitutionerna(kommando)


def _nagot_direkt(grupperna: list[list[str]], villkoret: Callable[[list[str]], bool]) -> bool:
    """Sant när något `gh`-kommando bland ordgrupperna uppfyller villkoret."""
    for orden in grupperna:
        argumenten = _gh_argumenten(orden)
        if argumenten is not None and villkoret(argumenten):
            return True
    return False


def _nagot_gh_kommando(
    kommando: str,
    villkoret: Callable[[list[str]], bool],
    delningen: Callable[[str], list[list[str]]],
) -> bool:
    """Sant när något `gh`-kommando i kedjan uppfyller villkoret för sina argument, också
    när det står i strängen till ett skal eller `eval`, som prövas som ett eget kommando.
    `delningen` delar kommandot i ordgrupper."""
    if _nagot_direkt(delningen(kommando), villkoret):
        return True
    strangarna = _strangarna_i_kommandot(kommando)
    return any(_nagot_gh_kommando(strangen, villkoret, delningen) for strangen in strangarna)


def _adressen_har_text(adress: str) -> bool:
    if GITHUB_SIDA_MED_TEXT.match(adress):
        return True
    api = GITHUBS_API.match(adress)
    return api is not None and API_MED_TEXT.search(api.group("sokvag")) is not None


def skal_att_neka(anrop: dict[str, Any]) -> str | None:
    """Skälet att hooken nekar anropet, eller `None` när det tillåts."""
    indata = anrop.get("tool_input") or {}
    verktyget = anrop.get("tool_name")
    kommandot = str(indata.get("command", "")) if verktyget == "Bash" else ""
    if _nagot_gh_kommando(kommandot, _gh_laser_text, _alla_ordgrupperna):
        return HANVISNINGEN
    if _nagot_gh_kommando(
        kommandot, _gh_visar_svaret_pa_en_skrivning, _ordgrupperna_med_substitutionerna
    ):
        return SKALET_VID_SKRIVNING
    if verktyget == "WebFetch" and _adressen_har_text(str(indata.get("url", ""))):
        return HANVISNINGEN
    return None


# --- Kommandona ----------------------------------------------------------------------


def _provningens_skal(anrop: dict[str, Any]) -> str | None:
    """Skälet att neka. Fallerar prövningen nekas anropet, eftersom Claude Code annars
    tillåter det (T367), till exempel när kommandot når Pythons gräns för rekursion."""
    try:
        return skal_att_neka(anrop)
    except Exception as felet:  # alla fel ska neka, inte bara de vi känner till
        return f"betrodd_text.py: prövningen fallerade ({type(felet).__name__}), så anropet nekas."


def _kor_hook() -> int:
    """Claude Code skickar anropet som JSON. 0 tillåter, 2 nekar med skälet på standard fel."""
    try:
        anrop = json.load(sys.stdin)
    except ValueError:
        print("betrodd_text.py: anropet är inte JSON, så det nekas.", file=sys.stderr)
        return NEKA
    skalet = _provningens_skal(anrop) if isinstance(anrop, dict) else None
    if skalet is None:
        return TILLAT
    print(skalet, file=sys.stderr)
    return NEKA


def _kor_issue(nummer: int) -> int:
    print(issue_text(hamta_issue(nummer), las_betrodda()), end="")
    return 0


def _kor_pr(nummer: int) -> int:
    print(pr_text(hamta_pr(nummer), las_betrodda()), end="")
    return 0


def _kor_granskas(nummer: int) -> int:
    skalet = skal_att_inte_granska(hamta_pr(nummer), las_betrodda())
    if skalet is None:
        print("All text i PR:en är från betrodda avsändare.")
        return 0
    print(skalet)
    return OBETRODD


# Skriver raden som underkommandot ger för issuens kort, eller felet när kortet saknas.
def _kor_boarden(kommandot: str, issue: int) -> int:
    try:
        print(LAS_KORTET[kommandot](hamta_boarden(), issue))
    except ValueError as felet:
        print(felet, file=sys.stderr)
        return 1
    return 0


def tolken() -> argparse.ArgumentParser:
    tolk = argparse.ArgumentParser(description="Text från betrodda avsändare (research R48).")
    kommandon = tolk.add_subparsers(dest="kommandot", required=True)
    for namn, hjalp in (
        ("issue", "issuen med kommentarerna"),
        ("pr", "PR:en med commits, kommentarer och granskningar"),
        ("granskas", "0 när all text i PR:en är betrodd, annars 3 och skälet"),
        ("kort", "id:t för issuens kort på projektboarden"),
        ("status", "id:t och fältet Status för issuens kort på projektboarden"),
    ):
        kommandon.add_parser(namn, help=hjalp).add_argument("nummer", type=int)
    kommandon.add_parser("hook", help="PreToolUse-hook, anropet som JSON på standard in")
    return tolk


def main(argv: list[str] | None = None) -> int:
    args = tolken().parse_args(argv)
    if args.kommandot == "hook":
        return _kor_hook()
    if args.kommandot in LAS_KORTET:
        return _kor_boarden(args.kommandot, args.nummer)
    kor = {"issue": _kor_issue, "pr": _kor_pr, "granskas": _kor_granskas}[args.kommandot]
    return kor(args.nummer)


if __name__ == "__main__":
    sys.exit(main())
