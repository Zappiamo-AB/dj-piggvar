"""Låtsade kommandon för en driftsättning i en verkstad (T382, T409, research R61).

`driftsattningskorning.py` lägger dem först i `PATH` och i arbetskatalogens `scripts/`, så att
jobben i `deploy.yml` och `publicera.yml` kan köras utan nät. Varje anrop skrivs till
`handelser.ndjson` i runnerns katalog, och `plan.json` där säger vad som ska hända:

- `kallan`: källan som `scripts/bygg_med_reserv.sh` lämnar,
- `reservens_bucket`: bucketens namn i utdata från DjPiggvarDrift, eller tomt när den saknas,
- `reserven_finns`: om bucketen har en sparad reserv,
- `fallerar`: en lista av texter per kommando som ska fallera, där alla texterna ska finnas.

Kommandona fallerar som de riktiga: `aws` och `cdk deploy` utan inloggning, `cdk deploy` utan
Lambda-paketet, och S3 med fel bucket eller en fil som saknas.
"""

import json
import os
import subprocess
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import jmespath
import latsad_s3

DRIFTSTACKEN = "DjPiggvarDrift"
SVARET = Path("build") / "sanity-svaret.json"
LAMBDAPAKETET = Path("build") / "lambda.zip"
INLOGGAD = "inloggad"
HANDELSERNA = "handelser.ndjson"
PLANEN = "plan.json"
SAJTENS_UTDATA = {
    "SajtBucketNamn": "exempel-sajt",
    "DistributionId": "EEXEMPEL",
    "DistributionDoman": "exempel.cloudfront.net",
}

INGANGEN_FOR_OMDIRIGERINGARNA = "djpiggvar.ingangar.omdirigeringar"

LYCKAT = 0
FEL = 1


@dataclass(frozen=True)
class Kommando:
    """Ett anrop till ett låtsat kommando."""

    namn: str
    argument: list[str]
    runner: Path
    plan: Mapping[str, Any]

    def text(self) -> str:
        return " ".join([self.namn, *self.argument])

    def flaggan(self, namn: str) -> str:
        """Värdet efter flaggan, eller tomt."""
        if namn not in self.argument:
            return ""
        return self.argument[self.argument.index(namn) + 1]

    def inloggad(self) -> bool:
        return (self.runner / INLOGGAD).exists()

    def ska_fallera(self) -> bool:
        return any(all(del_ in self.text() for del_ in delar) for delar in self.plan["fallerar"])


def _skriv(fil: Path, text: str) -> None:
    fil.parent.mkdir(parents=True, exist_ok=True)
    fil.write_text(text, encoding="utf-8")


# --- aws ----------------------------------------------------------------------------------------


def _stackens_utdata(kommando: Kommando) -> dict[str, str]:
    if kommando.flaggan("--stack-name") != DRIFTSTACKEN:
        return SAJTENS_UTDATA
    bucket = kommando.plan["reservens_bucket"]
    return {"InnehallsreservBucketNamn": bucket} if bucket else {"LarmArn": "exempel"}


def _describe_stacks(kommando: Kommando) -> int:
    """Svaret från CloudFormation, med `--query` och `--output` som i AWS CLI."""
    utdata = [{"OutputKey": k, "OutputValue": v} for k, v in _stackens_utdata(kommando).items()]
    svaret: Any = {"Stacks": [{"Outputs": utdata}]}
    if kommando.flaggan("--query"):
        svaret = jmespath.search(kommando.flaggan("--query"), svaret)
    print(_som_utskrift(svaret, kommando.flaggan("--output")))
    return LYCKAT


def _utplattat(svaret: Any) -> list[Any]:
    """Värdena i nästlade listor, som AWS CLI skriver dem med `--output text`."""
    if not isinstance(svaret, list):
        return [svaret]
    return [varde for del_ in svaret for varde in _utplattat(del_)]


def _som_utskrift(svaret: Any, form: str) -> str:
    if form != "text":
        return json.dumps(svaret)
    return "\t".join(str(varde) for varde in _utplattat(svaret))


def _sokvagarna(argument: list[str]) -> list[str]:
    """Källan och målet i `aws s3 cp`."""
    return [arg for arg in argument if "/" in arg and not arg.startswith("--")]


def ar_uppladdning(argument: list[str]) -> bool:
    """Om `aws` skriver till S3: `s3api put-object`, eller `s3 cp` från en lokal fil."""
    if "put-object" in argument:
        return True
    return argument[:2] == ["s3", "cp"] and not _sokvagarna(argument)[0].startswith("s3://")


def _hamtningens_mal(argument: list[str]) -> Path:
    """Filen som en hämtning skriver: sist i både `s3 cp` och `s3api get-object`."""
    return Path(_sokvagarna(argument)[-1])


def _ladda_upp(kommando: Kommando) -> int:
    return LYCKAT if SVARET.is_file() else FEL


def _hamta(kommando: Kommando) -> int:
    if not kommando.plan["reserven_finns"]:
        return FEL
    _skriv(_hamtningens_mal(kommando.argument), "{}")
    return LYCKAT


def _s3(kommando: Kommando) -> int:
    """Sajtens bucket, som är tom före driftsättningen, eller innehållsreservens."""
    if SAJTENS_UTDATA["SajtBucketNamn"] in kommando.text():
        return latsad_s3.kor(kommando.runner / "sajtens-bucket", kommando.argument)
    return _reservens_s3(kommando)


def _reservens_s3(kommando: Kommando) -> int:
    bucket = kommando.plan["reservens_bucket"]
    if not bucket or bucket not in kommando.text():
        return FEL
    if ar_uppladdning(kommando.argument):
        return _ladda_upp(kommando)
    return _hamta(kommando)


def _aws(kommando: Kommando) -> int:
    if not kommando.inloggad():
        return FEL
    if "describe-stacks" in kommando.argument:
        return _describe_stacks(kommando)
    if kommando.argument[0] in ("s3", "s3api"):
        return _s3(kommando)
    return latsad_s3.kor(kommando.runner / "sajtens-bucket", kommando.argument)


# --- npx, uv och skripten -----------------------------------------------------------------------


def _npx(kommando: Kommando) -> int:
    """`cdk deploy` skriver stackarnas utdata. Andra paket gör inget."""
    if "deploy" not in kommando.argument:
        return LYCKAT
    if not kommando.inloggad() or not (Path("..") / LAMBDAPAKETET).is_file():
        return FEL
    stackarna = [arg for arg in kommando.argument if arg.startswith("DjPiggvar")]
    utdata = dict.fromkeys(stackarna, SAJTENS_UTDATA)
    _skriv(Path(kommando.flaggan("--outputs-file")), json.dumps(utdata))
    return LYCKAT


def _skapa_sajten() -> None:
    _skriv(Path("dist") / "dj" / "stig" / "index.html", "<html></html>")
    _skriv(Path("dist") / "sitemap.xml", "<urlset/>")


def _uv(kommando: Kommando) -> int:
    if "djpiggvar.ingangar.bygg" in kommando.argument:
        _skapa_sajten()
        _skriv(SVARET, "{}")
    if INGANGEN_FOR_OMDIRIGERINGARNA in kommando.argument:
        return _rakna_ut_omdirigeringarna(kommando)
    return LYCKAT


def _rakna_ut_omdirigeringarna(kommando: Kommando) -> int:
    """Den riktiga ingången, eftersom den inte behöver nätet."""
    borjan = kommando.argument.index(INGANGEN_FOR_OMDIRIGERINGARNA)
    svaret = subprocess.run([sys.executable, "-m", *kommando.argument[borjan:]], check=False)
    return svaret.returncode


def _bygg_med_reserv(kommando: Kommando) -> int:
    """Lämnar källan som skriptet gör. Bara ett bygge från Sanity lämnar nya svar."""
    kallan = kommando.plan["kallan"]
    _skapa_sajten()
    if kallan == "sanity":
        _skriv(SVARET, "{}")
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as utdata:
        utdata.write(f"kallan={kallan}\n")
    return LYCKAT


def _paketera(_: Kommando) -> int:
    _skriv(LAMBDAPAKETET, "")
    return LYCKAT


HANTERARNA: Mapping[str, Callable[[Kommando], int]] = {
    "aws": _aws,
    "npx": _npx,
    "uv": _uv,
    "bygg_med_reserv.sh": _bygg_med_reserv,
    "paketera_lambda.sh": _paketera,
}


def _logga(kommando: Kommando) -> None:
    """Anropet, med det som testerna läser ur miljön och om reservens fil finns."""
    handelsen = {
        "namn": kommando.namn,
        "argument": kommando.argument,
        "projekt_id": os.environ.get("SANITY_PROJEKT_ID", ""),
        "mottagare": os.environ.get("PUBLICERING_MOTTAGARE", ""),
        "filen_finns": bool(kommando.argument) and Path(kommando.argument[0]).is_file(),
    }
    with (kommando.runner / HANDELSERNA).open("a", encoding="utf-8") as logg:
        logg.write(json.dumps(handelsen) + "\n")


def kor(namn: str) -> int:
    """Kör det låtsade kommandot med argumenten i `sys.argv` och ger utgångskoden."""
    katalog = Path(os.environ["RUNNER_TEMP"])
    plan = json.loads((katalog / PLANEN).read_text(encoding="utf-8"))
    kommando = Kommando(namn, sys.argv[1:], katalog, plan)
    _logga(kommando)
    if kommando.ska_fallera():
        return FEL
    return HANTERARNA.get(namn, lambda _: LYCKAT)(kommando)
