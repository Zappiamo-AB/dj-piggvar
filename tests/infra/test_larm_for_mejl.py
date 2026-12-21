"""CDK assertions för larmen kring mejlen (T311, T329, research R51 punkt 4 och 5).

T311: API-Lambdan loggar `bekraftelsetak_natt` för varje förfrågan över taket för
bekräftelser. Ett mätfilter på API-Lambdans logg ger ett larm till larmämnet vid första träffen
(contracts/mejl.md, Leverans). Gäller båda stegen, eftersom ApiStack finns i test och produktion.

T329: larm till larmämnet när SES-kontots andel studsar (`Reputation.BounceRate`) når 0,05
eller andelen klagomål (`Reputation.ComplaintRate`) når 0,001. SES-kontot är gemensamt för
regionen, så larmen ligger i DriftStack, där larmämnet skapas.
"""

from typing import Any

import pytest
from aws_cdk.assertions import Template

API_HANTERARE = "djpiggvar.ingangar.lambda_api.hantera"
HANDELSE = "bekraftelsetak_natt"
# Namnet på DriftStacks larmämne, som ApiStack når med ett ARN (test_grundstackar.py).
LARMAMNE = "djpiggvar-larm"
FORSTA_TRAFFEN = [("GreaterThanThreshold", 0), ("GreaterThanOrEqualToThreshold", 1)]
"""Ett larm vid första träffen: summan är större än 0, eller minst 1."""

STEGEN = pytest.mark.parametrize("stack", ["api", "test_api"])


def _api_lambdans_logg(mall: Template) -> dict[str, str]:
    """Referensen till loggruppen som API-Lambdan skriver till."""
    ((_, funktion),) = mall.find_resources(
        "AWS::Lambda::Function", {"Properties": {"Handler": API_HANTERARE}}
    ).items()
    return dict(funktion["Properties"]["LoggingConfig"]["LogGroup"])


def _matfiltret(mall: Template) -> dict[str, Any]:
    """Mätfiltret vars mönster fångar händelsen `bekraftelsetak_natt`."""
    filter_ = [
        resurs["Properties"]
        for resurs in mall.find_resources("AWS::Logs::MetricFilter").values()
        if HANDELSE in resurs["Properties"]["FilterPattern"]
    ]
    assert len(filter_) == 1, f"ett mätfilter på {HANDELSE}"
    return dict(filter_[0])


def _matvardet(mall: Template) -> tuple[str, str]:
    """Namnrymden och namnet på mätvärdet som mätfiltret skriver."""
    (omvandling,) = _matfiltret(mall)["MetricTransformations"]
    return omvandling["MetricNamespace"], omvandling["MetricName"]


def _larmet_for(mall: Template, namnrymd: str, matvarde: str) -> dict[str, Any]:
    """Det enda larmet på ett mätvärde."""
    larm = [
        resurs["Properties"]
        for resurs in mall.find_resources("AWS::CloudWatch::Alarm").values()
        if (resurs["Properties"].get("Namespace"), resurs["Properties"].get("MetricName"))
        == (namnrymd, matvarde)
    ]
    assert len(larm) == 1, f"ett larm på {namnrymd} {matvarde}"
    return dict(larm[0])


def _arn_text(arn: Any) -> str:
    """Ett ARN som text. CDK skriver det som en Fn::Join, där partitionen är en referens."""
    if isinstance(arn, str):
        return arn
    delar = arn["Fn::Join"][1]
    return "".join(del_ if isinstance(del_, str) else "<ref>" for del_ in delar)


def _larmamnets_ref(drift: Template) -> dict[str, str]:
    ((logiskt_id, _),) = drift.find_resources(
        "AWS::SNS::Topic", {"Properties": {"TopicName": LARMAMNE}}
    ).items()
    return {"Ref": logiskt_id}


# --- T311: taket för bekräftelser ------------------------------------------------------------


@pytest.mark.scenario("001", "us2_s15")
@STEGEN
def test_us2_s15_matfiltret_lyssnar_pa_api_lambdans_logg(
    mallar: dict[str, Template], stack: str
) -> None:
    mall = mallar[stack]
    assert _matfiltret(mall)["LogGroupName"] == _api_lambdans_logg(mall)


@pytest.mark.scenario("001", "us2_s15")
@STEGEN
def test_us2_s15_matfiltret_raknar_en_per_traff(mallar: dict[str, Template], stack: str) -> None:
    (omvandling,) = _matfiltret(mallar[stack])["MetricTransformations"]
    assert str(omvandling["MetricValue"]) == "1"


@pytest.mark.scenario("001", "us2_s15")
@STEGEN
def test_us2_s15_larmet_galler_vid_forsta_traffen(mallar: dict[str, Template], stack: str) -> None:
    mall = mallar[stack]
    larm = _larmet_for(mall, *_matvardet(mall))
    assert larm["Statistic"] == "Sum"
    assert (larm["ComparisonOperator"], larm["Threshold"]) in FORSTA_TRAFFEN


@pytest.mark.scenario("001", "us2_s15")
@STEGEN
def test_us2_s15_larmet_skickar_till_larmamnet(mallar: dict[str, Template], stack: str) -> None:
    mall = mallar[stack]
    (atgard,) = _larmet_for(mall, *_matvardet(mall))["AlarmActions"]
    assert _arn_text(atgard).endswith(f":sns:eu-north-1:111111111111:{LARMAMNE}")


# --- T329: SES-kontots rykte -----------------------------------------------------------------

RYKTET = pytest.mark.parametrize(
    ("matvarde", "troskel"),
    [("Reputation.BounceRate", 0.05), ("Reputation.ComplaintRate", 0.001)],
    ids=["studsar", "klagomal"],
)


@RYKTET
def test_t329_larm_nar_ses_andelen_nar_troskeln(
    mallar: dict[str, Template], matvarde: str, troskel: float
) -> None:
    larm = _larmet_for(mallar["drift"], "AWS/SES", matvarde)
    assert larm["ComparisonOperator"] == "GreaterThanOrEqualToThreshold"
    assert larm["Threshold"] == troskel


@RYKTET
def test_t329_ses_larmet_skickar_till_larmamnet(
    mallar: dict[str, Template], matvarde: str, troskel: float
) -> None:
    del troskel
    drift = mallar["drift"]
    larm = _larmet_for(drift, "AWS/SES", matvarde)
    assert larm["AlarmActions"] == [_larmamnets_ref(drift)]


@RYKTET
def test_t329_ses_larmen_finns_bara_i_driftstacken(
    mallar: dict[str, Template], matvarde: str, troskel: float
) -> None:
    """SES-kontot gäller hela regionen. ApiStack finns i både test och produktion."""
    del troskel
    for stack in ("api", "test_api", "site"):
        larm = mallar[stack].find_resources(
            "AWS::CloudWatch::Alarm", {"Properties": {"MetricName": matvarde}}
        )
        assert larm == {}, stack
