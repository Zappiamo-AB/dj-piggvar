"""Zonen djpiggvar.se med posterna för mejlen och SES-identiteten (T420, research R62).

Stacken `DjPiggvarDoman` har zonen i Route 53 (punkt 2), SES-identiteten med Easy DKIM och en
egen MAIL FROM (punkt 5), MX, SPF, DMARC och Googles DKIM-nyckel för Google Workspace (punkt 6)
samt certifikatets valideringsposter (punkt 7, T432). Värdena för domänen, DMARC-rapporterna,
DKIM-nyckeln och valideringsposterna kommer ur infra/cdk.json, som i infra/app.py.
"""

import re
from collections.abc import Callable
from typing import Any

import pytest
from aws_cdk.assertions import Template

DOMAN = "djpiggvar.se"
MAIL_FROM = "bounce.djpiggvar.se"
SPF_GOOGLE = '"v=spf1 include:_spf.google.com ~all"'
SPF_SES = '"v=spf1 include:amazonses.com ~all"'
DMARC = '"v=DMARC1; p=none; rua=mailto:dmarc@zappiamo.com"'
VERIFIERING = "google-site-verification=exempel"
LANGSTA_TXT_STRANG = 255


def _enda_resursen(mall: Template, typ: str) -> tuple[str, dict[str, Any]]:
    """Det logiska id:t och resursen, när mallen ska ha precis en av typen."""
    ((logiskt_id, resurs),) = mall.find_resources(typ).items()
    return logiskt_id, resurs


def _posterna(mall: Template) -> list[dict[str, Any]]:
    resurserna = mall.find_resources("AWS::Route53::RecordSet").values()
    return [resurs["Properties"] for resurs in resurserna]


def _utan_slutpunkt(varde: Any) -> Any:
    """Route 53 godtar namn med och utan punkt sist. De betyder samma sak."""
    return varde.removesuffix(".") if isinstance(varde, str) else varde


def _vardena(mall: Template, namn: str, typ: str) -> list[Any]:
    """Värdena i den enda postmängden med namnet och typen."""
    (posten,) = [
        post
        for post in _posterna(mall)
        if _utan_slutpunkt(post["Name"]) == namn and post["Type"] == typ
    ]
    return [_utan_slutpunkt(varde) for varde in posten["ResourceRecords"]]


def _txt_strangarna(varde: str) -> list[str]:
    """De citerade strängarna i ett TXT-värde, utan citattecken."""
    return re.findall(r'"([^"]*)"', varde)


# --- Zonen ------------------------------------------------------------------------------


def test_stacken_har_zonen_for_djpiggvar_se(mall_doman: Template) -> None:
    _, zonen = _enda_resursen(mall_doman, "AWS::Route53::HostedZone")

    assert _utan_slutpunkt(zonen["Properties"]["Name"]) == DOMAN


def test_zonen_behalls_nar_stacken_tas_bort(mall_doman: Template) -> None:
    _, zonen = _enda_resursen(mall_doman, "AWS::Route53::HostedZone")

    assert zonen["DeletionPolicy"] == "Retain"


def test_alla_poster_ligger_i_zonen(mall_doman: Template) -> None:
    zonens_id, _ = _enda_resursen(mall_doman, "AWS::Route53::HostedZone")
    posterna = _posterna(mall_doman)

    assert posterna
    assert [post for post in posterna if post["HostedZoneId"] != {"Ref": zonens_id}] == []


def test_namnservrarna_visas_efter_driftsattningen(mall_doman: Template) -> None:
    """Ägaren lägger in dem hos Loopia (T423)."""
    zonens_id, _ = _enda_resursen(mall_doman, "AWS::Route53::HostedZone")
    (utdata,) = mall_doman.find_outputs("Namnservrar").values()
    _, namnservrarna = utdata["Value"]["Fn::Join"]

    assert namnservrarna == {"Fn::GetAtt": [zonens_id, "NameServers"]}


# --- Google Workspace -------------------------------------------------------------------


def test_mejlen_till_domanen_gar_till_google_workspace(mall_doman: Template) -> None:
    assert _vardena(mall_doman, DOMAN, "MX") == ["1 smtp.google.com"]


def test_spf_slapper_igenom_google_workspace(mall_doman: Template) -> None:
    assert SPF_GOOGLE in _vardena(mall_doman, DOMAN, "TXT")


def test_dmarc_skickar_rapporterna_till_zappiamo_com(mall_doman: Template) -> None:
    assert _vardena(mall_doman, f"_dmarc.{DOMAN}", "TXT") == [DMARC]


@pytest.mark.parametrize(
    ("verifiering", "vardena"),
    [(None, {SPF_GOOGLE}), (VERIFIERING, {SPF_GOOGLE, f'"{VERIFIERING}"'})],
    ids=["utan", "med"],
)
def test_googles_verifiering_ligger_i_samma_postmangd_som_spf(
    doman_med_verifiering: Callable[[str | None], Template],
    verifiering: str | None,
    vardena: set[str],
) -> None:
    """Route 53 tillåter en postmängd per namn och typ."""
    assert set(_vardena(doman_med_verifiering(verifiering), DOMAN, "TXT")) == vardena


def test_googles_dkim_nyckel_ligger_i_zonen(mall_doman: Template, google_dkim: str) -> None:
    """En TXT-sträng i DNS får vara högst 255 tecken, så nyckeln delas i flera (T423)."""
    (vardet,) = _vardena(mall_doman, f"google._domainkey.{DOMAN}", "TXT")
    strangarna = _txt_strangarna(vardet)

    assert [strang for strang in strangarna if len(strang) > LANGSTA_TXT_STRANG] == []
    assert "".join(strangarna) == google_dkim


# --- Certifikatet -----------------------------------------------------------------------


@pytest.mark.parametrize("doman", ["djpiggvar.se", "www.djpiggvar.se"])
def test_zonen_har_certifikatets_valideringspost(
    mall_doman: Template, certifikatvalidering: dict[str, str], doman: str
) -> None:
    """ACM namnger posten med en egen etikett framför domänen den validerar."""
    (namn,) = [namn for namn in certifikatvalidering if namn.partition(".")[2] == doman]

    assert _vardena(mall_doman, namn, "CNAME") == [certifikatvalidering[namn]]


# --- SES --------------------------------------------------------------------------------


def test_ses_identiteten_for_djpiggvar_se_har_easy_dkim_och_egen_mail_from(
    mall_doman: Template,
) -> None:
    _, identiteten = _enda_resursen(mall_doman, "AWS::SES::EmailIdentity")
    egenskaper = identiteten["Properties"]

    assert egenskaper["EmailIdentity"] == DOMAN
    assert egenskaper["DkimAttributes"] == {"SigningEnabled": True}
    assert egenskaper["DkimSigningAttributes"] == {"NextSigningKeyLength": "RSA_2048_BIT"}
    assert egenskaper["MailFromAttributes"]["MailFromDomain"] == MAIL_FROM


@pytest.mark.parametrize("nummer", [1, 2, 3])
def test_dkim_posterna_pekar_pa_identitetens_nycklar(mall_doman: Template, nummer: int) -> None:
    identitetens_id, _ = _enda_resursen(mall_doman, "AWS::SES::EmailIdentity")
    namn = {"Fn::GetAtt": [identitetens_id, f"DkimDNSTokenName{nummer}"]}
    (posten,) = [post for post in _posterna(mall_doman) if post["Name"] == namn]

    assert posten["Type"] == "CNAME"
    assert posten["ResourceRecords"] == [
        {"Fn::GetAtt": [identitetens_id, f"DkimDNSTokenValue{nummer}"]}
    ]


def test_mail_from_har_mx_till_ses(mall_doman: Template) -> None:
    vardena = _vardena(mall_doman, MAIL_FROM, "MX")

    assert vardena == ["10 feedback-smtp.eu-north-1.amazonses.com"]


def test_mail_from_har_spf_for_ses(mall_doman: Template) -> None:
    assert _vardena(mall_doman, MAIL_FROM, "TXT") == [SPF_SES]
