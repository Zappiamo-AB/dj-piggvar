"""Omdirigeringen från en DJ-sida som har försvunnit (US4-7, research R21 och R63).

Driftsättningen ersätter sidan med en markering i bucketen: ett objekt på samma plats med metadatat
`omdirigering`. S3 skickar det som `x-amz-meta-omdirigering`, och funktionen på svaret gör om det
till 301. Här körs båda funktionerna ur den syntetiserade mallen. Listan över omdirigeringarna
ligger i samma bucket, men den är bara till för driftsättningen.
"""

from typing import Any

import pytest
from aws_cdk.assertions import Template
from cloudfrontfunktioner import SIDORNA, begaran, kor_pa_anropet, sidans_svar

SAJTER = ["site", "test_site"]
GAMLA_NAMNEN = ["www.djpiggvar.se", "djpiggvar.zappiamo.se"]
MARKERINGEN = "x-amz-meta-omdirigering"
OM_OSS = "/om-oss/"
LISTAN = "/omdirigeringar.json"


def _markerad_sida(mall: Template, mal: str) -> dict[str, Any]:
    """Svaret till besökaren när sidan i bucketen är en markering som leder till `mal`."""
    return sidans_svar(mall, {"content-type": "text/html", MARKERINGEN: mal})


@pytest.mark.scenario("001", "us4_s7")
@pytest.mark.parametrize("sajt", SAJTER)
@pytest.mark.parametrize("uri", ["/dj/borta", "/dj/borta/", "/dj/borta/index.html"])
def test_us4_s7_en_forsvunnen_dj_sidas_adress_hamtar_markeringen(
    mallar: dict[str, Template], sajt: str, uri: str
) -> None:
    """Markeringen ligger på sidans plats, så alla skrivsätt ska nå `dj/<slug>/index.html`."""
    anropet = kor_pa_anropet(mallar[sajt], SIDORNA, begaran(uri))

    assert anropet.get("uri") == "/dj/borta/index.html", anropet


@pytest.mark.scenario("001", "us4_s7")
@pytest.mark.parametrize("sajt", SAJTER)
def test_us4_s7_en_markerad_sida_svarar_301_till_om_oss(
    mallar: dict[str, Template], sajt: str
) -> None:
    svar = _markerad_sida(mallar[sajt], OM_OSS)

    assert svar["statusCode"] == 301
    assert svar["headers"]["location"]["value"] == OM_OSS


@pytest.mark.parametrize("sajt", SAJTER)
def test_markeringen_syns_inte_i_svaret(mallar: dict[str, Template], sajt: str) -> None:
    svar = _markerad_sida(mallar[sajt], OM_OSS)

    assert MARKERINGEN not in svar["headers"]


@pytest.mark.parametrize(
    "mal",
    ["https://exempel.se/", "//exempel.se/", "/\\exempel.se/", "om-oss/"],
    ids=["annan_vard", "tva_snedstreck", "omvant_snedstreck", "utan_snedstreck"],
)
def test_en_markering_leder_bara_till_en_adress_pa_sajten(
    mallar: dict[str, Template], mal: str
) -> None:
    """Målet ska börja med ett snedstreck och inte med två. Webbläsare tolkar `/\\` som `//`
    (research R63)."""
    svar = _markerad_sida(mallar["site"], mal)

    assert svar["statusCode"] != 301
    assert "location" not in svar["headers"]


@pytest.mark.parametrize("sajt", SAJTER)
def test_en_sida_utan_markering_omdirigeras_inte(mallar: dict[str, Template], sajt: str) -> None:
    svar = sidans_svar(mallar[sajt], {"content-type": "text/html", "etag": '"abc"'})

    assert svar["statusCode"] == 200
    assert "location" not in svar["headers"]
    assert svar["headers"]["content-type"] == {"value": "text/html"}
    assert svar["headers"]["etag"] == {"value": '"abc"'}


def _nekande_satser_for_listan(mall: Template) -> list[dict[str, Any]]:
    """Satserna i bucketens policy som nekar något och bara gäller listan, utan `Sid`."""
    (bucketen,) = mall.find_resources("AWS::S3::Bucket")
    (policyn,) = mall.find_resources("AWS::S3::BucketPolicy").values()
    listan = {"Fn::Join": ["", [{"Fn::GetAtt": [bucketen, "Arn"]}, LISTAN]]}
    return [
        {namn: varde for namn, varde in sats.items() if namn != "Sid"}
        for sats in policyn["Properties"]["PolicyDocument"]["Statement"]
        if (sats["Effect"], sats["Resource"]) == ("Deny", listan)
    ]


@pytest.mark.parametrize("sajt", SAJTER)
def test_cloudfront_far_inte_lasa_listan(mallar: dict[str, Template], sajt: str) -> None:
    """Bara CloudFront nekas, så att driftsättningens roll fortfarande kan läsa listan (R63)."""
    (satsen,) = _nekande_satser_for_listan(mallar[sajt])
    satsen.pop("Resource")

    assert satsen == {
        "Effect": "Deny",
        "Principal": {"Service": "cloudfront.amazonaws.com"},
        "Action": "s3:GetObject",
    }


@pytest.mark.scenario("001", "us6_s2")
@pytest.mark.parametrize("vard", GAMLA_NAMNEN)
def test_us6_s2_en_forsvunnen_dj_sida_leds_forst_till_sajtens_namn_och_sedan_till_om_oss(
    mallar: dict[str, Template], vard: str
) -> None:
    """Ägarens beslut 2026-12-30: två omdirigeringar efter varandra."""
    forsta = kor_pa_anropet(mallar["site"], SIDORNA, begaran("/dj/borta/", vard=vard))
    andra = _markerad_sida(mallar["site"], OM_OSS)

    assert forsta["statusCode"] == 301
    assert forsta["headers"]["location"]["value"] == "https://djpiggvar.se/dj/borta/"
    assert andra["headers"]["location"]["value"] == OM_OSS
