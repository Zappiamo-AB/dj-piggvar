"""Förbereder en autonom session innan `agent/start.sh` startar nono (T210, research R34).

Körs av `agent/start.sh` **utanför sandlådan**, från klonen av `main`:

    python3 scripts/agentstart.py <worktree>

Skriptet gör det här, i ordning, och stannar med ett fel vid det första som inte går:

1. Kontrollerar versionen av nono (research R44 punkt 2 och 3).
2. Läser inställningarna i `~/.config/dj-piggvar-agent/installningar`.
3. Kontrollerar worktreen: den är en egen worktree, gits data ligger inte i agentens katalog,
   git läser inget repo utan `.git` (`safe.bareRepository`), och worktreen har inget eget
   repo eller någon undermodul.
4. Skapar sessionens egna kataloger och skriver sessionens git-konfiguration och nono-profil
   (`scripts/agentprofil.py`). Starten skriver bara nya filer, aldrig genom en länk.

På stdout skrivs det som `agent/start.sh` behöver, en rad var i den här ordningen: sessionens
namn, sessionens katalog, worktreen, platsen för appens nyckel och platsen för
tjänstekontots token (tom rad om den saknas). Fel och varningar skrivs på stderr.

Skriptet använder bara standardbiblioteket, så att det går att köra utan `uv sync`.
"""

# Starten kör skriptet med datorns egen `python3`. På macOS är det Python 3.9.
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import agentprofil

# Versionerna av nono (research R44 punkt 2 och 3): en äldre än den lägsta stoppar starten, och
# en nyare än den som skydden är prövade med ger en varning (docs/autonomt.md).
LAGSTA_NONO = "0.84.0"
PROVADE_NONO = "0.84.0"
NONO_VERSION = re.compile(r"^nono (\d+)\.(\d+)\.(\d+)", re.MULTILINE)
ANVANDARE_I_ORIGIN = re.compile(r"^https://([^@/]+)@github\.com/")
INSTALLNINGAR_SOM_KRAVS = ("DJPIGGVAR_AGENT_NYCKEL", "DJPIGGVAR_CLAUDE_TOKEN")
UNDERMODUL = "160000 "
UTAN_ANVANDARE = '[url "https://github.com/"]\n\tinsteadOf = https://{anvandare}@github.com/\n'


class Startfel(Exception):
    """Ett fel som stoppar starten och visas för ägaren."""


@dataclass(frozen=True)
class Platser:
    """Katalogerna som starten läser och skriver i, räknade från hemkatalogen."""

    klon: Path  # klonen av main med reglerna
    agentens_katalog: Path  # där varje session får en egen katalog
    installningar: Path
    sessioner: Path  # loggar, profiler och git-konfigurationer, en katalog per session

    @staticmethod
    def fran_hemmet(hemmet: Path) -> Platser:
        delat = hemmet / ".local" / "share" / "dj-piggvar-agent"
        return Platser(
            klon=delat / "regler",
            agentens_katalog=delat / "hem",
            installningar=hemmet / ".config" / "dj-piggvar-agent" / "installningar",
            sessioner=hemmet / ".local" / "state" / "dj-piggvar-agent" / "sessioner",
        )


@dataclass(frozen=True)
class Worktree:
    """Worktreen och gits data, som upplösta sökvägar."""

    katalog: Path
    gitdir: Path  # huvudrepots .git, som alla worktrees delar
    egen_gitdata: Path  # worktreens egen del av gits data


def _kor(kommando: list[str], katalog: Path | None = None) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            kommando, cwd=katalog, capture_output=True, text=True, timeout=60, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as fel:
        raise Startfel(f"{kommando[0]} går inte att köra: {fel}") from fel


def _git(worktree: Path, *argument: str) -> str:
    resultat = _kor(["git", *argument], worktree)
    if resultat.returncode != 0:
        raise Startfel(f"git {' '.join(argument)} misslyckades i {worktree}.")
    return resultat.stdout.strip()


# --- nono ------------------------------------------------------------------------------


def versionen_som_tal(version: str) -> tuple[int, ...]:
    """0.84.0 blir (0, 84, 0), så att 0.9.0 räknas som äldre än 0.84.0."""
    return tuple(int(del_) for del_ in version.split("."))


def las_nonos_version() -> str:
    try:
        resultat = _kor(["nono", "--version"])
    except Startfel as fel:
        raise Startfel("nono saknas eller svarar inte på --version.") from fel
    if resultat.returncode != 0:
        raise Startfel("nono saknas eller svarar inte på --version.")
    traff = NONO_VERSION.search(resultat.stdout)
    if traff is None:
        raise Startfel(f"Versionen av nono går inte att läsa: {resultat.stdout.strip()}")
    return ".".join(traff.groups())


def kontrollera_nono(version: str) -> None:
    if versionen_som_tal(version) < versionen_som_tal(LAGSTA_NONO):
        raise Startfel(
            f"nono {version} är äldre än {LAGSTA_NONO}, den lägsta versionen. "
            "Uppgradera med brew upgrade nono."
        )
    if versionen_som_tal(version) > versionen_som_tal(PROVADE_NONO):
        print(
            f"start: varning: nono {version} är nyare än {PROVADE_NONO}, "
            "som skydden är prövade med (docs/autonomt.md).",
            file=sys.stderr,
        )


# --- Inställningarna -------------------------------------------------------------------


def las_installningar(fil: Path) -> dict[str, str]:
    """Raderna `NAMN=värde`. Står ett namn flera gånger gäller den första raden."""
    if not fil.is_file():
        raise Startfel(f"Inställningarna saknas: {fil} (docs/autonomt.md)")
    installningar: dict[str, str] = {}
    for rad in fil.read_text(encoding="utf-8").splitlines():
        namn, likamed, varde = rad.partition("=")
        if likamed and namn not in installningar:
            installningar[namn] = varde
    return installningar


def kontrollera_installningar(installningar: dict[str, str]) -> None:
    for namn in INSTALLNINGAR_SOM_KRAVS:
        if not installningar.get(namn):
            raise Startfel(f"{namn} saknas i inställningarna (docs/autonomt.md).")


# --- Kontrollerna före start -----------------------------------------------------------


def _upplost_sokvag(worktree: Path, sokvag: str) -> Path:
    """En sökväg från git, som kan vara relativ till worktreen, upplöst."""
    return (worktree / sokvag).resolve()


def las_worktree(argument: str) -> Worktree:
    katalog = Path(argument)
    if not katalog.is_dir():
        raise Startfel(f"Worktreen finns inte: {argument}")
    katalog = katalog.resolve()
    try:
        gitdir = _git(katalog, "rev-parse", "--git-common-dir")
        egen_gitdata = _git(katalog, "rev-parse", "--git-dir")
    except Startfel as fel:
        raise Startfel(f"Inte en git-worktree: {katalog}") from fel
    return Worktree(
        katalog=katalog,
        gitdir=_upplost_sokvag(katalog, gitdir),
        egen_gitdata=_upplost_sokvag(katalog, egen_gitdata),
    )


def upplos_agentens_katalog(agentens_katalog: Path) -> Path:
    """Agentens katalog får inte vara en länk. Den löses upp som de andra sökvägarna, så att
    jämförelserna gäller också när hemkatalogen nås genom en länk."""
    if agentens_katalog.is_symlink():
        raise Startfel(
            f"Agentens katalog är en länk: {agentens_katalog}. Ta bort den och starta igen."
        )
    return agentens_katalog.resolve()


def kontrollera_gits_data(worktree: Worktree, agentens_katalog: Path) -> None:
    """Gits data ska ligga utanför det som en session får skriva fritt i. Pekarfilerna är
    skrivskyddade i sandlådan, och det här är en andra kontroll före start."""
    if agentens_katalog == worktree.gitdir or agentens_katalog in worktree.gitdir.parents:
        raise Startfel(f"Worktreen pekar på gits data i agentens katalog: {worktree.gitdir}")
    # I huvudutcheckningen ligger index och HEAD i roten av .git, som är skrivskyddad.
    if worktree.gitdir == worktree.katalog / ".git":
        raise Startfel("En autonom session körs i en egen worktree, inte i huvudutcheckningen.")


def kontrollera_safe_bare_repository() -> None:
    """Ett repo utan .git går inte att förbjuda i sandlådan. Inställningen gör att git inte
    läser ett sådant."""
    resultat = _kor(["git", "config", "--global", "--get", "safe.bareRepository"])
    if resultat.stdout.strip() != "explicit":
        raise Startfel(
            "Kör först: git config --global safe.bareRepository explicit (docs/autonomt.md)"
        )


def har_eget_repo(worktree: Path) -> bool:
    """En `.git` någonstans under worktreens rot, som en tidigare session kan ha lämnat."""
    for katalog, underkataloger, filer in os.walk(worktree):
        if Path(katalog) == worktree:
            underkataloger[:] = [namn for namn in underkataloger if namn != ".git"]
            continue
        if ".git" in underkataloger or ".git" in filer:
            return True
    return False


def har_undermodul(worktree: Path) -> bool:
    rader = _git(worktree, "ls-files", "--stage").splitlines()
    return any(rad.startswith(UNDERMODUL) for rad in rader)


def kontrollera_inget_eget_repo(worktree: Path) -> None:
    """git status läser ett eget repos eller en undermoduls konfiguration, också utanför
    sandlådan."""
    if har_eget_repo(worktree) or har_undermodul(worktree):
        raise Startfel(
            "Worktreen innehåller ett eget repo eller en undermodul. Ta bort det före start."
        )


# --- Skrivningen -----------------------------------------------------------------------


def skriv_ny_fil(sokvag: Path, text: str) -> None:
    """Skriver en ny fil. Finns något redan på platsen, också en länk, vägrar den utan att
    skriva genom länken (granskningen av #69)."""
    flaggor = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    try:
        filnummer = os.open(sokvag, flaggor, 0o600)
    except OSError as fel:
        raise Startfel(f"Kunde inte skriva en ny fil på {sokvag}: {fel.strerror}") from fel
    with os.fdopen(filnummer, "w", encoding="utf-8") as fil:
        fil.write(text)


def skapa_ny_katalog(sokvag: Path) -> None:
    try:
        sokvag.mkdir()
    except OSError as fel:
        raise Startfel(f"Kunde inte skapa en ny katalog på {sokvag}: {fel.strerror}") from fel


def gitconfig_text(klon: Path, origin: str) -> str:
    """Agentens git-konfiguration. Har adressen till origin ett användarnamn tas det bort, så
    att proxyn loggar in som appen."""
    text = (klon / "agent" / "gitconfig").read_text(encoding="utf-8")
    traff = ANVANDARE_I_ORIGIN.match(origin)
    if traff is None:
        return text
    return text + UTAN_ANVANDARE.format(anvandare=traff.group(1))


@dataclass(frozen=True)
class Sessionen:
    namn: str
    katalog: Path  # loggen, profilen och git-konfigurationen, utanför sandlådan
    hem: Path  # sessionens egen katalog för konfiguration och cachar


def skapa_sessionen(platser: Platser, agentens_katalog: Path) -> Sessionen:
    """Varje session får en egen, ny katalog i agentens katalog. Den gemensamma katalogen
    ovanför är inte skrivbar i någon sandlåda, så bara starten skriver där."""
    namn = f"djp-{time.strftime('%H%M%S')}-{os.getpid()}"
    katalog = platser.sessioner / f"{time.strftime('%Y%m%d')}-{namn}"
    platser.sessioner.mkdir(parents=True, exist_ok=True)
    skapa_ny_katalog(katalog)
    skapa_ny_katalog(katalog / "delat")
    agentens_katalog.mkdir(parents=True, exist_ok=True)
    hem = agentens_katalog / namn
    skapa_ny_katalog(hem)
    return Sessionen(namn=namn, katalog=katalog, hem=hem)


def skriv_profilen(
    sessionen: Sessionen, worktree: Worktree, klon: Path, installningar: dict[str, str]
) -> None:
    gitconfig = sessionen.katalog / "delat" / "gitconfig"
    origin = _git(worktree.katalog, "remote", "get-url", "origin")
    skriv_ny_fil(gitconfig, gitconfig_text(klon, origin))
    profilens_session = agentprofil.Session(
        worktree=str(worktree.katalog),
        gitdir=str(worktree.gitdir),
        egen_gitdata=str(worktree.egen_gitdata),
        gitconfig=str(gitconfig),
        klon=str(klon),
        hem=str(sessionen.hem),
        claude_token=installningar["DJPIGGVAR_CLAUDE_TOKEN"],
        codescene_token=installningar.get("DJPIGGVAR_CODESCENE_TOKEN", ""),
    )
    try:
        profilen = agentprofil.profil(profilens_session)
    except agentprofil.Profilfel as fel:
        raise Startfel(f"Profilen kunde inte skapas: {fel}") from fel
    text = json.dumps(profilen, ensure_ascii=False, indent=1)
    skriv_ny_fil(sessionen.katalog / "profil.json", text + "\n")


# --- Hela starten ----------------------------------------------------------------------


def kontrollera_utan_radbrytning(*sokvagar: Path) -> None:
    """`agent/start.sh` läser en rad per värde, så ingen sökväg får ha en radbrytning."""
    for sokvag in sokvagar:
        if "\n" in str(sokvag):
            raise Startfel(f"Sökvägen har en radbrytning: {str(sokvag)!r}")


def kontrollera(worktree: Worktree, platser: Platser, agentens_katalog: Path) -> None:
    kontrollera_utan_radbrytning(worktree.katalog, platser.sessioner)
    kontrollera_gits_data(worktree, agentens_katalog)
    kontrollera_safe_bare_repository()
    kontrollera_inget_eget_repo(worktree.katalog)


def forbered(argument: str, platser: Platser) -> list[str]:
    """Kontrollerna och skrivningen. Svarar med raderna till `agent/start.sh`."""
    kontrollera_nono(las_nonos_version())
    installningar = las_installningar(platser.installningar)
    kontrollera_installningar(installningar)
    worktree = las_worktree(argument)
    agentens_katalog = upplos_agentens_katalog(platser.agentens_katalog)
    kontrollera(worktree, platser, agentens_katalog)
    sessionen = skapa_sessionen(platser, agentens_katalog)
    skriv_profilen(sessionen, worktree, platser.klon, installningar)
    return [
        sessionen.namn,
        str(sessionen.katalog),
        str(worktree.katalog),
        installningar["DJPIGGVAR_AGENT_NYCKEL"],
        installningar.get("DJPIGGVAR_TJANSTEKONTO", ""),
    ]


def main(argument: list[str]) -> int:
    if len(argument) != 1:
        print("start: Ange sessionens worktree: agentstart.py <worktree>", file=sys.stderr)
        return 1
    try:
        rader = forbered(argument[0], Platser.fran_hemmet(Path.home()))
    except Startfel as fel:
        print(f"start: {fel}", file=sys.stderr)
        return 1
    print("\n".join(rader))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
