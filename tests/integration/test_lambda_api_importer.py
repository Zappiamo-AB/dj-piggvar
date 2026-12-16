"""Vad API-Lambdan importerar på JSON-vägen för POST /api/prisforslag (T186, research R1).

Kall start: boto3 (med boto3.compat och s3transfer) och Jinja2 tar tid att importera men behövs
inte för att räkna ut ett prisförslag som JSON. DynamoDB-adaptrarna använder botocore direkt,
och Jinja2 importeras först när ett HTML-svar behövs.

Provet körs i en egen Python-process, eftersom pytest, moto och andra tester redan har
importerat boto3 och jinja2 i testprocessen. Processen skapar begränsningen med tabellen satt
(DynamoDB-klienten skapas utan nätverksanrop) och räknar ut ett prisförslag som JSON med
`_berakning().rakna_ut(...)` och `_som_json(...)`, utan att anropa DynamoDB.
"""

import json
import os
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

ROT = Path(__file__).resolve().parents[2]

PROCESSEN = """
import json
import sys

from djpiggvar.ingangar import lambda_api

data = json.loads(sys.argv[1])
moduler = sys.argv[2:]
begransning = lambda_api._begransning()
forslag = lambda_api._berakning().rakna_ut(lambda_api.las_prisforfragan(data))
svar = lambda_api._som_json(forslag)
print(json.dumps({
    "begransning": type(begransning).__name__,
    "summa": svar["summa_inkl_moms"],
    "importerade": [namn for namn in moduler if namn in sys.modules],
}))
"""

GILTIG = {
    "eventtyp": "privatfest",
    "datum": (date.today() + timedelta(days=60)).isoformat(),
    "starttid": "20:00",
    "timmar": 3,
    "postnummer": "582 22",
    "tillval": [],
}

ONODIGA_MODULER = ["boto3", "jinja2"]


def _miljo(tom_fil: Path) -> dict[str, str]:
    """Som i Lambdan: tabellen och regionen satta, nycklar i miljön. Inga AWS-filer läses."""
    miljo = {namn: varde for namn, varde in os.environ.items() if not namn.startswith("AWS_")}
    miljo.update(
        {
            "DJPIGGVAR_TABELL": "djpiggvar",
            "AWS_DEFAULT_REGION": "eu-north-1",
            "AWS_ACCESS_KEY_ID": "testing",
            "AWS_SECRET_ACCESS_KEY": "testing",
            "AWS_CONFIG_FILE": str(tom_fil),
            "AWS_SHARED_CREDENTIALS_FILE": str(tom_fil),
            "AWS_EC2_METADATA_DISABLED": "true",
        }
    )
    return miljo


@pytest.fixture(scope="module")
def json_vagen(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """Resultatet från processen som räknar ut ett prisförslag som JSON."""
    tom_fil = tmp_path_factory.mktemp("aws") / "tom"
    tom_fil.write_text("", encoding="utf-8")
    korning = subprocess.run(
        [sys.executable, "-c", PROCESSEN, json.dumps(GILTIG), *ONODIGA_MODULER],
        cwd=ROT,
        env=_miljo(tom_fil),
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    resultat: dict[str, Any] = json.loads(korning.stdout)
    return resultat


def test_json_vagen_raknar_ut_ett_prisforslag_med_dynamodb_begransningen(
    json_vagen: dict[str, Any],
) -> None:
    assert json_vagen["begransning"] == "DynamoDbBegransning"
    assert isinstance(json_vagen["summa"], int)


@pytest.mark.parametrize("modul", ONODIGA_MODULER)
def test_json_vagen_for_prisforslag_importerar_inte_modulen(
    json_vagen: dict[str, Any], modul: str
) -> None:
    assert modul not in json_vagen["importerade"]
