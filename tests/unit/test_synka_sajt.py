"""`scripts/synka_sajt.sh` laddar upp CSS och JavaScript med `Cache-Control: no-cache` (T260,
research R54 punkt 4), så att besökaren får ny CSS och nytt JavaScript direkt efter en
driftsättning. HTML-sidorna laddas också upp med `no-cache` (huvudagentens beslut efter
förgranskningen av #182), så att en sida som webbläsaren har sparat inte visas efter en
driftsättning. Typsnitt och bilder laddas upp som förut.

Skriptet körs med en låtsad `aws` först i PATH, som skriver ner varje anrop. Testet tolkar
anropen till `aws s3 sync` och `aws s3 cp` med deras `--exclude` och `--include` och avgör
vilka anrop som laddar upp varje fil. Varje anrop som laddar upp en CSS- eller JS-fil ska sätta
`no-cache`, eftersom `aws s3 sync` hoppar över en fil som redan har laddats upp i ett tidigare
anrop i samma körning.
"""

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
SKRIPTET = ROT / "scripts" / "synka_sajt.sh"
STACKEN = "DjPiggvarTestSite"
FILERNA = [
    "index.html",
    "brollop/index.html",
    "404.html",
    "bokningsvillkor.json",
    "sitemap.xml",
    "css/bundle.css",
    "css/tokens.css",
    "js/raknare.js",
    "js/forfragan/steg.js",
    "fonts/ibm-plex-sans-latin-400-normal.woff2",
]
CSS_OCH_JS = [fil for fil in FILERNA if fil.endswith((".css", ".js"))]
HTML_SIDORNA = [fil for fil in FILERNA if fil.endswith(".html")]
ANDRA_FILER = [fil for fil in FILERNA if fil not in CSS_OCH_JS]
FLAGGOR_UTAN_VARDE = {
    "--delete",
    "--recursive",
    "--quiet",
    "--only-show-errors",
    "--no-progress",
    "--dryrun",
    "--size-only",
    "--exact-timestamps",
    "--follow-symlinks",
    "--no-follow-symlinks",
}
LATSAD_AWS = """#!{python}
import json, os, sys
with open(os.environ["AWS_LOGG"], "a", encoding="utf-8") as logg:
    logg.write(json.dumps(sys.argv[1:]) + "\\n")
if sys.argv[1:3] == ["cloudfront", "create-invalidation"]:
    print("I2EXEMPEL")
"""


@dataclass(frozen=True)
class Uppladdning:
    """Ett anrop till `aws s3 sync` eller `aws s3 cp`: källan, filtren i ordning och
    `--cache-control`."""

    kalla: Path
    filter: tuple[tuple[str, str], ...]
    cache_control: str | None

    def laddar_upp(self, fil: Path) -> bool:
        if self.kalla.is_file():
            return self.kalla == fil
        return fil.is_relative_to(self.kalla) and self._med(fil.relative_to(self.kalla).as_posix())

    def _med(self, relativ: str) -> bool:
        """Det sista filtret som matchar avgör, och utan filter är filen med (aws s3)."""
        med = True
        for sort, monster in self.filter:
            if fnmatch(relativ, monster):
                med = sort == "--include"
        return med


def _flaggor_och_argument(argument: list[str]) -> tuple[list[tuple[str, str]], list[str]]:
    """Flaggorna med sina värden, i ordning, och argumenten som inte är flaggor."""
    flaggor: list[tuple[str, str]] = []
    positionella: list[str] = []
    kvar = list(argument)
    while kvar:
        forsta = kvar.pop(0)
        if not forsta.startswith("--"):
            positionella.append(forsta)
        elif "=" in forsta:
            flaggor.append((forsta.split("=", 1)[0], forsta.split("=", 1)[1]))
        else:
            flaggor.append((forsta, "" if forsta in FLAGGOR_UTAN_VARDE else kvar.pop(0)))
    return flaggor, positionella


def _uppladdning(anrop: list[str], katalog: Path) -> Uppladdning:
    flaggor, positionella = _flaggor_och_argument(anrop[2:])
    kalla = next(arg for arg in positionella if not arg.startswith("s3://"))
    return Uppladdning(
        kalla=(katalog / kalla).resolve(),
        filter=tuple((f, v) for f, v in flaggor if f in {"--exclude", "--include"}),
        cache_control=dict(flaggor).get("--cache-control"),
    )


def _ar_uppladdning(anrop: list[str]) -> bool:
    return anrop[:2] in (["s3", "sync"], ["s3", "cp"])


@dataclass(frozen=True)
class Korning:
    katalog: Path
    anrop: list[list[str]]

    def uppladdningar(self, fil: str) -> list[Uppladdning]:
        sokvag = (self.katalog / "dist" / fil).resolve()
        alla = [_uppladdning(a, self.katalog) for a in self.anrop if _ar_uppladdning(a)]
        return [uppladdning for uppladdning in alla if uppladdning.laddar_upp(sokvag)]


def _skapa_dist(katalog: Path) -> None:
    for fil in FILERNA:
        sokvag = katalog / "dist" / fil
        sokvag.parent.mkdir(parents=True, exist_ok=True)
        sokvag.write_text(f"innehållet i {fil}\n", encoding="utf-8")


def _skapa_latsad_aws(katalog: Path) -> Path:
    bin_ = katalog / "bin"
    bin_.mkdir()
    aws = bin_ / "aws"
    aws.write_text(LATSAD_AWS.format(python=sys.executable), encoding="utf-8")
    aws.chmod(0o755)
    return bin_


def _skriv_utdata(katalog: Path) -> Path:
    """Utdatafilen från `cdk deploy` med stackens bucket och distribution."""
    utdata = katalog / "cdk-test.json"
    varden = {"SajtBucketNamn": "exempel-bucket", "DistributionId": "EEXEMPEL"}
    utdata.write_text(json.dumps({STACKEN: varden}), encoding="utf-8")
    return utdata


@pytest.fixture(scope="module")
def korning(tmp_path_factory: pytest.TempPathFactory) -> Korning:
    """Kör skriptet en gång i en katalog med en liten dist/ och returnerar anropen till aws."""
    katalog = tmp_path_factory.mktemp("synka")
    _skapa_dist(katalog)
    bin_ = _skapa_latsad_aws(katalog)
    logg = katalog / "aws.logg"
    miljo = {**os.environ, "PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}", "AWS_LOGG": str(logg)}
    utdata = _skriv_utdata(katalog)
    subprocess.run(
        ["bash", str(SKRIPTET), str(utdata), STACKEN], cwd=katalog, env=miljo, check=True
    )
    rader = logg.read_text(encoding="utf-8").splitlines()
    return Korning(katalog, [json.loads(rad) for rad in rader])


@pytest.mark.parametrize("fil", CSS_OCH_JS)
def test_css_och_javascript_laddas_upp_med_cache_control_no_cache(
    fil: str, korning: Korning
) -> None:
    uppladdningar = korning.uppladdningar(fil)

    assert uppladdningar, f"{fil} laddas inte upp"
    assert [u.cache_control for u in uppladdningar] == ["no-cache"] * len(uppladdningar)


@pytest.mark.parametrize("fil", HTML_SIDORNA)
def test_html_sidorna_laddas_upp_med_cache_control_no_cache(fil: str, korning: Korning) -> None:
    uppladdningar = korning.uppladdningar(fil)

    assert uppladdningar, f"{fil} laddas inte upp"
    assert [u.cache_control for u in uppladdningar] == ["no-cache"] * len(uppladdningar)


@pytest.mark.parametrize("fil", ANDRA_FILER)
def test_de_andra_filerna_laddas_upp(fil: str, korning: Korning) -> None:
    assert korning.uppladdningar(fil) != []


def test_distributionen_invalideras_som_forut(korning: Korning) -> None:
    invalideringar = [a for a in korning.anrop if a[:2] == ["cloudfront", "create-invalidation"]]

    assert [a for a in invalideringar if "/*" in a] != []
