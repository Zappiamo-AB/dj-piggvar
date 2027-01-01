"""En låtsad `aws` med certifikat i ACM, för testerna av `scripts/skapa_certifikat.sh` (T451).

Certifikaten ligger i en fil. `list-certificates`, `describe-certificate` och
`request-certificate` svarar med samma fält som ACM, och `--query` och `--output text` fungerar som
i AWS CLI, så att skriptet självt väljer hur det frågar. Andra kommandon fallerar.
"""

import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import jmespath

OKANT_KOMMANDO = 252


@dataclass(frozen=True)
class Certifikat:
    """Ett certifikat. Det första namnet är huvudnamnet, och `token` följde med begäran."""

    arn: str
    namnen: list[str]
    status: str = "ISSUED"
    token: str = ""

    def i_listan(self) -> dict[str, Any]:
        return {
            "CertificateArn": self.arn,
            "DomainName": self.namnen[0],
            "SubjectAlternativeNameSummaries": self.namnen,
            "HasAdditionalSubjectAlternativeNames": False,
            "Status": self.status,
        }

    def beskrivet(self) -> dict[str, Any]:
        return {
            "CertificateArn": self.arn,
            "DomainName": self.namnen[0],
            "SubjectAlternativeNames": self.namnen,
            "Status": self.status,
            "DomainValidationOptions": [_valideringen(namn) for namn in self.namnen],
        }


def _valideringen(namn: str) -> dict[str, Any]:
    posten = {"Name": f"_validering.{namn}.", "Type": "CNAME", "Value": "_varde.exempel."}
    return {"DomainName": namn, "ValidationStatus": "SUCCESS", "ResourceRecord": posten}


def las(fil: Path) -> list[Certifikat]:
    return [Certifikat(**data) for data in json.loads(fil.read_text(encoding="utf-8"))]


def spara(fil: Path, certifikaten: list[Certifikat]) -> None:
    fil.write_text(json.dumps([asdict(c) for c in certifikaten]), encoding="utf-8")


def _flaggorna(argument: list[str]) -> dict[str, list[str]]:
    """Värdena efter varje flagga. En flagga kan ha flera, som `--subject-alternative-names`."""
    flaggorna: dict[str, list[str]] = {}
    namn = ""
    for del_ in argument:
        if del_.startswith("--"):
            namn = del_
            flaggorna[namn] = []
        else:
            flaggorna[namn].append(del_)
    return flaggorna


def _lista(fil: Path, flaggorna: dict[str, list[str]]) -> dict[str, Any]:
    statusar = flaggorna.get("--certificate-statuses", [])
    med = [c for c in las(fil) if not statusar or c.status in statusar]
    return {"CertificateSummaryList": [certifikat.i_listan() for certifikat in med]}


def _beskriv(fil: Path, flaggorna: dict[str, list[str]]) -> dict[str, Any]:
    (arn,) = flaggorna["--certificate-arn"]
    (certifikatet,) = [c for c in las(fil) if c.arn == arn]
    return {"Certificate": certifikatet.beskrivet()}


def _begar(fil: Path, flaggorna: dict[str, list[str]]) -> dict[str, Any]:
    """Huvudnamnet räknas in bland namnen, också när det inte står bland de alternativa."""
    alla = [*flaggorna["--domain-name"], *flaggorna.get("--subject-alternative-names", [])]
    finns = las(fil)
    nytt = Certifikat(
        arn=f"arn:begart-{len(finns)}",
        namnen=list(dict.fromkeys(alla)),
        status="PENDING_VALIDATION",
        token="".join(flaggorna.get("--idempotency-token", [])),
    )
    spara(fil, [*finns, nytt])
    return {"CertificateArn": nytt.arn}


def _som_text(svaret: Any) -> str:
    """Som `--output text`: en rad med tabbar för en enkel lista och en rad per del annars."""
    if isinstance(svaret, dict):
        return "\t".join(_som_text(svaret[namn]) for namn in sorted(svaret))
    if not isinstance(svaret, list):
        return str(svaret)
    enkel = all(not isinstance(del_, list | dict) for del_ in svaret)
    return ("\t" if enkel else "\n").join(_som_text(del_) for del_ in svaret)


HANTERARNA = {
    "list-certificates": _lista,
    "describe-certificate": _beskriv,
    "request-certificate": _begar,
}


def kor(fil: Path, argument: list[str]) -> int:
    """Kör `aws` med argumenten mot certifikaten i filen och ger utgångskoden."""
    tjansten, kommandot, *resten = argument
    if tjansten != "acm" or kommandot not in HANTERARNA:
        print(f"den låtsade aws kan inte {' '.join(argument)}", file=sys.stderr)
        return OKANT_KOMMANDO
    flaggorna = _flaggorna(resten)
    svaret: Any = HANTERARNA[kommandot](fil, flaggorna)
    if "--query" in flaggorna:
        svaret = jmespath.search(flaggorna["--query"][0], svaret)
    som_text = flaggorna.get("--output") == ["text"]
    print(_som_text(svaret) if som_text else json.dumps(svaret))
    return 0
