"""Bara `boka@djpiggvar.se` får skicka mejl, via identiteten för djpiggvar.se (US6-5, T429).

Adressen och domänerna står ordagrant här, som i specen och research R62 punkt 4 och 5. De andra
testerna jämför med config/foretag.toml och infra/cdk.json och märker därför inte om värdena där
är fel. Mallarna är de som infra/app.py själv syntetiserar.
"""

import json
from typing import Any

import pytest

Mallar = dict[str, dict[str, Any]]

ADRESSEN = "boka@djpiggvar.se"
DOMANEN = "djpiggvar.se"
GAMLA_DOMANEN = "zappiamo.se"
STACKAR_SOM_MEJLAR = ["DjPiggvarApi", "DjPiggvarTestApi", "DjPiggvarDrift"]
"""Mejl-Lambdan i produktionen och i teststeget, och driftsättningsrollen."""


def _egenskaperna(mall: dict[str, Any], typ: str) -> list[dict[str, Any]]:
    """Egenskaperna för varje resurs av en typ i mallen."""
    return [r["Properties"] for r in mall["Resources"].values() if r["Type"] == typ]


def _ses_satsen(mall: dict[str, Any]) -> dict[str, Any]:
    """Den enda satsen i stackens policyer som ger rätt att skicka mejl."""
    satser: list[dict[str, Any]] = [
        sats
        for policy in _egenskaperna(mall, "AWS::IAM::Policy")
        for sats in policy["PolicyDocument"]["Statement"]
        if "ses:" in json.dumps(sats["Action"])
    ]
    assert len(satser) == 1, f"väntade en SES-sats i stacken, fick {satser}"
    return satser[0]


@pytest.mark.scenario("001", "us6_s5")
@pytest.mark.parametrize("stack", STACKAR_SOM_MEJLAR)
def test_us6_s5_stacken_far_bara_skicka_fran_boka(mallar_fran_appen: Mallar, stack: str) -> None:
    villkor = _ses_satsen(mallar_fran_appen[stack])["Condition"]

    assert villkor["StringEquals"] == {"ses:FromAddress": ADRESSEN}


@pytest.mark.scenario("001", "us6_s5")
@pytest.mark.parametrize("stack", STACKAR_SOM_MEJLAR)
def test_us6_s5_stacken_far_bara_skicka_via_identiteten_for_djpiggvar_se(
    mallar_fran_appen: Mallar, stack: str
) -> None:
    resursen = _ses_satsen(mallar_fran_appen[stack])["Resource"]

    # CDK skriver ARN:et som en Fn::Join, och identiteten står i den sista delen.
    assert resursen["Fn::Join"][1][-1].endswith(f":identity/{DOMANEN}")


@pytest.mark.parametrize(
    ("stack", "doman"), [("DjPiggvarDrift", GAMLA_DOMANEN), ("DjPiggvarDoman", DOMANEN)]
)
def test_t430_identiteten_ligger_kvar_i_sin_stack(
    mallar_fran_appen: Mallar, stack: str, doman: str
) -> None:
    """En ändrad domän ersätter identiteten, och djpiggvar.se finns redan i DjPiggvarDoman."""
    identiteter = _egenskaperna(mallar_fran_appen[stack], "AWS::SES::EmailIdentity")

    assert [identitet["EmailIdentity"] for identitet in identiteter] == [doman]
