"""Var ett enkelt kommando står i ett sammansatt kommando, för hooken i en autonom session
(`scripts/agentskydd.py`, research R34, T297).

Ett `cd` på översta nivån som följs av `&&` flyttar katalogen för resten av kedjan, eftersom
resten bara körs när `cd` lyckades. Efter `||` och `|` kan `cd` hoppas över eller köras i ett
eget skal medan resten körs ändå, så `cd` ska stå först eller efter `;`, `&` eller `&&`. Ett
`cd` i en parentes, med variabler framför eller som ett program (`/usr/bin/cd`) flyttar inte
katalogen för kommandona efter. När kedjan slutar kan nästa kommando stå i katalogen där den
började också, eftersom `cd` kan ha misslyckats.

Här finns också sessionen som hooken prövar ett anrop i, med katalogerna som en relativ
sökväg räknas från, och det som känner igen skaltecknen: skiljetecken, omdirigeringar,
citattecken och klamrar.

Skriptet använder bara standardbiblioteket och körs med datorns egen `python3`.
"""

# Datorns egen `python3` på macOS är 3.9.
from __future__ import annotations

import dataclasses
import os
import re
import shlex
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from agentflaggor import utan_flaggor
from agentskyddat import gar_uppat_efter_jokertecken, kan_traffa

SKILJETECKEN = "();<>|&"
LASER_EN_FIL = frozenset({"<", "<&"})
OCH = "&&"
FORE_CD_SOM_FLYTTAR = frozenset({"", ";", "&", OCH})

VARIABEL = re.compile(r"\w+=.*", re.DOTALL)
SKALETS_ORD = frozenset({"{", "!", "if", "then", "else", "elif", "do", "while", "until"})
FORE_EN_GRUPP = SKALETS_ORD | {"time"}
SKAL = frozenset({"bash", "sh", "zsh", "dash"})
C_FLAGGA = re.compile(r"-\w*c\w*")

# Grupp 3 är resten av raden efter `<<EOF`, till exempel en omdirigering. Den behålls.
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n(?:.*?\n)?\s*\2\b", re.DOTALL)

# De innersta klamrarna i ett ord, till exempel `{b,c}` i `{a,{b,c}}`.
KLAMRAR = re.compile(r"\{([^{}]*)\}")
# Klamrar som skalet låter stå, som `{}`, byts mot de här tecknen medan resten prövas.
VANLIGA_KLAMRAR = ("\ue000", "\ue001")
FLEST_ALTERNATIV = 64
FLEST_KLAMRAR = 1000
# Mönstret för klamrar och parenteser som inte går att pröva. Det träffar varje sökväg. För
# klamrar står det två gånger, eftersom de kan ge både källan och målet för `cp`.
ALLA_SOKVAGAR = "/**"
OPROVBARA_KLAMRAR = [ALLA_SOKVAGAR, ALLA_SOKVAGAR]


@dataclass(frozen=True)
class Session:
    projekt: Path  # sessionens worktree
    katalog: Path  # katalogen som anropet körs i
    tiden_ar_slut: bool
    # Katalogerna som kommandot kan stå i efter `cd` tidigare i samma kommando.
    efter_cd: tuple[Path, ...] = ()
    i_git: bool = False  # sökvägarna är mönster för git, där `*` går över `/`


def kataloger(session: Session) -> list[Path]:
    """Alla kataloger som en relativ sökväg kan räknas från: anropets, och varje katalog som
    ett `cd` tidigare i kommandot kan ha lett till.

    Hooken vet oftast inte om ett `cd` gäller nästa kommando, till exempel när det står i en
    parentes. Därför läggs kataloger bara till, och en sökväg prövas från var och en.
    Undantaget är kedjan ovan.
    """
    return [session.katalog, *session.efter_cd]


def i_katalogen(mal: str, session: Session) -> Session:
    """Sessionen efter `cd <mål>`, räknat från varje katalog som kommandot kan stå i."""
    nya = {(katalog / Path(mal).expanduser()).resolve() for katalog in kataloger(session)}
    return dataclasses.replace(session, efter_cd=tuple(sorted(nya.union(session.efter_cd))))


def relativt_projektet(hel: Path, projekt: Path) -> str | None:
    """Sökvägen räknad från worktreen, med små bokstäver. None om den ligger utanför.
    Worktreen själv blir en tom text."""
    text = str(hel).casefold()
    rot = str(projekt).casefold()
    if text == rot:
        return ""
    return text[len(rot) + 1 :] if text.startswith(f"{rot}/") else None


def hela_sokvagar(sokvag: str, session: Session) -> list[Path]:
    """Den fullständiga sökvägen, en gång per katalog som den kan räknas från. `~`, `..` och
    symboliska länkar löses upp."""
    return [(katalog / Path(sokvag).expanduser()).resolve() for katalog in kataloger(session)]


def i_projektet(sokvag: str, session: Session) -> list[str | None]:
    """Sökvägen räknad från worktreen, en gång per katalog som den kan räknas från. None
    betyder utanför worktreen."""
    return [relativt_projektet(hel, session.projekt) for hel in hela_sokvagar(sokvag, session)]


def monstret_kan_traffa(sokvag: str, session: Session, poster: Iterable[str]) -> bool:
    """Sant om en sökväg med jokertecken kan träffa någon av posterna. En sökväg som börjar
    utanför worktreen kan leda in i den, så den jämförs som hel sökväg. Går den
    inte att räkna ut är svaret ja."""
    if gar_uppat_efter_jokertecken(sokvag):
        return True
    for hel in hela_sokvagar(sokvag, session):
        relativ = relativt_projektet(hel, session.projekt)
        rot = str(session.projekt) if relativ is None else ""
        monstret = str(hel) if relativ is None else relativ
        if kan_traffa(monstret, poster, rot, session.i_git):
            return True
    return False


def har_gits_skrivning(sokvag: str) -> bool:
    """Sant om sökvägen är skriven på gits eget sätt: `:/x`, `:(top)x`, `:!x` eller med
    bakstreck."""
    return sokvag.startswith(":") or "\\" in sokvag


def ar_omdirigering(ett: str) -> bool:
    """Sant för `>`, `2>&1` och `<`, men inte för `<<` och `<<<`."""
    return ett in LASER_EN_FIL or (">" in ett and set(ett) <= set("<>&|"))


def omdirigeringar(enkelt: list[str]) -> list[str]:
    """Filerna som kommandot skriver till med `>` och `>>`."""
    skriver = [ar_omdirigering(ett) and ett not in LASER_EN_FIL for ett in enkelt]
    return [enkelt[plats + 1] for plats in range(len(enkelt) - 1) if skriver[plats]]


def utan_omdirigeringar(enkelt: list[str]) -> list[str]:
    """Kommandot utan `> fil`, `< fil` och `2>&1`, så att det sista argumentet är målet för `mv`."""
    kvar: list[str] = []
    hoppa_over = False
    for ett in enkelt:
        if ar_omdirigering(ett):
            # Siffran i `2>` är ett eget ord efter tolkningen.
            kvar = kvar[:-1] if kvar and kvar[-1].isdigit() else kvar
        elif not hoppa_over:
            kvar.append(ett)
        hoppa_over = ar_omdirigering(ett)
    return kvar


def ar_skiljetecken(ett: str) -> bool:
    """Sant för `;`, `&&`, `|` och parenteser. Ett tomt ord (`''`) är ett vanligt argument."""
    return bool(ett) and set(ett) <= set(SKILJETECKEN) and not ar_omdirigering(ett)


def ar_ett_monster(enkelt: list[str], skiljetecknet: str) -> bool:
    """Sant om en parentes efter de här orden kan vara ett mönster, som `(a|b)` i zsh. Efter
    `$`, ett av skalets ord eller en variabel är den något annat: `$(...)`, `if (...)` och
    `x=(...)`."""
    vanliga = [ett for ett in enkelt if ett not in FORE_EN_GRUPP and not VARIABEL.fullmatch(ett)]
    return skiljetecknet.startswith("(") and bool(vanliga) and not enkelt[-1].endswith("$")


def dela(alla_ord: list[str]) -> list[list[str]]:
    """Delar orden i enkla kommandon vid `;`, `&&`, `||`, `|`, `&` och parenteser. Ett kommando
    med ett mönster i en parentes får ordet som träffar varje sökväg."""
    kommandon: list[list[str]] = [[]]
    for ett in alla_ord:
        if ar_skiljetecken(ett):
            if ar_ett_monster(kommandon[-1], ett):
                kommandon[-1].append(ALLA_SOKVAGAR)
            kommandon.append([])
        else:
            kommandon[-1].append(ett)
    return [enkelt for enkelt in kommandon if enkelt]


def alternativen(innehallet: str) -> list[str]:
    """Det som skalet sätter i stället för `{innehållet}`. Ett intervall räknas som `*`."""
    if "," in innehallet:
        return innehallet.split(",")
    if ".." in innehallet:
        return ["*"]
    return [innehallet.join(VANLIGA_KLAMRAR)]


def gar_inte_att_tolka(ordet: str) -> bool:
    """Sant om klamrar är kvar i ett ord med komma, till exempel för att en av dem stod i
    citattecken."""
    return "," in ordet and bool({"{", "}"} & set(ordet))


def ersatt_klamrarna(ordet: str) -> list[str]:
    """Ordet en gång för varje alternativ i de första innersta klamrarna, i skalets ordning."""
    traff = KLAMRAR.search(ordet)
    if traff is None:
        return [ordet]
    fore, efter = ordet[: traff.start()], ordet[traff.end() :]
    return [f"{fore}{ett}{efter}" for ett in alternativen(traff[1])]


def utan_klamrar(ordet: str) -> list[str]:
    """Orden som skalet gör av ett ord med klamrar, till exempel `a.py` och `b.py` av
    `{a,b}.py`. Det sista ordet är det sista i skalet också. Fler alternativ än taket, eller
    klamrar som inte går att tolka, ger mönstret som träffar allt."""
    orden = [ordet]
    for _ in range(FLEST_KLAMRAR):
        nya = [nytt for ett in orden for nytt in ersatt_klamrarna(ett)]
        if len(nya) > FLEST_ALTERNATIV:
            return OPROVBARA_KLAMRAR
        if nya == orden:
            break
        orden = nya
    else:
        return OPROVBARA_KLAMRAR
    if any(map(gar_inte_att_tolka, orden)):
        return OPROVBARA_KLAMRAR
    vanster, hoger = VANLIGA_KLAMRAR
    return [ett.replace(vanster, "{").replace(hoger, "}") for ett in orden]


def expanderade(enkelt: list[str]) -> list[str]:
    """Orden i kommandot efter att skalet har ersatt klamrarna."""
    return [nytt for ett in enkelt for nytt in utan_klamrar(ett)]


def program(enkelt: list[str]) -> str:
    """Programmets namn utan katalog, så att `/usr/bin/git` räknas som `git`."""
    return os.path.basename(enkelt[0]) if enkelt else ""


def utan_variabler(enkelt: list[str]) -> list[str]:
    """Kommandot utan variabler framför, som i `GIT_PAGER=cat git log`."""
    plats = 0
    while plats < len(enkelt) and VARIABEL.fullmatch(enkelt[plats]):
        plats += 1
    return enkelt[plats:]


def som_i_skalet(enkelt: list[str]) -> list[str]:
    """Orden när skalet har ersatt klamrarna. I variablerna framför programmet ersätts de inte."""
    rest = utan_variabler(enkelt)
    return [*enkelt[: len(enkelt) - len(rest)], *expanderade(rest)]


def ar_citattecken(citat: str, tecken: str, forra: str) -> bool:
    """Sant om tecknet öppnar eller stänger ett citat. Efter ett bakstreck gör det inte det,
    utom inne i enkla citattecken, där bakstrecket är ett vanligt tecken."""
    if tecken not in "'\"":
        return False
    return forra != "\\" or citat == "'"


def citat_efter(citat: str, tecken: str, forra: str) -> str:
    """Vilket citattecken som är öppet efter det här tecknet. Tom text om inget är öppet."""
    if not ar_citattecken(citat, tecken, forra):
        return citat
    if not citat:
        return tecken
    return "" if tecken == citat else citat


def avslutar_find(kommando: str, plats: int, citat: str) -> bool:
    """Sant om `;` på platsen inte är ett skiljetecken för skalet: `\\;`, `';'` eller `";"`.
    Så avslutas `find -exec`. Efter två bakstreck är `;` ett vanligt skiljetecken."""
    fore = kommando[max(plats - 2, 0) : plats]
    if not citat:
        return fore.endswith("\\") and not fore.endswith("\\\\")
    return fore.endswith(citat) and kommando[plats + 1 : plats + 2] == citat


def for_tolken(kommando: str, plats: int, citat: str) -> str:
    """Tecknet som tolken ska se. `$` och backtick i enkla citattecken blir mellanslag, för
    där kör skalet inget. Ett `;` som avslutar `find -exec` blir `+`, så att kommandot inte
    delas där."""
    tecken = kommando[plats]
    if citat == "'" and tecken in "$`":
        return " "
    if tecken == ";" and avslutar_find(kommando, plats, citat):
        return "+"
    return tecken


def dolj_for_tolken(kommando: str) -> str:
    """Kommandot med de tecken utbytta som tolken annars läser fel, se `for_tolken`."""
    resultat = []
    citat = ""
    forra = ""
    for plats, tecken in enumerate(kommando):
        citat = citat_efter(citat, tecken, forra)
        resultat.append(for_tolken(kommando, plats, citat))
        forra = tecken
    return "".join(resultat)


def forbered(kommando: str) -> str:
    """Tar bort heredoc-texter och gör radbrytningar till `;`, så att varje rad blir ett
    eget kommando. En rad som slutar med bakstreck fortsätter på nästa."""
    utan_heredoc = HEREDOC.sub(r"\3 ", kommando)
    return dolj_for_tolken(utan_heredoc.replace("\\\n", " ").replace("\n", " ; "))


def ord_i(kommando: str) -> list[str] | None:
    """Orden i kommandot med skaltecknen som egna ord, eller None om det inte går att tolka."""
    tolk = shlex.shlex(forbered(kommando), posix=True, punctuation_chars=SKILJETECKEN)
    tolk.whitespace_split = True
    tolk.commenters = ""
    try:
        return list(tolk)
    except ValueError:
        return None


def efter_c_flaggan(enkelt: list[str]) -> list[str]:
    """Texten som ett skal kör med `-c`, också när flaggan står i en klunga som `-lc`."""
    platser = [plats for plats, ett in enumerate(enkelt) if C_FLAGGA.fullmatch(ett)]
    return enkelt[platser[0] + 1 : platser[0] + 2] if platser else []


def texter_till_skal(enkelt: list[str]) -> list[str]:
    """Texten efter `-c` för varje skal i kommandot, också bakom `find -exec` och `xargs`."""
    platser = [plats for plats, ett in enumerate(enkelt) if os.path.basename(ett) in SKAL]
    return [text for plats in platser for text in efter_c_flaggan(enkelt[plats:])]


def _kan_folja_avslutningen(resten: list[str]) -> bool:
    """Sant om orden kan stå efter avslutningen på `-exec`: inget, en omdirigering eller nästa
    del av uttrycket."""
    utan_siffran = resten[1:] if resten and resten[0].isdigit() else resten
    if utan_siffran and ar_omdirigering(utan_siffran[0]):
        return True
    return not resten or resten[0].startswith(("-", "!", ","))


def tolkningar_av_exec(efter_exec: list[str]) -> list[list[str]]:
    """Kommandot som `find -exec` kör, utan avslutningen och det som står efter den.

    `;` är redan utbytt mot `+` (`for_tolken`), och ett `+` kan också vara ett argument. Därför
    ges en tolkning per möjlig avslutning, och hooken nekar om någon av dem ska nekas. Kan det
    som står efter den sista inte följa en avslutning är hela raden också en tolkning.
    """
    sluten = [plats for plats, ett in enumerate(efter_exec) if ett.endswith("+")]
    tolkningar = [efter_exec[:slut] for slut in sluten]
    if sluten and _kan_folja_avslutningen(efter_exec[sluten[-1] + 1 :]):
        return tolkningar
    return [*tolkningar, efter_exec]


@dataclass(frozen=True)
class Platsen:
    """Var ett enkelt kommando står på översta nivån: skiljetecknen före och efter det, och om
    det står i en parentes. Ett tomt skiljetecken är början eller slutet av kommandot."""

    fore: str
    efter: str
    i_parentes: bool


def foljden(alla_ord: list[str]) -> list[str]:
    """Skiljetecknen i ordning, med ett tomt ord för varje enkelt kommando."""
    foljd: list[str] = []
    for ett in alla_ord:
        if ar_skiljetecken(ett):
            foljd.append(ett)
        elif not foljd or foljd[-1]:
            foljd.append("")
    return foljd


def platserna(alla_ord: list[str]) -> list[Platsen]:
    """Platsen för varje enkelt kommando på översta nivån, i samma ordning som orden."""
    foljd = ["", *foljden(alla_ord), ""]
    platser = []
    djup = 0
    for plats in range(1, len(foljd) - 1):
        ett = foljd[plats]
        if not ett:
            platser.append(Platsen(foljd[plats - 1], foljd[plats + 1], djup > 0))
        djup += ett.count("(") - ett.count(")")
    return platser


def flyttar_katalogen(enkelt: list[str], platsen: Platsen) -> bool:
    """Sant för `cd` utan variabler framför, utanför parenteser, i en kedja med `&&`."""
    return (
        enkelt[0] == "cd"
        and not platsen.i_parentes
        and platsen.efter == OCH
        and platsen.fore in FORE_CD_SOM_FLYTTAR
    )


def med_platserna(
    kommandon: list[list[str]], alla_ord: list[str]
) -> list[tuple[list[str], Platsen | None]]:
    """De enkla kommandona med sina platser. Kommandona på översta nivån, med orden `alla_ord`,
    kommer först, och kommandona i andra skal efter dem får ingen plats."""
    platser = platserna(alla_ord)
    # Utan `zip`, vars `strict=` saknas i datorns Python 3.9.
    return [
        (enkelt, platser[plats] if plats < len(platser) else None)
        for plats, enkelt in enumerate(kommandon)
    ]


def efter_cd_till(malet: Path) -> set[Path]:
    """Katalogen som `cd` går till, räknad både som bash gör (logiskt, där `l/..` tas bort som
    text) och fysiskt genom länkarna, som `cd -P` gör. Hooken prövar båda."""
    return {Path(os.path.normpath(malet)), malet.resolve()}


def flyttad(enkelt: list[str], session: Session) -> Session:
    """Sessionen i katalogen som `cd` går till, räknat från varje katalog som den kan stå i."""
    mal = utan_flaggor(enkelt[1:])
    malet = Path(mal[0] if mal else "~").expanduser()
    nya = sorted({ny for katalog in kataloger(session) for ny in efter_cd_till(katalog / malet)})
    return dataclasses.replace(session, katalog=nya[0], efter_cd=tuple(nya[1:]))


def forenad(forsta: Session, andra: Session) -> Session:
    """Sessionen som kan stå i katalogerna i båda, med den förstas katalog först."""
    alla = set(kataloger(forsta)) | set(kataloger(andra))
    return dataclasses.replace(forsta, efter_cd=tuple(sorted(alla - {forsta.katalog})))


@dataclass(frozen=True)
class Kedjan:
    """Sessionen där en kedja av kommandon med `&&` började, och sessionen nu."""

    borjan: Session
    nu: Session


# Hur sessionen följer ett `cd` som inte flyttar katalogen: en katalog läggs till.
FoljerCd = Callable[[list[str], Session], Session]


def efter_kommandot(
    kedjan: Kedjan, enkelt: list[str], platsen: Platsen | None, efter_cd: FoljerCd
) -> Kedjan:
    """Kedjan efter kommandot. Ett kommando i ett annat skal har ingen plats."""
    if platsen is None:
        return Kedjan(kedjan.borjan, efter_cd(enkelt, kedjan.nu))
    if flyttar_katalogen(enkelt, platsen):
        nu = flyttad(enkelt, kedjan.nu)
    else:
        nu = efter_cd(enkelt, kedjan.nu)
    if platsen.efter == OCH:
        return Kedjan(kedjan.borjan, nu)
    slutet = forenad(kedjan.borjan, nu)
    return Kedjan(slutet, slutet)
