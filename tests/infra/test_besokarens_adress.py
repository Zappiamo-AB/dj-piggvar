"""Besökarens IP-adress till API:t, för gränsen per avsändare (US7-3, FR-018, research R63).

Funktionen på anropet till `/api/*` skriver `x-djpiggvar-besokare` med adressen som CloudFront ser.
Att API-Lambdan räknar på den headern prövas i tests/integration/. Funktionen får inte svara själv
eller ändra anropet i övrigt, så att en förfrågan från det gamla namnet kommer fram (US6-3).
"""

import pytest
from aws_cdk.assertions import Template
from cloudfrontfunktioner import API_T, PA_ANROPET, begaran, kopplingar, kor_pa_anropet

SAJTER = ["site", "test_site"]
GAMLA_NAMNEN = ["www.djpiggvar.se", "djpiggvar.zappiamo.se"]
BESOKARHEADERN = "x-djpiggvar-besokare"
PAHITTAD_IP = "198.51.100.99"
FORFRAGAN = "/api/forfragan"


@pytest.mark.parametrize("sajt", SAJTER)
@pytest.mark.parametrize("ip", ["203.0.113.7", "2001:db8::7"], ids=["ipv4", "ipv6"])
def test_api_t_far_besokarens_ip_adress(mallar: dict[str, Template], sajt: str, ip: str) -> None:
    anropet = kor_pa_anropet(mallar[sajt], API_T, begaran(FORFRAGAN, metod="POST"), ip=ip)

    assert anropet["headers"][BESOKARHEADERN] == {"value": ip}


@pytest.mark.scenario("001", "us7_s3")
@pytest.mark.parametrize("sajt", SAJTER)
def test_us7_s3_en_pahittad_ip_adress_skrivs_over(mallar: dict[str, Template], sajt: str) -> None:
    pahittat = begaran(FORFRAGAN, metod="POST", headers={BESOKARHEADERN: PAHITTAD_IP})

    anropet = kor_pa_anropet(mallar[sajt], API_T, pahittat, ip="203.0.113.7")

    assert anropet["headers"][BESOKARHEADERN] == {"value": "203.0.113.7"}


@pytest.mark.scenario("001", "us7_s3")
def test_us7_s3_flera_pahittade_ip_adresser_skrivs_over(mallar: dict[str, Template]) -> None:
    """En header som skickas flera gånger har alla värdena i `multiValue`."""
    pahittat = begaran(FORFRAGAN, metod="POST")
    varden = [{"value": PAHITTAD_IP}, {"value": "198.51.100.100"}]
    pahittat["headers"][BESOKARHEADERN] = {"value": PAHITTAD_IP, "multiValue": varden}

    anropet = kor_pa_anropet(mallar["site"], API_T, pahittat, ip="203.0.113.7")

    assert anropet["headers"][BESOKARHEADERN] == {"value": "203.0.113.7"}


@pytest.mark.scenario("001", "us6_s3")
@pytest.mark.parametrize("vard", ["djpiggvar.se", *GAMLA_NAMNEN])
def test_us6_s3_anropet_till_api_t_ar_i_ovrigt_oforandrat(
    mallar: dict[str, Template], vard: str
) -> None:
    """Ett POST kan bli ett GET vid 301, och då försvinner förfrågan (research R62 punkt 8)."""
    skickat = begaran(
        FORFRAGAN, vard=vard, metod="POST", headers={"content-type": "application/json"}
    )

    anropet = kor_pa_anropet(mallar["site"], API_T, skickat)
    del anropet["headers"][BESOKARHEADERN]

    assert anropet == skickat


@pytest.mark.scenario("001", "us6_s3")
def test_us6_s3_api_t_har_bara_funktionen_pa_anropet(mallar: dict[str, Template]) -> None:
    """Funktionen som omdirigerar sidorna gäller inte `/api/*`."""
    assert list(kopplingar(mallar["site"], API_T)) == [PA_ANROPET]
