"""Hooken som nekar andra läsvägar än skriptet för betrodd text (T309, spec 002 US6 scenario 4
och 5, FR-021, research R48 punkt 2).

`scripts/betrodd_text.py hook` är en PreToolUse-hook. Claude Code skickar anropet som JSON på
standard in. Hooken svarar 0 för att tillåta och 2 för att neka, med skälet på standard fel.
Funktionen `skal_att_neka(anrop)` ger skälet, eller `None` när anropet tillåts. Skälet
hänvisar till `scripts/betrodd_text.py`.

Listorna nedan är den exakta listan i R48 punkt 2: `gh`-kommandon som läser titlar, texter,
kommentarer, granskningar eller commit-meddelanden nekas, också i en kedja, och `WebFetch`
mot en issue eller PR. Kommandon som inte läser andras text tillåts.
"""

import io
import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import betrodd_text as skript

ROT = Path(__file__).resolve().parents[2]
SKRIPTET = ROT / "scripts" / "betrodd_text.py"
HANVISNINGEN = "scripts/betrodd_text.py"

TILLAT = 0
NEKA = 2

REPOT = "repos/Zappiamo-AB/dj-piggvar"

NEKADE_KOMMANDON = [
    # Exemplen i scenario 4, ordagrant.
    "gh pr view 12 --comments",
    f"gh api {REPOT}/issues/12/comments",
    "gh api repos/{owner}/{repo}/issues/12/comments",
    # Utan --json.
    "gh pr view 12",
    "gh pr list",
    "gh issue view 12",
    "gh issue view 12 --comments",
    "gh issue list",
    # Med textfälten.
    "gh pr view 12 --json title",
    "gh pr view 12 --json body",
    "gh pr view 12 --json comments",
    "gh pr view 12 --json reviews",
    "gh pr view 12 --json latestReviews",
    "gh pr view 12 --json commits",
    "gh pr view 12 --json number,body",
    "gh pr list --json number,title",
    "gh issue view 12 --json title,body",
    "gh issue list --json number,title",
    # gh api mot issues, PR:er, kommentarer, granskningar, sökning och GraphQL.
    f"gh api {REPOT}/issues/12",
    f"gh api {REPOT}/pulls/12",
    f"gh api {REPOT}/pulls/12/reviews",
    f"gh api {REPOT}/pulls/12/comments",
    f"gh api {REPOT}/pulls/12/commits",
    f"gh api {REPOT}/issues/comments/34",
    f"gh api --paginate {REPOT}/issues/12/comments",
    "gh api search/issues?q=repo:Zappiamo-AB/dj-piggvar",
    "gh api graphql -f query='{ viewer { login } }'",
    # I en kedja.
    "cd /tmp && gh pr view 12 --comments",
    "gh pr view 12 --comments | head -20",
]

TILLATNA_KOMMANDON = [
    # Exemplen i scenario 5, ordagrant.
    "gh pr checks 12",
    "gh pr diff 12",
    "gh pr create --draft",
    "gh pr comment 12 --body-file f.md",
    "gh pr view 12 --json number,headRefName,isDraft",
    # Resten av listan i R48 punkt 2.
    "gh pr edit 12 --body-file f.md",
    "gh pr ready 12",
    "gh issue create --title Fel --body-file f.md",
    "gh issue comment 12 --body-file f.md",
    "gh run list",
    "gh project item-edit --id X",
    "gh label list",
    "gh pr view 12 --json state,statusCheckRollup,files,author",
    "gh pr list --json number,headRefName",
    "gh issue view 12 --json number,state",
    "gh issue list --json number,state",
    # Det som inte är gh, och skriptet självt.
    "git status",
    "uv run pytest tests/unit",
    "uv run python scripts/betrodd_text.py pr 12",
]

NEKADE_ADRESSER = [
    "https://github.com/Zappiamo-AB/dj-piggvar/issues/12",
    "https://github.com/Zappiamo-AB/dj-piggvar/pull/12",
    "https://api.github.com/repos/Zappiamo-AB/dj-piggvar/issues/12/comments",
]


def _bash(kommando: str) -> dict[str, Any]:
    return {"tool_name": "Bash", "tool_input": {"command": kommando}}


def _webfetch(adress: str) -> dict[str, Any]:
    return {"tool_name": "WebFetch", "tool_input": {"url": adress, "prompt": "Sammanfatta."}}


def _ar_nekat_med_hanvisning(skalet: str | None) -> bool:
    return skalet is not None and HANVISNINGEN in skalet


@pytest.mark.scenario("002", "us6_s4")
@pytest.mark.parametrize("kommando", NEKADE_KOMMANDON)
def test_002_us6_s4_gh_som_laser_andras_text_nekas(kommando: str) -> None:
    skalet = skript.skal_att_neka(_bash(kommando))

    assert _ar_nekat_med_hanvisning(skalet), skalet


@pytest.mark.scenario("002", "us6_s4")
@pytest.mark.parametrize("adress", NEKADE_ADRESSER)
def test_002_us6_s4_webfetch_av_en_issue_eller_pr_nekas(adress: str) -> None:
    skalet = skript.skal_att_neka(_webfetch(adress))

    assert _ar_nekat_med_hanvisning(skalet), skalet


@pytest.mark.scenario("002", "us6_s5")
@pytest.mark.parametrize("kommando", TILLATNA_KOMMANDON)
def test_002_us6_s5_gh_som_inte_laser_andras_text_tillats(kommando: str) -> None:
    assert skript.skal_att_neka(_bash(kommando)) is None


# --- Scenario 11: strängen till ett skal (T321, research R48 punkt 5) ------------------------
# Ett `gh`-kommando som står som hela strängen till `bash -c`, `sh -c` eller `zsh -c`, eller
# som argumenten till `eval`, prövas som ett eget kommando: nekas med samma skäl som när det
# körs direkt, och tillåts när det tillåts direkt. Strängen citeras med enkla och dubbla
# citattecken.

NEKADE_I_STRANGEN = [
    # Exemplen i scenario 4, ordagrant.
    "gh pr view 12 --comments",
    f"gh api {REPOT}/issues/12/comments",
    "gh issue view 12",
]

TILLATNA_I_STRANGEN = [
    # Exemplen i scenario 5, ordagrant.
    "gh pr checks 12",
    "gh pr diff 12",
    "gh pr create --draft",
    "gh pr comment 12 --body-file f.md",
    "gh pr view 12 --json number,headRefName,isDraft",
]

SKALEN = ["bash -c", "sh -c", "zsh -c", "eval"]


def _med_enkla_citattecken(skalet: str, kommando: str) -> str:
    return f"{skalet} '{kommando}'"


def _med_dubbla_citattecken(skalet: str, kommando: str) -> str:
    return f'{skalet} "{kommando}"'


CITERINGARNA = [_med_enkla_citattecken, _med_dubbla_citattecken]


@pytest.mark.scenario("002", "us6_s11")
@pytest.mark.parametrize("citera", CITERINGARNA)
@pytest.mark.parametrize("skalet", SKALEN)
@pytest.mark.parametrize("kommando", NEKADE_I_STRANGEN)
def test_002_us6_s11_nekat_gh_i_strangen_till_ett_skal_nekas_med_samma_skal(
    kommando: str, skalet: str, citera: Callable[[str, str], str]
) -> None:
    skalet_direkt = skript.skal_att_neka(_bash(kommando))

    skalet_i_strangen = skript.skal_att_neka(_bash(citera(skalet, kommando)))

    assert _ar_nekat_med_hanvisning(skalet_direkt), skalet_direkt
    assert skalet_i_strangen == skalet_direkt


@pytest.mark.scenario("002", "us6_s11")
@pytest.mark.parametrize("citera", CITERINGARNA)
@pytest.mark.parametrize("skalet", SKALEN)
@pytest.mark.parametrize("kommando", TILLATNA_I_STRANGEN)
def test_002_us6_s11_tillatet_gh_i_strangen_till_ett_skal_tillats(
    kommando: str, skalet: str, citera: Callable[[str, str], str]
) -> None:
    assert skript.skal_att_neka(_bash(citera(skalet, kommando))) is None


# Fler former av samma regel (förgranskningen av PR #176): flera skal på flera rader, ett skal
# i backticks, flaggor före `-c`, skalet med hela sökvägen och ett kommando som `shlex` inte
# kan läsa, till exempel en heredoc med en apostrof.

NEKAT_GH = "gh issue view 12"

NEKADE_FORMER = [
    pytest.param(f"sh -c 'make x'\nbash -c \"{NEKAT_GH}\"", id="andra-skalet-pa-ny-rad"),
    pytest.param(f"bash -c 'make x'\nsh -c '{NEKAT_GH}'", id="andra-skalet-pa-ny-rad-enkla"),
    pytest.param(f'echo `bash -c "{NEKAT_GH}"`', id="skalet-i-backticks"),
    pytest.param(f"echo `eval {NEKAT_GH}`", id="eval-i-backticks"),
    pytest.param(f'bash -lc "{NEKAT_GH}"', id="flaggan-lc"),
    pytest.param(f'/bin/bash -c "{NEKAT_GH}"', id="hela-sokvagen"),
    pytest.param(f'bash -x -c "{NEKAT_GH}"', id="flagga-fore-c"),
    pytest.param(
        f'cat <<EOF\ndet är Piggvars\'\nEOF\nbash -c "{NEKAT_GH}"', id="heredoc-med-apostrof"
    ),
]


@pytest.mark.scenario("002", "us6_s11")
@pytest.mark.parametrize("kommando", NEKADE_FORMER)
def test_002_us6_s11_nekat_gh_i_fler_former_av_strangen_nekas(kommando: str) -> None:
    skalet_direkt = skript.skal_att_neka(_bash(NEKAT_GH))

    skalet_i_strangen = skript.skal_att_neka(_bash(kommando))

    assert _ar_nekat_med_hanvisning(skalet_direkt), skalet_direkt
    assert skalet_i_strangen == skalet_direkt


# Reservvägen (agentgranskningen av PR #176, bör åtgärdas 1): när `shlex` inte kan läsa hela
# kommandot, här för att en heredoc har en apostrof, får ett skiljetecken inuti strängen till
# skalet inte göra att `gh` i strängen går förlorad.

HEREDOC_MED_APOSTROF = "cat <<EOF\nPiggvar's\nEOF\n"

NEKADE_I_RESERVVAGEN = [
    pytest.param(
        f'{HEREDOC_MED_APOSTROF}bash -c "{NEKAT_GH}; echo klart"', id="semikolon-i-strangen"
    ),
    pytest.param(f'{HEREDOC_MED_APOSTROF}bash -c "{NEKAT_GH} | head"', id="pipe-i-strangen"),
    pytest.param(f'{HEREDOC_MED_APOSTROF}bash -c "{NEKAT_GH} & wait"', id="et-tecken-i-strangen"),
    pytest.param(
        f'{HEREDOC_MED_APOSTROF}bash -c "{NEKAT_GH}\necho klart"', id="radbrytning-i-strangen"
    ),
]


@pytest.mark.scenario("002", "us6_s11")
@pytest.mark.parametrize("kommando", NEKADE_I_RESERVVAGEN)
def test_002_us6_s11_nekat_gh_i_strangen_nekas_nar_shlex_inte_kan_lasa_kommandot(
    kommando: str,
) -> None:
    skalet_direkt = skript.skal_att_neka(_bash(NEKAT_GH))

    skalet_i_strangen = skript.skal_att_neka(_bash(kommando))

    assert _ar_nekat_med_hanvisning(skalet_direkt), skalet_direkt
    assert skalet_i_strangen == skalet_direkt


# En kedja av `eval` (agentgranskningen av PR #176, förslag 1) ska prövas snabbt. Tidsgränsen
# per test sänks till några sekunder, så att testet fäller sig självt i stället för att hänga.

KEDJA_AV_EVAL = "eval " * 40
KORT_TIDSGRANS_SEKUNDER = 5


@pytest.mark.scenario("002", "us6_s11")
@pytest.mark.timeout(KORT_TIDSGRANS_SEKUNDER)
def test_002_us6_s11_kedja_av_eval_fore_ett_tillatet_kommando_tillats_snabbt() -> None:
    assert skript.skal_att_neka(_bash(f"{KEDJA_AV_EVAL}gh pr checks 12")) is None


@pytest.mark.scenario("002", "us6_s11")
@pytest.mark.timeout(KORT_TIDSGRANS_SEKUNDER)
def test_002_us6_s11_kedja_av_eval_fore_ett_nekat_gh_nekas_snabbt() -> None:
    skalet_direkt = skript.skal_att_neka(_bash(NEKAT_GH))

    skalet_i_kedjan = skript.skal_att_neka(_bash(f"{KEDJA_AV_EVAL}{NEKAT_GH}"))

    assert _ar_nekat_med_hanvisning(skalet_direkt), skalet_direkt
    assert skalet_i_kedjan == skalet_direkt


# --- Scenario 10: kortet på boarden (R48 punkt 2, *Kortets id på boarden*) ---------------

PROJEKTET = "1 --owner Zappiamo-AB"

NEKADE_PROJEKTKOMMANDON = [
    f"gh project item-list {PROJEKTET}",
    f"gh project item-list {PROJEKTET} --format json",
    f"gh project item-list {PROJEKTET} --limit 200 --format json",
    f"gh project item-view {PROJEKTET} --id PVTI_lADOabc",
    f"gh project item-view {PROJEKTET} --id PVTI_lADOabc --format json",
]

TILLATNA_PROJEKTKOMMANDON = [
    f"gh project field-list {PROJEKTET} --format json",
    "gh project item-edit --id PVTI_lADOabc --project-id PVT_x --field-id F --text Review",
    "uv run python scripts/betrodd_text.py kort 12",
]


@pytest.mark.scenario("002", "us6_s10")
@pytest.mark.parametrize("kommando", NEKADE_PROJEKTKOMMANDON)
def test_002_us6_s10_kort_med_issuens_text_nekas(kommando: str) -> None:
    skalet = skript.skal_att_neka(_bash(kommando))

    assert _ar_nekat_med_hanvisning(skalet), skalet


@pytest.mark.scenario("002", "us6_s10")
@pytest.mark.parametrize("kommando", TILLATNA_PROJEKTKOMMANDON)
def test_002_us6_s10_falten_och_flytten_pa_boarden_tillats(kommando: str) -> None:
    assert skript.skal_att_neka(_bash(kommando)) is None


# --- Scenario 12: kortets status på boarden (T392, R48 punkt 2) ---------------------------
# Hooken nekar fortfarande korten på boarden, och hänvisningen nämner underkommandot
# `status <issue>`, som ger kortets id och värdet i fältet Status.

STATUSKOMMANDOT = "scripts/betrodd_text.py status <issue>"


@pytest.mark.scenario("002", "us6_s12")
@pytest.mark.parametrize("kommando", NEKADE_PROJEKTKOMMANDON)
def test_002_us6_s12_hanvisningen_vid_kort_namner_statuskommandot(kommando: str) -> None:
    skalet = skript.skal_att_neka(_bash(kommando))

    assert skalet is not None
    assert STATUSKOMMANDOT in skalet


@pytest.mark.scenario("002", "us6_s12")
def test_002_us6_s12_statuskommandot_tillats() -> None:
    kommandot = "uv run python scripts/betrodd_text.py status 12"

    assert skript.skal_att_neka(_bash(kommandot)) is None


# --- Skrivande `gh api`-anrop (T322, research R48 punkt 5) ----------------------------------
# GitHubs svar på en skrivning har hela objektet med titel och text. Ett skrivande anrop mot
# issues och PR:er tillåts bara med `--silent`, `--jq` eller `-q`. Ett anrop är skrivande med
# `-X`/`--method` POST, PATCH eller PUT, och med fält (`-f`, `-F`) eller `--input` utan metod,
# eftersom `gh api` då skickar en POST.

SKRIVANDE_UTAN_TYST_SVAR = [
    f"gh api -X POST {REPOT}/issues/12/comments -f body=x",
    f"gh api -X PATCH {REPOT}/pulls/12 -f title=x",
    f"gh api -X PUT {REPOT}/issues/12/labels -f labels[]=konflikt",
    f"gh api --method PATCH {REPOT}/issues/comments/34 -F body=@f.md",
    f"gh api --method=POST {REPOT}/issues -f title=x",
    f"gh api {REPOT}/issues/12/comments -f body=x",
    f"gh api {REPOT}/issues/12/comments -F body=@f.md",
    f"gh api {REPOT}/issues/12/comments --input f.json",
]

SKRIVANDE_MED_TYST_SVAR = [
    f"gh api -X POST {REPOT}/issues/12/comments -f body=x --silent",
    f"gh api -X PATCH {REPOT}/pulls/12 -f title=x --jq .number",
    f"gh api -X PUT {REPOT}/issues/12/labels -f labels[]=konflikt --silent",
    f"gh api --method PATCH {REPOT}/issues/comments/34 -F body=@f.md -q .id",
    f"gh api --method=POST {REPOT}/issues -f title=x --jq=.number",
    f"gh api {REPOT}/issues/12/comments -f body=x --silent",
    f"gh api {REPOT}/issues/12/comments -F body=@f.md --jq .id",
    f"gh api {REPOT}/issues/12/comments --input f.json --silent",
]

# En läsning är fortfarande en läsning med `--jq`, också med fält och `-X GET` och i GraphQL.
LASANDE_MED_JQ = [
    f"gh api {REPOT}/issues/12/comments --jq '.[].body'",
    f"gh api -X GET {REPOT}/issues -f state=open --jq '.[].title'",
    "gh api graphql -f query='{ viewer { login } }' --jq .data",
]


@pytest.mark.parametrize("kommando", SKRIVANDE_UTAN_TYST_SVAR)
def test_skrivande_gh_api_utan_silent_eller_jq_nekas(kommando: str) -> None:
    assert skript.skal_att_neka(_bash(kommando)) is not None


@pytest.mark.parametrize("kommando", SKRIVANDE_MED_TYST_SVAR)
def test_skrivande_gh_api_med_silent_eller_jq_tillats(kommando: str) -> None:
    assert skript.skal_att_neka(_bash(kommando)) is None


@pytest.mark.parametrize("kommando", LASANDE_MED_JQ)
def test_lasande_gh_api_med_jq_nekas_fortfarande(kommando: str) -> None:
    assert _ar_nekat_med_hanvisning(skript.skal_att_neka(_bash(kommando)))


# --- Skiljetecken inom citattecken (T353) ---------------------------------------------------
# `(`, `)`, `;`, `&&` och `|` inom citattecken delar inte kommandot. En titel enligt
# Conventional Commits, som `fix(001): x`, får inte skilja `--jq` eller `--silent` från
# `gh api`, så receptet i `docs/autonomt.md` för att öppna en PR tillåts. Ett skiljetecken
# utanför citattecken delar som förut, och `$( )` och backticks inom dubbla citattecken körs
# av skalet och prövas därför fortfarande.

TITLAR_MED_SKILJETECKEN = [
    pytest.param('title="fix(001): x"', id="parentes-dubbla"),
    pytest.param('title="fix: x (T350)"', id="parentes-sist"),
    pytest.param("'title=fix(001): x'", id="parentes-enkla"),
    pytest.param('title="a; b"', id="semikolon"),
    pytest.param('title="a && b"', id="och"),
    pytest.param('title="a | b"', id="pipe"),
]

TYSTA_SVAR = ["--jq .number", "--silent"]


def _oppna_pr(titeln: str, svaret: str = "") -> str:
    return f"gh api -X POST {REPOT}/pulls -f {titeln} {svaret}".strip()


@pytest.mark.parametrize("svaret", TYSTA_SVAR)
@pytest.mark.parametrize("titeln", TITLAR_MED_SKILJETECKEN)
def test_skrivande_gh_api_med_skiljetecken_inom_citattecken_och_tyst_svar_tillats(
    titeln: str, svaret: str
) -> None:
    assert skript.skal_att_neka(_bash(_oppna_pr(titeln, svaret))) is None


@pytest.mark.parametrize("titeln", TITLAR_MED_SKILJETECKEN)
def test_skrivande_gh_api_med_skiljetecken_inom_citattecken_utan_tyst_svar_nekas(
    titeln: str,
) -> None:
    assert skript.skal_att_neka(_bash(_oppna_pr(titeln))) is not None


def test_receptet_for_att_oppna_en_pr_tillats_med_en_titel_enligt_conventional_commits() -> None:
    kommando = (
        f"R={REPOT}\n"
        'gh api -X POST $R/pulls -f title="fix(001): x" -f head=agent/t350 -f base=main'
        ' -F draft=true -f body="Klara uppgifter: T350 (PR #190)" --jq .number'
    )

    assert skript.skal_att_neka(_bash(kommando)) is None


NEKADE_EFTER_SKILJETECKEN_UTANFOR_CITATTECKEN = [
    pytest.param('echo "a"; gh pr view 5', id="semikolon"),
    pytest.param('echo "a (b)" && gh pr view 5', id="och-efter-parentes-i-citat"),
    pytest.param("echo 'a; b' | gh issue view 5", id="pipe-efter-semikolon-i-citat"),
    pytest.param('(echo "a)"; gh pr view 5 --comments)', id="parentes-i-citat-i-subskal"),
    pytest.param('echo "a" & gh issue view 5', id="bakgrund"),
    pytest.param('echo "a"\ngh pr view 5', id="radbrytning"),
]


@pytest.mark.parametrize("kommando", NEKADE_EFTER_SKILJETECKEN_UTANFOR_CITATTECKEN)
def test_lasande_gh_efter_skiljetecken_utanfor_citattecken_nekas(kommando: str) -> None:
    assert _ar_nekat_med_hanvisning(skript.skal_att_neka(_bash(kommando)))


# Skalet läser citattecken på ett annat sätt än `shlex` i två fall: ANSI-C-citat (`$'\''` är
# ett `'`) och citattecken i en kommentar (`#"` eller `# don't`). Skalet kör då ett `gh` som
# `shlex` ser som en del av en sträng, så en läsning prövas utan hänsyn till citattecken
# (förgranskningen av PR #190).
NEKADE_DAR_SKALET_LASER_CITATTECKEN_ANNORLUNDA = [
    pytest.param("echo $'\\'' ; gh pr view 5 #'", id="ansi-c-citat"),
    pytest.param('echo x #"\ngh pr view 5\n: #"', id="dubbelt-citattecken-i-kommentar"),
    pytest.param("echo x # don't\ngh pr view 5\n: # don't", id="apostrof-i-kommentar"),
]


@pytest.mark.parametrize("kommando", NEKADE_DAR_SKALET_LASER_CITATTECKEN_ANNORLUNDA)
def test_lasande_gh_som_skalet_kor_men_shlex_ser_som_strang_nekas(kommando: str) -> None:
    assert _ar_nekat_med_hanvisning(skript.skal_att_neka(_bash(kommando)))


NEKADE_INOM_DUBBLA_CITATTECKEN = [
    pytest.param('echo "$(gh pr view 5)"', id="dollarparentes"),
    pytest.param('echo "`gh pr view 5`"', id="backticks"),
    pytest.param(_oppna_pr('title="$(gh pr view 5 --comments)"', "--jq .number"), id="i-titeln"),
    pytest.param(_oppna_pr('title="x `gh issue view 5`"', "--silent"), id="backticks-i-titeln"),
]


@pytest.mark.parametrize("kommando", NEKADE_INOM_DUBBLA_CITATTECKEN)
def test_lasande_gh_i_kommandosubstitution_inom_dubbla_citattecken_nekas(kommando: str) -> None:
    assert _ar_nekat_med_hanvisning(skript.skal_att_neka(_bash(kommando)))


# Ett skal i en kommandosubstitution inom dubbla citattecken (T362, issue #193, research R48
# punkt 2): skalet kör `$( )` och backticks också inom dubbla citattecken, så strängen till
# `bash -c` eller `eval` där prövas som ett eget kommando.

NEKADE_LASNINGAR_I_SKAL_I_SUBSTITUTION = [
    pytest.param("echo \"$(bash -c 'gh pr view 5')\"", id="bash-c-i-dollarparentes"),
    pytest.param("echo \"$(sh -c 'gh issue view 5')\"", id="sh-c-i-dollarparentes"),
    pytest.param('echo "$(eval gh pr view 5 --comments)"', id="eval-i-dollarparentes"),
    pytest.param("echo \"`bash -c 'gh pr view 5'`\"", id="bash-c-i-backticks"),
    pytest.param(
        _oppna_pr("title=\"x $(bash -c 'gh issue view 5')\"", "--jq .number"),
        id="bash-c-i-titeln",
    ),
]

NEKADE_SKRIVNINGAR_I_SKAL_I_SUBSTITUTION = [
    pytest.param(
        f"echo \"$(bash -c 'gh api -X POST {REPOT}/issues/5/comments -f body=x')\"",
        id="bash-c-i-dollarparentes",
    ),
    pytest.param(
        f'echo "$(eval gh api -X PATCH {REPOT}/issues/5 -f title=x)"', id="eval-i-dollarparentes"
    ),
]

TILLATNA_I_SKAL_I_SUBSTITUTION = [
    pytest.param("echo \"$(bash -c 'gh pr checks 12')\"", id="checks"),
    pytest.param('echo "$(eval gh pr view 12 --json number,isDraft)"', id="json-utan-text"),
]


@pytest.mark.parametrize("kommando", NEKADE_LASNINGAR_I_SKAL_I_SUBSTITUTION)
def test_lasande_gh_i_skal_i_kommandosubstitution_inom_dubbla_citattecken_nekas(
    kommando: str,
) -> None:
    assert _ar_nekat_med_hanvisning(skript.skal_att_neka(_bash(kommando)))


@pytest.mark.parametrize("kommando", NEKADE_SKRIVNINGAR_I_SKAL_I_SUBSTITUTION)
def test_skrivande_gh_api_i_skal_i_kommandosubstitution_utan_tyst_svar_nekas(
    kommando: str,
) -> None:
    assert skript.skal_att_neka(_bash(kommando)) is not None


@pytest.mark.parametrize("kommando", TILLATNA_I_SKAL_I_SUBSTITUTION)
def test_tillatet_gh_i_skal_i_kommandosubstitution_inom_dubbla_citattecken_tillats(
    kommando: str,
) -> None:
    assert skript.skal_att_neka(_bash(kommando)) is None


# En skrivning där skalet läser citattecken på ett annat sätt än `shlex` (T363, issue #194):
# med ANSI-C-citat eller ett citattecken i en kommentar kör skalet ett `gh api` utan `--jq`
# eller `--silent`, medan `shlex` ser det som en del av en sträng eller låter `--jq` höra till
# ett tidigare anrop. Receptet för att öppna en PR med en titel enligt Conventional Commits
# tillåts fortfarande (testet ovan).

ANROP_UTAN_TYST_SVAR = f"gh api -X PATCH {REPOT}/issues/5 -f title=x"
ANROP_MED_TYST_SVAR = f"{ANROP_UTAN_TYST_SVAR} --jq .number"

NEKADE_SKRIVNINGAR_DAR_SKALET_LASER_CITATTECKEN_ANNORLUNDA = [
    pytest.param(
        f"gh api -X PATCH {REPOT}/issues/5 -f body=$'\\'' ; {ANROP_UTAN_TYST_SVAR} #' --jq .n",
        id="ansi-c-citat-jq-till-forsta-anropet",
    ),
    pytest.param(f"echo $'\\'' ; {ANROP_UTAN_TYST_SVAR} #'", id="ansi-c-citat"),
    pytest.param(
        f'{ANROP_MED_TYST_SVAR} #"\n{ANROP_UTAN_TYST_SVAR}\n: #"',
        id="dubbelt-citattecken-i-kommentar",
    ),
    pytest.param(
        f"{ANROP_MED_TYST_SVAR} # don't\n{ANROP_UTAN_TYST_SVAR}\n: # don't",
        id="apostrof-i-kommentar",
    ),
    pytest.param(
        f"echo a\\ #; {ANROP_UTAN_TYST_SVAR}",
        id="bradgard-efter-skyddat-blanksteg",
    ),
    pytest.param(
        f"echo a\\\n#x; {ANROP_UTAN_TYST_SVAR}",
        id="bradgard-efter-fortsattningsrad",
    ),
    pytest.param(
        f"echo \\\n#'\n{ANROP_UTAN_TYST_SVAR}\necho \\\n#' --jq .n",
        id="bradgard-forst-i-ordet-efter-fortsattningsrad",
    ),
]


@pytest.mark.parametrize("kommando", NEKADE_SKRIVNINGAR_DAR_SKALET_LASER_CITATTECKEN_ANNORLUNDA)
def test_skrivande_gh_api_som_skalet_kor_utan_tyst_svar_men_shlex_inte_ser_nekas(
    kommando: str,
) -> None:
    assert skript.skal_att_neka(_bash(kommando)) is not None


# ANSI-C-följder med oktala tal och `\uHHHH` (T364, issue #200): skalet gör om dem till
# tecken i `$'…'`, så en adress till `gh api` som skrivs med dem är samma adress. `\151` och
# `\u0069` är `i`, `\57` och `\u002f` är `/`.

ADRESSER_MED_ANSI_C_FOLJDER = [
    pytest.param(f"$'{REPOT}/\\151ssues/5'", id="oktalt-tal-med-tre-siffror"),
    pytest.param(f"$'{REPOT}\\57issues/5'", id="oktalt-tal-med-tva-siffror"),
    pytest.param(f"$'{REPOT}/\\u0069ssues/5'", id="u-och-fyra-hexsiffror"),
    pytest.param(f"$'{REPOT}\\u002fpulls/5'", id="u-och-snedstreck"),
]


@pytest.mark.parametrize("adressen", ADRESSER_MED_ANSI_C_FOLJDER)
def test_lasande_gh_api_med_adressen_i_ansi_c_foljder_nekas(adressen: str) -> None:
    assert _ar_nekat_med_hanvisning(skript.skal_att_neka(_bash(f"gh api {adressen}")))


@pytest.mark.parametrize("adressen", ADRESSER_MED_ANSI_C_FOLJDER)
def test_skrivande_gh_api_med_adressen_i_ansi_c_foljder_utan_tyst_svar_nekas(
    adressen: str,
) -> None:
    kommando = f"gh api -X PATCH {adressen} -f title=x"

    assert skript.skal_att_neka(_bash(kommando)) is not None


@pytest.mark.parametrize("adressen", ADRESSER_MED_ANSI_C_FOLJDER)
def test_skrivande_gh_api_med_adressen_i_ansi_c_foljder_och_tyst_svar_tillats(
    adressen: str,
) -> None:
    kommando = f"gh api -X PATCH {adressen} -f title=x --jq .number"

    assert skript.skal_att_neka(_bash(kommando)) is None


# Ett `"` inuti en kommandosubstitution inom dubbla citattecken (T365, issue #201): skalet
# börjar ett nytt citat inuti `"$( )"`, medan `shlex` läser `"` där som slutet på det yttre
# citatet. Med ett `'` inom det inre citatet ser `shlex` kommandot mellan två sådana
# substitutioner som en sträng, och det sista `#'"` är en kommentar för skalet.

SUBSTITUTION_MED_CITAT = 'echo "$(echo "\'")"'

NEKADE_EFTER_CITAT_I_SUBSTITUTION = [
    pytest.param(
        f"{SUBSTITUTION_MED_CITAT} ; {ANROP_UTAN_TYST_SVAR} ; {SUBSTITUTION_MED_CITAT} #'\"",
        id="skrivning-utan-tyst-svar",
    ),
    pytest.param(
        f'{SUBSTITUTION_MED_CITAT} ; bash -c "{NEKAT_GH}" ; {SUBSTITUTION_MED_CITAT} #\'"',
        id="lasning-i-strangen-till-ett-skal",
    ),
]


@pytest.mark.parametrize("kommando", NEKADE_EFTER_CITAT_I_SUBSTITUTION)
def test_gh_mellan_substitutioner_med_citat_inom_dubbla_citattecken_nekas(kommando: str) -> None:
    assert skript.skal_att_neka(_bash(kommando)) is not None


def test_tillatet_gh_mellan_substitutioner_med_citat_inom_dubbla_citattecken_tillats() -> None:
    kommando = f"{SUBSTITUTION_MED_CITAT} ; {ANROP_MED_TYST_SVAR} ; {SUBSTITUTION_MED_CITAT} #'\""

    assert skript.skal_att_neka(_bash(kommando)) is None


# Raderna i ett här-dokument är data (T366, issue #202): ett citattecken i två här-dokument
# får inte gömma ett kommando som skalet kör mellan dem. Ett nekat `gh` på egen rad i ett
# här-dokument nekas fortfarande, eftersom de falska träffarna behålls (research R48 punkt 2).


def _mellan_tva_har_dokument(kommandot: str, citattecknet: str, avgransaren: str = "E") -> str:
    har_dokumentet = f"cat <<{avgransaren}\n{citattecknet}\nE\n"
    return f"{har_dokumentet}{kommandot}\n{har_dokumentet}"


NEKADE_MELLAN_HAR_DOKUMENT = [
    pytest.param(_mellan_tva_har_dokument(ANROP_UTAN_TYST_SVAR, "'"), id="skrivning-apostrof"),
    pytest.param(_mellan_tva_har_dokument(ANROP_UTAN_TYST_SVAR, '"'), id="skrivning-citattecken"),
    pytest.param(
        _mellan_tva_har_dokument(ANROP_UTAN_TYST_SVAR, "'", "'E'"),
        id="skrivning-citerad-avgransare",
    ),
    pytest.param(
        _mellan_tva_har_dokument(f"bash -c '{NEKAT_GH}'", '"'),
        id="lasning-i-strangen-till-ett-skal",
    ),
]


@pytest.mark.parametrize("kommando", NEKADE_MELLAN_HAR_DOKUMENT)
def test_gh_mellan_tva_har_dokument_med_citattecken_nekas(kommando: str) -> None:
    assert skript.skal_att_neka(_bash(kommando)) is not None


# Hooken får inte hoppa över fler rader än bash (agentgranskningen av a72fbd8 i #199). Ett `<<`
# som inte är ett här-dokument, eller ett här-dokument som bash avslutar tidigare än hooken,
# får inte gömma skrivningen efter sig. Bash kör skrivningen i alla fallen.
NEKADE_SKRIVNINGAR_EFTER_RADER_SOM_INTE_AR_HAR_DOKUMENT = [
    pytest.param(f"((x=1<<true))\n{ANROP_UTAN_TYST_SVAR}\ntrue", id="bitforskjutning-i-aritmetik"),
    pytest.param(
        f"echo $((1<<true))\n{ANROP_UTAN_TYST_SVAR}\ntrue",
        id="bitforskjutning-i-aritmetisk-expansion",
    ),
    pytest.param(
        f"a=b\necho ${{a/<<true/x}}\n{ANROP_UTAN_TYST_SVAR}\ntrue",
        id="monster-i-parameterexpansion",
    ),
    # Bash läser avgränsaren `$'E'` som `E`, så här-dokumentet slutar före skrivningen.
    pytest.param(
        f"cat <<$'E'\nPiggvar\nE\n{ANROP_UTAN_TYST_SVAR}\n$E", id="avgransare-med-ansi-c-citat"
    ),
]


@pytest.mark.parametrize("kommando", NEKADE_SKRIVNINGAR_EFTER_RADER_SOM_INTE_AR_HAR_DOKUMENT)
def test_skrivande_gh_api_utan_tyst_svar_efter_rader_som_inte_ar_har_dokument_nekas(
    kommando: str,
) -> None:
    assert skript.skal_att_neka(_bash(kommando)) is not None


NEKADE_I_HAR_DOKUMENT = [
    pytest.param(f"bash <<E\n{NEKAT_GH}\nE", id="har-dokument-in-i-ett-skal"),
    pytest.param(f"cat <<E\n$({NEKAT_GH})\nE", id="kommandosubstitution-i-har-dokumentet"),
]


@pytest.mark.parametrize("kommando", NEKADE_I_HAR_DOKUMENT)
def test_nekat_gh_i_ett_har_dokument_nekas_fortfarande(kommando: str) -> None:
    assert _ar_nekat_med_hanvisning(skript.skal_att_neka(_bash(kommando)))


TILLATNA_MED_HAR_DOKUMENT = [
    pytest.param(
        f"gh api -X POST {REPOT}/issues/5/comments -F body=@- --silent <<E\nPiggvar's\nE",
        id="skrivning-med-silent-och-apostrof-i-texten",
    ),
    pytest.param(
        _mellan_tva_har_dokument(ANROP_MED_TYST_SVAR, "'"), id="skrivning-med-jq-mellan-dokumenten"
    ),
]


@pytest.mark.parametrize("kommando", TILLATNA_MED_HAR_DOKUMENT)
def test_tillaten_skrivning_med_har_dokument_tillats(kommando: str) -> None:
    assert skript.skal_att_neka(_bash(kommando)) is None


def test_webfetch_av_annat_an_issues_och_pr_er_tillats() -> None:
    assert skript.skal_att_neka(_webfetch("https://docs.github.com/en/rest")) is None


def test_andra_verktyg_tillats() -> None:
    anrop = {"tool_name": "Read", "tool_input": {"file_path": str(SKRIPTET)}}

    assert skript.skal_att_neka(anrop) is None


def _kor_hooken(anrop: dict[str, Any]) -> subprocess.CompletedProcess[str]:
    """Kör hooken som Claude Code gör, med anropet på standard in."""
    return subprocess.run(
        [sys.executable, str(SKRIPTET), "hook"],
        input=json.dumps(anrop),
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.scenario("002", "us6_s4")
def test_002_us6_s4_hooken_nekar_med_kod_2_och_hanvisar_till_skriptet() -> None:
    anrop = _bash("gh pr view 12 --comments")

    resultat = _kor_hooken(anrop)

    assert resultat.returncode == NEKA, resultat
    assert str(skript.skal_att_neka(anrop)) in resultat.stderr, resultat.stderr


DATORNS_PYTHON = Path("/usr/bin/python3")


def _kor_hooken_med_datorns_python(anrop: dict[str, Any]) -> subprocess.CompletedProcess[str]:
    """Hookarna körs med datorns `python3` (3.9), utan `uv` (T210)."""
    return subprocess.run(
        [str(DATORNS_PYTHON), str(SKRIPTET), "hook"],
        input=json.dumps(anrop),
        capture_output=True,
        text=True,
        check=False,
    )


UTAN_DATORNS_PYTHON = pytest.mark.skipif(
    not DATORNS_PYTHON.exists(), reason="datorn saknar /usr/bin/python3"
)


# --- Hooken som själv fallerar (T367) ------------------------------------------------------
# Ett fel i hooken avslutar den med en annan kod än 2, och då tillåter Claude Code anropet.
# Hooken ska i stället neka. Kommandot nedan är tillåtet i sig (scenario 5), så det är bara
# felet som kan neka det.

NASTLINGAR_OVER_GRANSEN = 1000


def _manga_nastlade_substitutioner(kommandot: str) -> str:
    """`echo "$("$(… kommandot …)")"`, djupare än Pythons gräns för rekursion."""
    return "echo " + '"$(' * NASTLINGAR_OVER_GRANSEN + kommandot + ')"' * NASTLINGAR_OVER_GRANSEN


def test_hooken_nekar_nar_kommandot_nar_grans_for_rekursion() -> None:
    anrop = _bash(_manga_nastlade_substitutioner("gh pr checks 12"))

    resultat = _kor_hooken(anrop)

    assert resultat.returncode == NEKA, resultat.stderr[-500:]


def _fallerar(anrop: dict[str, Any]) -> str | None:
    raise KeyError(anrop.get("tool_name"))


def test_hooken_nekar_nar_provningen_kastar_ett_undantag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(skript, "skal_att_neka", _fallerar)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(_bash("gh pr checks 12"))))

    assert skript.main(["hook"]) == NEKA


@UTAN_DATORNS_PYTHON
def test_hooken_nekar_med_datorns_python() -> None:
    anrop = _bash("gh pr view 12 --comments")

    resultat = _kor_hooken_med_datorns_python(anrop)

    assert resultat.returncode == NEKA, resultat.stderr
    assert str(skript.skal_att_neka(anrop)) in resultat.stderr, resultat.stderr


@UTAN_DATORNS_PYTHON
def test_hooken_tillater_med_datorns_python() -> None:
    resultat = _kor_hooken_med_datorns_python(_bash("gh pr checks 12"))

    assert resultat.returncode == TILLAT, resultat.stderr


@pytest.mark.scenario("002", "us6_s5")
def test_002_us6_s5_hooken_tillater_med_kod_0() -> None:
    resultat = _kor_hooken(_bash("gh pr checks 12"))

    assert resultat.returncode == TILLAT, resultat


# --- Hooken i .claude/settings.json (R48 punkt 2, *Hooken körs inte i CI*) -----------------
# Kommandot kör `scripts/betrodd_text.py hook` från `$CLAUDE_PROJECT_DIR` med datorns
# `python3`, och avslutar med 0 när `GITHUB_ACTIONS` är satt, innan något skript körs. I CI är
# arbetskatalogen PR:ens utcheckning, så skriptet där är PR:ens kod.

INSTALLNINGARNA = ROT / ".claude" / "settings.json"


def _hookarnas_kommandon() -> list[str]:
    """Kommandona i PreToolUse-hookarna med matcher "*"."""
    installningarna = json.loads(INSTALLNINGARNA.read_text(encoding="utf-8"))
    posterna = installningarna.get("hooks", {}).get("PreToolUse", [])
    alla = [post for post in posterna if post.get("matcher") == "*"]
    return [str(hook.get("command", "")) for post in alla for hook in post.get("hooks", [])]


def _hookens_kommando() -> str:
    kommandona = [k for k in _hookarnas_kommandon() if "scripts/betrodd_text.py hook" in k]
    assert len(kommandona) == 1, _hookarnas_kommandon()
    return kommandona[0]


def _miljon(katalog: Path, projektet: Path, i_ci: bool) -> dict[str, str]:
    """Miljön för kommandot: datorns python3 först i PATH, och GITHUB_ACTIONS bara i CI."""
    miljon = {nyckel: varde for nyckel, varde in os.environ.items() if nyckel != "GITHUB_ACTIONS"}
    (katalog / "python3").symlink_to(DATORNS_PYTHON)
    miljon["PATH"] = f"{katalog}{os.pathsep}{miljon.get('PATH', '')}"
    miljon["CLAUDE_PROJECT_DIR"] = str(projektet)
    return miljon | ({"GITHUB_ACTIONS": "true"} if i_ci else {})


def _kor_installningarnas_kommando(
    miljon: dict[str, str], anrop: dict[str, Any]
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["/bin/sh", "-c", _hookens_kommando()],
        input=json.dumps(anrop),
        env=miljon,
        capture_output=True,
        text=True,
        check=False,
    )


def test_installningarna_har_hooken_med_projektkatalogen() -> None:
    assert "CLAUDE_PROJECT_DIR" in _hookens_kommando(), _hookens_kommando()


@UTAN_DATORNS_PYTHON
def test_hooken_i_installningarna_kor_inget_skript_i_ci(tmp_path: Path) -> None:
    """Projektkatalogen saknar skriptet. Kommandot ska ändå avsluta med 0 i CI."""
    utan_skriptet = tmp_path / "projekt"
    utan_skriptet.mkdir()
    miljon = _miljon(tmp_path, utan_skriptet, i_ci=True)

    resultat = _kor_installningarnas_kommando(miljon, _bash("gh pr view 12 --comments"))

    assert resultat.returncode == TILLAT, resultat.stderr


@UTAN_DATORNS_PYTHON
def test_hooken_i_installningarna_nekar_utanfor_ci(tmp_path: Path) -> None:
    anrop = _bash("gh pr view 12 --comments")

    resultat = _kor_installningarnas_kommando(_miljon(tmp_path, ROT, i_ci=False), anrop)

    assert resultat.returncode == NEKA, resultat.stderr
    assert str(skript.skal_att_neka(anrop)) in resultat.stderr, resultat.stderr


@UTAN_DATORNS_PYTHON
def test_hooken_i_installningarna_tillater_utanfor_ci(tmp_path: Path) -> None:
    resultat = _kor_installningarnas_kommando(
        _miljon(tmp_path, ROT, i_ci=False), _bash("gh pr checks 12")
    )

    assert resultat.returncode == TILLAT, resultat.stderr
