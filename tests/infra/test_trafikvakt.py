"""CDK assertions för trafikvakten i DriftStack (T456, US7, research R63 *Så fungerar vakten*).

EventBridge startar vakten var femte minut. Den skriver `AnropPerTimme` och `BytesPerTimme` i
namnrymden `DjPiggvar/Trafik`, och larmen på dem mejlar ägaren via larmämnet. Nivåerna står här
som i US7-5: 10 000 anrop och 2 GB, där 1 GB är 10⁹ byte. Vakten är den enda som får ändra
distributionerna, och bara produktionens och testmiljöns (data-model §6).

Testerna läser mallarna som infra/app.py själv syntetiserar (`mallar_fran_appen`). De prövar
därför att vakten finns i det som driftsätts, oavsett hur DriftStack får Lambda-paketet.
"""

import fnmatch
import json
import operator
from typing import Any

import pytest
from aws_cdk.assertions import Template

DRIFTSTACKEN = "DjPiggvarDrift"
SAJTSTACKARNA = ["DjPiggvarSite", "DjPiggvarTestSite"]
HANTERARE = "djpiggvar.ingangar.lambda_trafikvakt.hantera"
LARMAMNE = "djpiggvar-larm"
NAMNRYMD = "DjPiggvar/Trafik"
ANDRA_DISTRIBUTIONEN = "cloudfront:UpdateDistribution"
TRETTIO_MINUTER = 30 * 60

JAMFORELSERNA = {
    "GreaterThanOrEqualToThreshold": operator.ge,
    "GreaterThanThreshold": operator.gt,
    "LessThanOrEqualToThreshold": operator.le,
    "LessThanThreshold": operator.lt,
}

Mallar = dict[str, dict[str, Any]]

NIVAERNA = pytest.mark.parametrize(
    ("matvarde", "niva"),
    [("AnropPerTimme", 10_000), ("BytesPerTimme", 2_000_000_000)],
    ids=["anrop", "data"],
)


@pytest.fixture
def drift(mallar_fran_appen: Mallar) -> Template:
    """Driftstacken som infra/app.py syntetiserar den."""
    return Template.from_json(mallar_fran_appen[DRIFTSTACKEN])


def _som_lista(varde: Any) -> list[Any]:
    """CDK skriver ett ensamt värde utan lista."""
    return varde if isinstance(varde, list) else [varde]


def _som_text(varde: Any) -> str:
    """Värdet som text, där en import från en annan stack skrivs som exportens namn."""
    if isinstance(varde, str):
        return varde
    if "Fn::Join" in varde:
        avgransare, delar = varde["Fn::Join"]
        return str(avgransare).join(_som_text(del_) for del_ in delar)
    if "Fn::ImportValue" in varde:
        return str(varde["Fn::ImportValue"])
    return json.dumps(varde)


# --- Funktionen och schemat -------------------------------------------------------------


def _vakterna(mall: Template) -> dict[str, Any]:
    return dict(
        mall.find_resources("AWS::Lambda::Function", {"Properties": {"Handler": HANTERARE}})
    )


def _vakten(drift: Template) -> tuple[str, dict[str, Any]]:
    """Vaktens logiska id och egenskaper."""
    vakterna = _vakterna(drift)
    assert len(vakterna) == 1, f"väntade en funktion med {HANTERARE}, fick {len(vakterna)}"
    ((logiskt_id, resurs),) = vakterna.items()
    return logiskt_id, resurs["Properties"]


def _vaktens_miljo(drift: Template) -> dict[str, Any]:
    _, egenskaper = _vakten(drift)
    return dict(egenskaper["Environment"]["Variables"])


def _larmamnets_ref(drift: Template) -> dict[str, str]:
    (logiskt_id,) = drift.find_resources("AWS::SNS::Topic", {"Properties": {"TopicName": LARMAMNE}})
    return {"Ref": logiskt_id}


def _ar_sajtens_distribution(export: str, sajtstack: str) -> bool:
    return export.startswith(f"{sajtstack}:") and "Distribution" in export


def _ar_bada_sajternas_distributioner(exporterna: list[str]) -> bool:
    """Exakt två exporter: produktionens distribution och testmiljöns."""
    return len(exporterna) == len(SAJTSTACKARNA) and all(
        any(_ar_sajtens_distribution(export, sajtstack) for export in exporterna)
        for sajtstack in SAJTSTACKARNA
    )


def test_trafikvakten_finns_bara_i_driftstacken(mallar_fran_appen: Mallar) -> None:
    """Vakten räknar produktionen och testmiljön ihop, så det finns en och inte en per steg."""
    stackar = [
        stack for stack, mall in mallar_fran_appen.items() if _vakterna(Template.from_json(mall))
    ]

    assert stackar == [DRIFTSTACKEN]


def test_trafikvakten_ar_python_313_pa_arm64(drift: Template) -> None:
    _, egenskaper = _vakten(drift)

    assert egenskaper["Runtime"] == "python3.13"
    assert egenskaper["Architectures"] == ["arm64"]


def test_schemat_startar_trafikvakten_var_femte_minut(drift: Template) -> None:
    logiskt_id, _ = _vakten(drift)
    (schema,) = drift.find_resources("AWS::Events::Rule").values()
    (mal,) = schema["Properties"]["Targets"]

    assert schema["Properties"]["ScheduleExpression"] == "rate(5 minutes)"
    assert schema["Properties"].get("State", "ENABLED") == "ENABLED"
    assert mal["Arn"] == {"Fn::GetAtt": [logiskt_id, "Arn"]}


def test_trafikvakten_far_bada_distributionernas_id_med_komma_emellan(drift: Template) -> None:
    exporterna = _som_text(_vaktens_miljo(drift)["DJPIGGVAR_DISTRIBUTIONER"]).split(",")

    assert _ar_bada_sajternas_distributioner(exporterna), exporterna


def test_trafikvakten_far_larmamnets_arn(drift: Template) -> None:
    assert _vaktens_miljo(drift)["DJPIGGVAR_LARMAMNE"] == _larmamnets_ref(drift)


# --- Larmen på nivåerna (US7-5) ---------------------------------------------------------


def _trafiklarmen(drift: Template) -> list[dict[str, Any]]:
    larmen = drift.find_resources("AWS::CloudWatch::Alarm", {"Properties": {"Namespace": NAMNRYMD}})
    return [larm["Properties"] for larm in larmen.values()]


def _larmar_nar_vardet_saknas(larm: dict[str, Any]) -> bool:
    return bool(larm.get("TreatMissingData") == "breaching")


def _nivalarmet(drift: Template, matvarde: str) -> dict[str, Any]:
    larmen = [
        larm
        for larm in _trafiklarmen(drift)
        if larm["MetricName"] == matvarde and not _larmar_nar_vardet_saknas(larm)
    ]
    assert len(larmen) == 1, f"väntade ett larm på nivån för {matvarde}, fick {len(larmen)}"
    return larmen[0]


@pytest.mark.scenario("001", "us7_s5")
@NIVAERNA
def test_us7_s5_larmet_gar_nar_trafiken_nar_nivan(
    drift: Template, matvarde: str, niva: int
) -> None:
    larm = _nivalarmet(drift, matvarde)

    assert larm["ComparisonOperator"] == "GreaterThanOrEqualToThreshold"
    assert larm["Threshold"] == niva


@pytest.mark.scenario("001", "us7_s5")
@NIVAERNA
def test_us7_s5_larmet_gar_vid_forsta_kontrollen_over_nivan(
    drift: Template, matvarde: str, niva: int
) -> None:
    del niva
    larm = _nivalarmet(drift, matvarde)

    assert larm.get("DatapointsToAlarm", larm["EvaluationPeriods"]) == 1


@pytest.mark.scenario("001", "us7_s5")
@NIVAERNA
def test_us7_s5_larmet_summerar_inte_flera_kontroller(
    drift: Template, matvarde: str, niva: int
) -> None:
    """Varje värde gäller redan en hel timme, så en summa skulle räkna trafiken flera gånger."""
    del niva

    assert _nivalarmet(drift, matvarde)["Statistic"] in {"Maximum", "Average", "Minimum"}


@pytest.mark.scenario("001", "us7_s5")
@NIVAERNA
def test_us7_s5_larmet_skickar_till_larmamnet(drift: Template, matvarde: str, niva: int) -> None:
    del niva

    assert _nivalarmet(drift, matvarde)["AlarmActions"] == [_larmamnets_ref(drift)]


# --- Larmet när vakten har slutat kontrollera (US7-10) ----------------------------------


def _larmet_nar_vardet_saknas(drift: Template) -> dict[str, Any]:
    larmen = [larm for larm in _trafiklarmen(drift) if _larmar_nar_vardet_saknas(larm)]
    assert len(larmen) == 1, f"väntade ett larm när mätvärdet saknas, fick {len(larmen)}"
    return larmen[0]


def _gar_vid_trafiken(larm: dict[str, Any], trafik: int) -> bool:
    """Om larmet går när vakten har skrivit värdet `trafik` en gång under perioden."""
    varde = 1 if larm["Statistic"] == "SampleCount" else trafik
    return bool(JAMFORELSERNA[larm["ComparisonOperator"]](varde, larm["Threshold"]))


@pytest.mark.scenario("001", "us7_s10")
def test_us7_s10_larmet_gar_nar_matvardet_har_saknats_i_30_minuter(drift: Template) -> None:
    larm = _larmet_nar_vardet_saknas(drift)
    perioder = larm.get("DatapointsToAlarm", larm["EvaluationPeriods"])

    assert perioder == larm["EvaluationPeriods"]
    assert larm["Period"] * perioder == TRETTIO_MINUTER


@pytest.mark.scenario("001", "us7_s10")
@pytest.mark.parametrize("trafik", [0, 10**12], ids=["ingen_trafik", "mycket_trafik"])
def test_us7_s10_larmet_gar_inte_sa_lange_vakten_kontrollerar(drift: Template, trafik: int) -> None:
    assert not _gar_vid_trafiken(_larmet_nar_vardet_saknas(drift), trafik)


@pytest.mark.scenario("001", "us7_s10")
def test_us7_s10_larmet_skickar_till_larmamnet(drift: Template) -> None:
    assert _larmet_nar_vardet_saknas(drift)["AlarmActions"] == [_larmamnets_ref(drift)]


# --- Vaktens rättigheter (data-model §6) ------------------------------------------------


def _atgarderna(satser: list[dict[str, Any]]) -> set[str]:
    return {atgard for sats in satser for atgard in _som_lista(sats["Action"])}


def _satserna_for(satser: list[dict[str, Any]], atgard: str) -> list[dict[str, Any]]:
    traffar = [sats for sats in satser if atgard in _som_lista(sats["Action"])]
    assert traffar, f"vakten får inte {atgard}"
    return traffar


def _resurserna_for(satser: list[dict[str, Any]], atgard: str) -> list[Any]:
    return [
        resurs for sats in _satserna_for(satser, atgard) for resurs in _som_lista(sats["Resource"])
    ]


def _vaktens_roll(drift: Template) -> str:
    _, egenskaper = _vakten(drift)
    return str(egenskaper["Role"]["Fn::GetAtt"][0])


def _fristaende_policyer(mall: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Rollens logiska id och policydokumentet, för varje fristående policy i mallen."""
    return [
        (roll["Ref"], resurs["Properties"]["PolicyDocument"])
        for resurs in mall["Resources"].values()
        if resurs["Type"] == "AWS::IAM::Policy"
        for roll in resurs["Properties"]["Roles"]
    ]


def _inbaddade_policyer(mall: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Rollens logiska id och policydokumentet, för varje policy inuti en roll i mallen."""
    return [
        (logiskt_id, policy["PolicyDocument"])
        for logiskt_id, resurs in mall["Resources"].items()
        if resurs["Type"] == "AWS::IAM::Role"
        for policy in resurs["Properties"].get("Policies", [])
    ]


def _policyerna(mall: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    return _fristaende_policyer(mall) + _inbaddade_policyer(mall)


def _vaktens_satser(drift: Template) -> list[dict[str, Any]]:
    vaktens_roll = _vaktens_roll(drift)
    return [
        sats
        for roll, dokument in _policyerna(drift.to_json())
        if roll == vaktens_roll
        for sats in dokument["Statement"]
    ]


def test_trafikvakten_har_bara_rattigheterna_i_datamodellen(drift: Template) -> None:
    """Ingen åtkomst till tabellen, och inga jokertecken."""
    assert _atgarderna(_vaktens_satser(drift)) == {
        "cloudwatch:GetMetricStatistics",
        "cloudwatch:PutMetricData",
        "cloudfront:GetDistribution",
        "cloudfront:UpdateDistribution",
        "sns:Publish",
    }


@pytest.mark.parametrize("atgard", ["cloudfront:GetDistribution", ANDRA_DISTRIBUTIONEN])
def test_trafikvakten_kommer_bara_at_de_tva_distributionerna(drift: Template, atgard: str) -> None:
    arn = [_som_text(resurs) for resurs in _resurserna_for(_vaktens_satser(drift), atgard)]
    exporterna = [text.partition(":distribution/")[2] for text in arn]

    assert _ar_bada_sajternas_distributioner(exporterna), arn


def test_trafikvakten_skriver_bara_matvarden_i_sin_namnrymd(drift: Template) -> None:
    villkoren = [
        sats.get("Condition")
        for sats in _satserna_for(_vaktens_satser(drift), "cloudwatch:PutMetricData")
    ]

    assert villkoren == [{"StringEquals": {"cloudwatch:namespace": NAMNRYMD}}]


def test_trafikvakten_mejlar_bara_via_larmamnet(drift: Template) -> None:
    assert _resurserna_for(_vaktens_satser(drift), "sns:Publish") == [_larmamnets_ref(drift)]


def test_trafikvaktens_roll_delas_inte_med_nagon_annan_funktion(drift: Template) -> None:
    roll = {"Fn::GetAtt": [_vaktens_roll(drift), "Arn"]}
    funktioner = drift.find_resources("AWS::Lambda::Function", {"Properties": {"Role": roll}})

    assert list(funktioner) == [_vakten(drift)[0]]


def _far_andra_en_distribution(dokument: dict[str, Any]) -> bool:
    """Om någon Allow-sats omfattar åtgärden, också med jokertecken."""
    monstren = _atgarderna([sats for sats in dokument["Statement"] if sats["Effect"] == "Allow"])
    return any(
        fnmatch.fnmatchcase(ANDRA_DISTRIBUTIONEN.lower(), monster.lower()) for monster in monstren
    )


def test_bara_trafikvaktens_roll_far_andra_en_distribution(
    mallar_fran_appen: Mallar, drift: Template
) -> None:
    rollerna = {
        (stack, roll)
        for stack, mall in mallar_fran_appen.items()
        for roll, dokument in _policyerna(mall)
        if _far_andra_en_distribution(dokument)
    }

    assert rollerna == {(DRIFTSTACKEN, _vaktens_roll(drift))}
