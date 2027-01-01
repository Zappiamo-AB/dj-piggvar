"""infra/app.py stoppar syntesen när en obligatorisk textnyckel i cdk.json saknas (T439).

Utan kontrollen blir värdet texten `None`, till exempel i DNS-posten för Googles DKIM-nyckel.
app.py körs i testets egen process med en ändrad kontext, och själva syntesen hoppas över,
eftersom en egen process och en full syntes per nyckel skulle ta för lång tid.
"""

import functools
import runpy
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import aws_cdk as cdk
import pytest

APPEN = Path(__file__).resolve().parents[2] / "infra" / "app.py"

OBLIGATORISKA = [
    "lambda_paket",
    "ses_doman",
    "zon_id",
    "ny_doman",
    "test_doman",
    "github_oidc_repo",
    "larm_epost",
    "google_dkim",
    "dmarc_rapporter",
]
VALFRIA = ["google_verifiering", "certifikat_arn", "test_certifikat_arn"]

Kontext = dict[str, Any]
KorAppen = Callable[[Kontext], Mock]


@pytest.fixture
def kor_appen(monkeypatch: pytest.MonkeyPatch) -> KorAppen:
    """Kör app.py med en viss kontext. Svaret säger om appen kom fram till syntesen."""

    def kor(kontext: Kontext) -> Mock:
        syntesen = Mock()
        monkeypatch.setattr(cdk.App, "synth", syntesen)
        monkeypatch.setattr(cdk, "App", functools.partial(cdk.App, context=kontext))
        runpy.run_path(str(APPEN))
        return syntesen

    return kor


@pytest.mark.parametrize("nyckel", OBLIGATORISKA)
def test_syntesen_stoppas_nar_en_obligatorisk_nyckel_saknas(
    nyckel: str, kontext: Kontext, kor_appen: KorAppen
) -> None:
    del kontext[nyckel]
    with pytest.raises(ValueError, match=rf"\b{nyckel}\b"):
        kor_appen(kontext)


@pytest.mark.parametrize("nyckel", OBLIGATORISKA)
def test_syntesen_stoppas_nar_en_obligatorisk_nyckel_ar_tom(
    nyckel: str, kontext: Kontext, kor_appen: KorAppen
) -> None:
    kontext[nyckel] = ""
    with pytest.raises(ValueError, match=rf"\b{nyckel}\b"):
        kor_appen(kontext)


@pytest.mark.parametrize("nyckel", VALFRIA)
def test_en_valfri_nyckel_far_saknas(nyckel: str, kontext: Kontext, kor_appen: KorAppen) -> None:
    del kontext[nyckel]
    kor_appen(kontext).assert_called_once()
