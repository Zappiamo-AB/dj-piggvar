"""Säkerhetskopian av innehållet, `.github/workflows/sakerhetskopia.yml` (T117, research R24).

Ägarens beslut 2026-12-29 (R24, *Ändring 2026-12-29*), som testerna prövar:

- Datasetet `production` exporteras varje natt, med utkast och bilder. Varje körning ger en ny
  fil, `production/<datum>-<körningens id>-<försök>.tar.gz`, som laddas upp med `If-None-Match`.
- Arkivet går att läsa och innehåller `data.ndjson`, annars laddas det inte upp.
- Projektets id, rollens ARN och bucketens namn är variabler i GitHub-miljön `sakerhetskopia`,
  med namnen i `docs/drift.md` §10. Saknas en variabel eller hemligheten fallerar jobbet.
- Har kopieringen inte lyckats, också när den avbryts vid tidsgränsen, öppnas en issue med
  etiketten `sakerhetskopia`, eller så kommenteras den som redan är öppen.

Testerna kör jobbens skript med låtsade `npx`, `npm`, `aws` och `gh` (`arbetsflodeskorning.py`),
så att de prövar vad jobben gör och inte hur skripten är skrivna. De låtsade kommandona fallerar
som de riktiga: `npx` utan token eller projekt-id, `aws` utan bucket och `gh` utan token eller
repo. Att actions är fästa med SHA, att utcheckningen inte sparar token och att jobb och steg har
namn prövas för alla arbetsflöden i `test_actions_fasta_med_sha.py`, `test_utcheckningarna.py`
och `test_actions_node24_och_namn.py`.
"""

import io
import json
import random
import re
import sys
import tarfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
import yaml

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "tests" / "unit"))

import arbetsfloden  # noqa: E402
from arbetsflodeskorning import Jobbkorning, Verkstad, skapa_verkstad  # noqa: E402

SAKERHETSKOPIA = arbetsfloden.ARBETSFLODEN / "sakerhetskopia.yml"
MILJON = "sakerhetskopia"
ETIKETTEN = "sakerhetskopia"
LAS_TOKEN = "${{ secrets.SANITY_LAS_TOKEN }}"
ROLLENS_ARN = "${{ vars.SAKERHETSKOPIA_ROLL_ARN }}"
LOGGA_IN = "aws-actions/configure-aws-credentials@"
LADDA_UPP = "aws s3api put-object"
CHECKA_UT = "actions/checkout@"
EXPORTEN = re.compile(r"\bdatasets? export\b")
HEMLIGHET = re.compile(r"\bsecrets\b(?:\.(\w+))?")
VARJE_NATT = re.compile(r"\d{1,2} ([0-4]|2[1-3]) \* \* \*")  # UTC, som GitHub räknar
NYCKELN = re.compile(r"production/\d{4}-\d{2}-\d{2}-1234567-2\.tar\.gz")
VARDEN_SOM_KAN_SAKNAS = ("vars.", "secrets.", "env.", "outputs")

VARIABLERNA = {
    "SANITY_PROJEKT_ID": "exempelprojekt",
    "SAKERHETSKOPIA_ROLL_ARN": "arn:aws:iam::111111111111:role/djpiggvar-sakerhetskopia",
    "SAKERHETSKOPIA_BUCKET": "exempel-bucket",
}
HEMLIGHETERNA = {"SANITY_LAS_TOKEN": "exempel-token", "GITHUB_TOKEN": "exempel-github-token"}
GITHUB = {
    "run_id": "1234567",
    "run_attempt": "2",
    "server_url": "https://github.com",
    "repository": "exempel/repo",
    "token": "exempel-github-token",
}
KORNINGENS_ADRESS = "https://github.com/exempel/repo/actions/runs/1234567"

Data = dict[str, Any]


def _som_text(varde: object) -> str:
    """Värdet som YAML-text, så att ett jobb eller steg kan sökas igenom."""
    return yaml.safe_dump(varde, allow_unicode=True, width=10_000)


def _flodet() -> dict[Any, Any]:
    return arbetsfloden.las_yaml(SAKERHETSKOPIA)


def _det_enda_jobbet(beskrivning: str, jobben: dict[str, Data]) -> tuple[str, Data]:
    assert len(jobben) == 1, f"ett jobb i sakerhetskopia.yml ska {beskrivning}: {list(jobben)}"
    return next(iter(jobben.items()))


def _exporterar(steg: Data) -> bool:
    return EXPORTEN.search(str(steg.get("run", ""))) is not None


def _kopieringen() -> tuple[str, Data]:
    """Jobbet som exporterar datasetet, med sitt id."""
    jobben = arbetsfloden.jobben(SAKERHETSKOPIA).items()
    exporterar = {n: jobb for n, jobb in jobben if any(map(_exporterar, jobb["steps"]))}
    return _det_enda_jobbet("exportera datasetet", exporterar)


def _larmet() -> Data:
    """Jobbet som öppnar en issue."""
    jobben = arbetsfloden.jobben(SAKERHETSKOPIA).items()
    larmar = {n: jobb for n, jobb in jobben if "gh issue create" in _som_text(jobb)}
    return _det_enda_jobbet("öppna en issue", larmar)[1]


def _exportsteget() -> Data:
    (steget,) = [steg for steg in _kopieringen()[1]["steps"] if _exporterar(steg)]
    return steget


def _platsen(text: str, falt: str) -> int:
    """Platsen i kopieringen för det enda steget med texten i fältet, `run` eller `uses`."""
    stegen = _kopieringen()[1]["steps"]
    (platsen,) = [nr for nr, steg in enumerate(stegen) if text in str(steg.get(falt, ""))]
    return platsen


def _behorigheterna(jobbet: Data) -> Any:
    """Jobbets egna behörigheter, annars arbetsflödets."""
    return jobbet.get("permissions", _flodet().get("permissions"))


def _hemligheterna_i(varde: object) -> set[str]:
    """Hemligheternas namn. `toJSON(secrets)` och `secrets[...]` ger ett tomt namn."""
    return set(HEMLIGHET.findall(_som_text(varde)))


# --- När arbetsflödet körs --------------------------------------------------------------------


def test_sakerhetskopian_kors_bara_enligt_schema_och_for_hand() -> None:
    assert set(arbetsfloden.utlosarna(SAKERHETSKOPIA)) == {"schedule", "workflow_dispatch"}


def test_sakerhetskopian_kors_varje_natt() -> None:
    (schemat,) = arbetsfloden.utlosarna(SAKERHETSKOPIA)["schedule"]

    assert VARJE_NATT.fullmatch(schemat["cron"]), schemat


def test_varje_jobb_har_en_tidsgrans() -> None:
    jobben = arbetsfloden.jobben(SAKERHETSKOPIA)

    assert [namn for namn, jobb in jobben.items() if "timeout-minutes" not in jobb] == []


# --- Kopieringens miljö, behörigheter och hemlighet -------------------------------------------


def test_kopieringen_anvander_miljon_sakerhetskopia() -> None:
    miljon = _kopieringen()[1].get("environment")

    assert miljon in (MILJON, {"name": MILJON})


def test_kopieringen_far_bara_lasa_koden_och_hamta_en_id_token() -> None:
    behorigheterna = _behorigheterna(_kopieringen()[1])

    assert behorigheterna == {"contents": "read", "id-token": "write"}


def test_kopieringen_loggar_in_i_aws_med_sin_egen_roll() -> None:
    stegen = _kopieringen()[1]["steps"]
    (inloggningen,) = [s for s in stegen if str(s.get("uses", "")).startswith(LOGGA_IN)]

    assert inloggningen["with"]["role-to-assume"] == ROLLENS_ARN
    assert inloggningen["with"]["aws-region"] == "eu-north-1"


def test_inloggningen_i_aws_ligger_efter_exporten_och_fore_uppladdningen() -> None:
    """Annars körs npm-paketen med rollens inloggning i miljön."""
    exporten = _kopieringen()[1]["steps"].index(_exportsteget())
    inloggningen = _platsen(LOGGA_IN, "uses")

    assert exporten < inloggningen < _platsen(LADDA_UPP, "run")


def test_lastoken_finns_bara_i_steget_som_exporterar() -> None:
    steget = _exportsteget()

    assert steget["env"]["SANITY_AUTH_TOKEN"] == LAS_TOKEN
    assert _som_text(_flodet()).count("secrets.SANITY_LAS_TOKEN") == 1


def test_arbetsflodet_anvander_inga_andra_hemligheter() -> None:
    assert _hemligheterna_i(_flodet()) <= {"SANITY_LAS_TOKEN", "GITHUB_TOKEN"}


def test_kopieringen_har_inget_villkor_pa_en_variabel() -> None:
    """Saknas en variabel ska jobbet fallera, inte hoppas över utan larm."""
    jobbet = _kopieringen()[1]
    villkoren = [str(niva.get("if", "")) for niva in (jobbet, *jobbet["steps"])]

    assert [v for v in villkoren if any(varde in v for varde in VARDEN_SOM_KAN_SAKNAS)] == []


# --- Kopieringen med låtsade kommandon --------------------------------------------------------

LATSAD_NPM = "raise SystemExit(0)\n"

# Skriver upp exporten och lägger arkivet där den riktiga exporten skulle ha lagt det.
LATSAD_NPX = """
import json, os, shutil, sys
from pathlib import Path
argument = sys.argv[1:]
if "export" not in argument:
    raise SystemExit(0)
projekt = [v for f, v in zip(argument, argument[1:]) if f in ("--project", "-p")]
projekt += [a.split("=", 1)[1] for a in argument if a.startswith("--project=")]
projekt = "".join(projekt) or os.environ.get("SANITY_STUDIO_PROJEKT_ID", "")
Path({logg!r}).write_text(
    json.dumps({{"katalog": os.getcwd(), "argument": argument, "projekt": projekt}})
)
if not projekt or not os.environ.get("SANITY_AUTH_TOKEN"):
    raise SystemExit("projekt-id eller token saknas")
malet = [a for a in argument if a.endswith(".tar.gz")] or ["production.tar.gz"]
shutil.copy({arkivet!r}, malet[0])
"""

# Skriver upp anropet och sparar filen som laddas upp.
LATSAD_AWS = """
import json, shutil, sys
argument = sys.argv[1:]
flaggor = dict(a.split("=", 1) for a in argument if a.startswith("--") and "=" in a)
flaggor.update({{f: v for f, v in zip(argument, argument[1:]) if f.startswith("--")}})
with open({logg!r}, "a") as logg:
    logg.write(json.dumps({{"kommando": argument[:2], "flaggor": flaggor}}) + "\\n")
if argument[0] == "s3api" and not flaggor.get("--bucket"):
    raise SystemExit("bucketens namn saknas")
if "--body" in flaggor:
    shutil.copy(flaggor["--body"], {uppladdat!r})
"""


@dataclass(frozen=True)
class Kopiering:
    """En körning av jobbet som kopierar: om det lyckades, och anropen till npx och aws."""

    lyckades: bool
    katalog: Path

    @property
    def exporten(self) -> Data:
        anropet: Data = json.loads((self.katalog / "npx.logg").read_text(encoding="utf-8"))
        return anropet

    @property
    def anropen_till_s3(self) -> list[Data]:
        logg = self.katalog / "aws.logg"
        rader = logg.read_text(encoding="utf-8").splitlines() if logg.exists() else []
        anropen = [json.loads(rad) for rad in rader]
        return [anrop for anrop in anropen if anrop["kommando"][0].startswith("s3")]

    @property
    def uppladdat(self) -> bytes:
        return (self.katalog / "uppladdat").read_bytes()


def _latsade_kommandon(verkstad: Verkstad, katalog: Path, arkivet: Path) -> None:
    npx = LATSAD_NPX.format(logg=str(katalog / "npx.logg"), arkivet=str(arkivet))
    aws = LATSAD_AWS.format(logg=str(katalog / "aws.logg"), uppladdat=str(katalog / "uppladdat"))
    verkstad.lagg_till_kommando("npm", LATSAD_NPM)
    verkstad.lagg_till_kommando("npx", npx)
    verkstad.lagg_till_kommando("aws", aws)


def _kopiera(katalog: Path, arkivet: bytes, saknas: str = "") -> Kopiering:
    """Kör jobbet när exporten ger arkivet. Variabeln eller hemligheten `saknas` är tom."""
    fil = katalog / "exporten.tar.gz"
    fil.write_bytes(arkivet)
    verkstad = skapa_verkstad(katalog)
    (verkstad.arbetskatalog / "cms").mkdir()
    (verkstad.arbetskatalog / "scripts").symlink_to(ROT / "scripts")
    _latsade_kommandon(verkstad, katalog, fil)
    kontext = {
        "github": GITHUB,
        "vars": {**VARIABLERNA, saknas: ""},
        "secrets": {**HEMLIGHETERNA, saknas: ""},
    }
    lyckades = Jobbkorning(_flodet(), _kopieringen()[1], kontext, verkstad).kor()
    return Kopiering(lyckades, katalog)


def _arkiv(filer: dict[str, bytes]) -> bytes:
    """Ett arkiv med en katalog överst, som Sanitys export."""
    buffert = io.BytesIO()
    with tarfile.open(fileobj=buffert, mode="w:gz") as arkivet:
        for namn, innehall in filer.items():
            post = tarfile.TarInfo(f"production-export-2026-12-29t02-00-00-000z/{namn}")
            post.size = len(innehall)
            arkivet.addfile(post, io.BytesIO(innehall))
    return buffert.getvalue()


DOKUMENTEN = b'{"_id": "drafts.exempel", "_type": "dj"}\n'
# Många bilder, så att listan över filerna i arkivet är längre än en pipe rymmer (64 kB).
BILDERNA = {f"images/bild-{nummer:04}.webp": b"bild" for nummer in range(2000)}
HELT_ARKIV = _arkiv({"data.ndjson": DOKUMENTEN, "assets.json": b"{}", **BILDERNA})
STOR_BILD = {"images/stor.webp": random.Random(117).randbytes(1_000_000)}
TRASIGA_ARKIV = {
    "tom_fil": b"",
    "tomt_arkiv": _arkiv({}),
    "inte_ett_arkiv": b"<html>502 Bad Gateway</html>",
    "avhugget_efter_data_ndjson": _arkiv({"data.ndjson": DOKUMENTEN, **STOR_BILD})[:500_000],
    "utan_data_ndjson": _arkiv({"assets.json": b"{}", **STOR_BILD}),
}


@pytest.fixture(scope="module")
def kopieringen(tmp_path_factory: pytest.TempPathFactory) -> Kopiering:
    """En körning där exporten ger ett helt arkiv."""
    return _kopiera(tmp_path_factory.mktemp("kopieringen"), HELT_ARKIV)


def test_exporten_kors_i_cms_utan_att_hamta_paket(kopieringen: Kopiering) -> None:
    exporten = kopieringen.exporten

    assert Path(exporten["katalog"]).name == "cms"
    assert exporten["argument"][:2] == ["--no-install", "sanity"]


def test_exporten_galler_production_i_projektet(kopieringen: Kopiering) -> None:
    argument = kopieringen.exporten["argument"]

    assert argument[argument.index("export") + 1] == "production"
    assert kopieringen.exporten["projekt"] == VARIABLERNA["SANITY_PROJEKT_ID"]


@pytest.mark.parametrize("flagga", ["--no-assets", "--no-drafts", "--types"])
def test_exporten_har_med_allt_innehall(kopieringen: Kopiering, flagga: str) -> None:
    argument = kopieringen.exporten["argument"]

    assert [a for a in argument if a.split("=")[0] == flagga] == []


def test_ett_helt_arkiv_laddas_upp_en_gang(kopieringen: Kopiering) -> None:
    assert kopieringen.lyckades
    assert [a["kommando"] for a in kopieringen.anropen_till_s3] == [["s3api", "put-object"]]
    assert kopieringen.uppladdat == HELT_ARKIV


def test_uppladdningen_kan_inte_skriva_over_en_kopia(kopieringen: Kopiering) -> None:
    (uppladdningen,) = kopieringen.anropen_till_s3

    assert uppladdningen["flaggor"]["--if-none-match"] == "*"


def test_kopian_far_en_egen_nyckel_i_kopiornas_bucket(kopieringen: Kopiering) -> None:
    (uppladdningen,) = kopieringen.anropen_till_s3
    flaggor = uppladdningen["flaggor"]

    assert flaggor["--bucket"] == VARIABLERNA["SAKERHETSKOPIA_BUCKET"]
    assert NYCKELN.fullmatch(flaggor["--key"]), flaggor["--key"]


@pytest.mark.parametrize("arkivet", TRASIGA_ARKIV.values(), ids=TRASIGA_ARKIV.keys())
def test_ett_trasigt_arkiv_fallerar_jobbet_och_laddas_inte_upp(
    tmp_path: Path, arkivet: bytes
) -> None:
    kopieringen = _kopiera(tmp_path, arkivet)

    assert not kopieringen.lyckades
    assert kopieringen.anropen_till_s3 == []


@pytest.mark.parametrize("saknas", [*VARIABLERNA, "SANITY_LAS_TOKEN"])
def test_jobbet_fallerar_nar_en_variabel_eller_hemligheten_saknas(
    tmp_path: Path, saknas: str
) -> None:
    assert not _kopiera(tmp_path, HELT_ARKIV, saknas).lyckades


# --- Larmet -----------------------------------------------------------------------------------

DEN_OPPNA_ISSUEN = "17"

# Svarar på `gh issue list` med den öppna issuen, om det finns en, och skriver upp anropet.
LATSAD_GH = """
import json, os, sys
argument = sys.argv[1:]
with open({logg!r}, "a") as logg:
    logg.write(json.dumps(argument) + "\\n")
if not (os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")):
    raise SystemExit("token saknas")
if not os.environ.get("GH_REPO") and not {{"--repo", "-R"}} & set(argument):
    raise SystemExit("repot saknas, och ingen kod är utcheckad")
if argument[:2] == ["issue", "list"]:
    med_jq = "--jq" in argument or "-q" in argument
    print({oppen!r} if med_jq else json.dumps([{{"number": int(n)}} for n in [{oppen!r}] if n]))
"""


def _larma(katalog: Path, oppen: str) -> list[list[str]]:
    """Anropen till `gh` när larmet körs och `oppen` är numret på den öppna issuen."""
    logg = katalog / "gh.logg"
    verkstad = skapa_verkstad(katalog)
    verkstad.lagg_till_kommando("gh", LATSAD_GH.format(logg=str(logg), oppen=oppen))
    kontext = {"github": GITHUB, "secrets": HEMLIGHETERNA}
    assert Jobbkorning(_flodet(), _larmet(), kontext, verkstad).kor()
    return [json.loads(rad) for rad in logg.read_text(encoding="utf-8").splitlines()]


def _anropen(anropen: list[list[str]], kommando: str) -> list[list[str]]:
    return [anrop for anrop in anropen if anrop[:2] == ["issue", kommando]]


def _villkoret(jobbet: Data) -> str:
    """Jobbets `if` på en rad, utan `${{ }}`, som GitHub låter vara valfritt där."""
    villkoret = str(jobbet.get("if", "")).strip().removeprefix("${{").removesuffix("}}")
    return " ".join(villkoret.split())


def test_larmet_vantar_pa_kopieringen() -> None:
    behover = _larmet().get("needs", [])

    assert _kopieringen()[0] in ([behover] if isinstance(behover, str) else behover)


def test_larmet_kors_varje_gang_kopieringen_inte_har_lyckats() -> None:
    """Också när kopieringen avbryts vid tidsgränsen. `failure()` är inte sant då, och utan
    `always()` hoppas larmet över."""
    kopieringen = _kopieringen()[0]

    assert _villkoret(_larmet()) == f"always() && needs.{kopieringen}.result != 'success'"


def test_larmet_far_skriva_issues() -> None:
    assert _behorigheterna(_larmet()).get("issues") == "write"


def test_larmet_anvander_ingen_annan_hemlighet_an_github_token() -> None:
    assert _hemligheterna_i(_larmet()) <= {"GITHUB_TOKEN"}


def test_larmet_checkar_inte_ut_kod() -> None:
    stegen = _larmet()["steps"]

    assert [s for s in stegen if str(s.get("uses", "")).startswith(CHECKA_UT)] == []


def test_larmet_letar_efter_en_oppen_issue_med_etiketten(tmp_path: Path) -> None:
    (listningen,) = _anropen(_larma(tmp_path, oppen=""), "list")

    assert ETIKETTEN in listningen
    assert not {"closed", "all"} & set(listningen)


def test_larmet_oppnar_en_issue_med_etiketten_nar_ingen_ar_oppen(tmp_path: Path) -> None:
    anropen = _larma(tmp_path, oppen="")
    (nya,) = _anropen(anropen, "create")

    assert ETIKETTEN in nya
    assert KORNINGENS_ADRESS in " ".join(nya)
    assert _anropen(anropen, "comment") == []


def test_larmet_kommenterar_issuen_som_redan_ar_oppen(tmp_path: Path) -> None:
    anropen = _larma(tmp_path, oppen=DEN_OPPNA_ISSUEN)
    (kommentaren,) = _anropen(anropen, "comment")

    assert DEN_OPPNA_ISSUEN in kommentaren
    assert KORNINGENS_ADRESS in " ".join(kommentaren)
    assert _anropen(anropen, "create") == []
