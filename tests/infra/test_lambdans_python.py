"""API-Lambdans körmiljö och paketeringen använder samma Python-version (T186).

`scripts/paketera_lambda.sh` hämtar beroendena (`--python-version`) och förkompilerar `.pyc`
(`--python`) för en viss Python-version, och `infra/stackar/api_stack.py` väljer Lambdans körmiljö.
Följs de inte åt hoppar Python tyst över `.pyc`-filerna och kompilerar om allt vid varje kall
start, eftersom `/var/task` är skrivskyddad. Testet fångar ett byte på vilket ställe som helst.
"""

import re
from pathlib import Path

import pytest
from aws_cdk.assertions import Template

PAKETERINGSSKRIPT = Path(__file__).resolve().parents[2] / "scripts" / "paketera_lambda.sh"
API_LAMBDANS_HANDLER = "djpiggvar.ingangar.lambda_api.hantera"


def _skriptets_kommandorader() -> str:
    """Paketeringsskriptet utan kommentarerna, som också nämner versionen."""
    rader = PAKETERINGSSKRIPT.read_text().splitlines()
    return "\n".join(rad for rad in rader if not rad.lstrip().startswith("#"))


def _skriptets_python_version(flagga: str) -> str:
    """Versionen efter flaggan i paketeringsskriptet, till exempel "3.13" efter `--python`."""
    traff = re.search(rf"{flagga} (\d+\.\d+)\b", _skriptets_kommandorader())
    assert traff, f"{flagga} med en version saknas i {PAKETERINGSSKRIPT.name}"
    return traff.group(1)


def _api_lambdans_korningsmiljo(api: Template) -> str:
    """API-Lambdans `Runtime` i mallen, till exempel "python3.13"."""
    funktioner = api.find_resources(
        "AWS::Lambda::Function", {"Properties": {"Handler": API_LAMBDANS_HANDLER}}
    )
    (funktion,) = funktioner.values()
    return str(funktion["Properties"]["Runtime"])


@pytest.mark.parametrize("flagga", ["--python-version", "--python"])
def test_api_lambdans_korningsmiljo_ar_samma_python_som_paketeringen(
    mallar: dict[str, Template], flagga: str
) -> None:
    version = _skriptets_python_version(flagga)
    assert _api_lambdans_korningsmiljo(mallar["api"]) == f"python{version}"
