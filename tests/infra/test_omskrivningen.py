"""Funktionen på anropet till sidorna i CloudFront, körd i Node (cloudfrontfunktioner.py).

Den skriver om en sidas adress till filen i bucketen, och leder de gamla namnen till sajtens namn
(T426, US6-2, research R62). Försvunna DJ-sidor prövas i test_omdirigeringar.py.

I objektet `request.querystring` är värdena avkodade här, så att testerna faller om funktionen
bygger ihop frågesträngen själv i stället för att använda `request.rawQueryString()`.
"""

from datetime import date, time
from typing import Any
from urllib.parse import unquote, urlsplit

import aws_cdk as cdk
import pytest
from aws_cdk.assertions import Template
from cloudfrontfunktioner import SAJTENS_NAMN, begaran, kor_pa_anropet_till_sidorna

from djpiggvar.forfragningar import Eventuppgifter
from djpiggvar.utskick.adaptrar.jinja_mejl import andra_lank
from stackar.site_stack import SiteStack
from stackar.steg_installningar import steg_for_produktion

GAMLA_NAMNEN = ["www.djpiggvar.se", "djpiggvar.zappiamo.se"]
"""Namnen som leder till `https://djpiggvar.se` (US6-2, research R62 punkt 1)."""
TESTMILJONS_NAMN = "test.djpiggvar.zappiamo.se"
CLOUDFRONTS_ADRESS = "d111111abcdef8.cloudfront.net"
SOKVAGAR = ["/", "/pris-och-boka/", "/om-oss", "/dj/stig/", "/sitemap.xml"]
SIDORNAS_FILER = [
    "/css/bundle.css",
    "/js/kalkylator.js",
    "/fonts/ibm-plex-sans-latin-400-normal.woff2",
    "/bilder/dj-piggvar-ikon.svg",
]
"""En fil i varje katalog som inte omdirigeras. tests/sajt/test_us6_resurserna.py prövar att
sidorna bara hämtar filer från de fyra katalogerna."""
CERTIFIKAT = "arn:aws:acm:us-east-1:111111111111:certificate/11111111-1111-1111-1111-111111111111"
EN_TIMME = "max-age=3600"
"""Cachetiden för 301 (research R62 punkt 10)."""
SAJTER = ["site", "test_site"]


@pytest.fixture(params=SAJTER)
def sajten(request: pytest.FixtureRequest, mallar: dict[str, Template]) -> Template:
    """Produktionens och testmiljöns sajtstack, för det som gäller båda."""
    return mallar[request.param]


@pytest.fixture
def produktionen(mallar: dict[str, Template]) -> Template:
    return mallar["site"]


@pytest.fixture
def testmiljon(mallar: dict[str, Template]) -> Template:
    return mallar["test_site"]


@pytest.fixture(scope="module")
def sajt_med_andra_namn() -> Template:
    """Produktionens sajtstack med en annan lista i `domaner` än den i infra/cdk.json."""
    steg = steg_for_produktion(["exempel.se", "gammal.exempel.se"], CERTIFIKAT, "lambda.zip")
    stack = SiteStack(
        cdk.App(),
        "Sajt",
        steg=steg,
        api_doman="api.exempel.se",
        env=cdk.Environment(account="111111111111", region="eu-north-1"),
    )
    return Template.from_stack(stack)


def _parameter(varden: list[str]) -> dict[str, Any]:
    """En parameter i frågesträngen. En som upprepas har alla värdena i `multiValue`."""
    if len(varden) == 1:
        return {"value": varden[0]}
    return {"value": varden[0], "multiValue": [{"value": varde} for varde in varden]}


def _som_objekt(fragestrang: str) -> dict[str, Any]:
    """Frågesträngen som objektet `request.querystring`, med avkodade namn och värden."""
    varden: dict[str, list[str]] = {}
    for del_ in filter(None, fragestrang.split("&")):
        namn, _, varde = del_.partition("=")
        varden.setdefault(unquote(namn), []).append(unquote(varde))
    return {namn: _parameter(lista) for namn, lista in varden.items()}


def _kor(
    mall: Template, uri: str, *, vard: str = SAJTENS_NAMN, fragestrang: str | None = None
) -> dict[str, Any]:
    """Det som funktionen på anropet till sidorna lämnar för adressen."""
    anropet = {**begaran(uri, vard=vard), "querystring": _som_objekt(fragestrang or "")}
    return kor_pa_anropet_till_sidorna(mall, anropet, fragestrang)


@pytest.mark.parametrize("uri", ["/dj/stig/", "/dj/stig"])
def test_en_sidas_adress_skrivs_om_till_index_html(sajten: Template, uri: str) -> None:
    assert _kor(sajten, uri)["uri"] == "/dj/stig/index.html"


# --- US6-2: de gamla namnen leder till https://djpiggvar.se -------------------------------------


def _omdirigeringens_mal(svar: dict[str, Any]) -> str:
    """Adressen som ett 301-svar leder till."""
    assert svar.get("statusCode") == 301, svar
    return str(svar["headers"]["location"]["value"])


def _lanken_i_ett_aldre_mejl() -> str:
    """Länken i en bekräftelse som skickades före bytet (US2-11), med två tillval."""
    event = Eventuppgifter(
        eventtyp="brollop",
        datum=date(2027, 6, 12),
        starttid=time(21, 30),
        timmar=5,
        postnummer="582 22",
        tillval=frozenset({"baslada", "toppar"}),
        adress="Storgatan 1, Linköping",
        antal_gaster=None,
        fritext=None,
    )
    return andra_lank("https://djpiggvar.zappiamo.se", event)


@pytest.mark.scenario("001", "us6_s2")
@pytest.mark.parametrize("vard", GAMLA_NAMNEN)
@pytest.mark.parametrize("uri", SOKVAGAR)
def test_us6_s2_ett_gammalt_namn_leder_till_samma_sida(
    produktionen: Template, vard: str, uri: str
) -> None:
    svar = _kor(produktionen, uri, vard=vard)

    assert _omdirigeringens_mal(svar) == f"https://djpiggvar.se{uri}"


@pytest.mark.scenario("001", "us6_s2")
@pytest.mark.parametrize("vard", GAMLA_NAMNEN)
def test_us6_s2_lanken_i_ett_aldre_mejl_behaller_fragestrangen(
    produktionen: Template, vard: str
) -> None:
    lanken = urlsplit(_lanken_i_ett_aldre_mejl())
    assert "starttid=21%3A30" in lanken.query
    assert lanken.query.count("tillval=") == 2

    svar = _kor(produktionen, lanken.path, vard=vard, fragestrang=lanken.query)

    assert _omdirigeringens_mal(svar) == f"https://djpiggvar.se{lanken.path}?{lanken.query}"


@pytest.mark.scenario("001", "us6_s2")
@pytest.mark.parametrize("vard", GAMLA_NAMNEN)
@pytest.mark.parametrize(
    "fragestrang",
    ["kampanj&timmar=4", "kampanj=&timmar=4", "kampanj=rock%26pop&timmar=4"],
    ids=["utan_likhetstecken", "utan_varde", "kodat_och_tecken"],
)
def test_us6_s2_fragestrangen_ar_oforandrad(
    produktionen: Template, vard: str, fragestrang: str
) -> None:
    svar = _kor(produktionen, "/brollop/", vard=vard, fragestrang=fragestrang)

    assert _omdirigeringens_mal(svar) == f"https://djpiggvar.se/brollop/?{fragestrang}"


@pytest.mark.scenario("001", "us6_s2")
@pytest.mark.parametrize("vard", GAMLA_NAMNEN)
def test_us6_s2_bara_ett_fragetecken_leder_till_samma_sida(
    produktionen: Template, vard: str
) -> None:
    """Frågesträngen är tom, så frågetecknet får vara kvar eller falla bort."""
    svar = _kor(produktionen, "/brollop/", vard=vard, fragestrang="")

    assert _omdirigeringens_mal(svar).removesuffix("?") == "https://djpiggvar.se/brollop/"


@pytest.mark.scenario("001", "us6_s2")
@pytest.mark.parametrize("vard", GAMLA_NAMNEN)
def test_us6_s2_omdirigeringen_far_sparas_i_en_timme(produktionen: Template, vard: str) -> None:
    """Så att bytet går att backa (research R62 punkt 10)."""
    svar = _kor(produktionen, "/", vard=vard)

    assert _omdirigeringens_mal(svar) == "https://djpiggvar.se/"
    assert EN_TIMME in svar["headers"]["cache-control"]["value"].replace(" ", "").split(",")


@pytest.mark.scenario("001", "us6_s3")
@pytest.mark.parametrize("vard", GAMLA_NAMNEN)
@pytest.mark.parametrize("uri", SIDORNAS_FILER)
def test_us6_s3_sidornas_filer_svarar_pa_det_gamla_namnet(
    produktionen: Template, vard: str, uri: str
) -> None:
    """HTML-svaren från `/api/*` hämtar filerna från samma namn. Innehållspolicyn
    `default-src 'self'` blockerar dem efter en omdirigering (ägarens beslut 2026-12-30)."""
    svar = _kor(produktionen, uri, vard=vard)

    assert "statusCode" not in svar, svar
    assert svar["uri"] == uri


@pytest.mark.scenario("001", "us6_s2")
@pytest.mark.parametrize("vard", GAMLA_NAMNEN)
@pytest.mark.parametrize("uri", ["/bilder-fran-festen/", "/js-kurs", "/dj/bilder/"])
def test_us6_s2_en_sida_som_liknar_en_katalog_med_filer_omdirigeras(
    produktionen: Template, vard: str, uri: str
) -> None:
    svar = _kor(produktionen, uri, vard=vard)

    assert _omdirigeringens_mal(svar) == f"https://djpiggvar.se{uri}"


@pytest.mark.parametrize("vard", [SAJTENS_NAMN, CLOUDFRONTS_ADRESS])
def test_produktionens_ovriga_namn_omdirigeras_inte(produktionen: Template, vard: str) -> None:
    """Bara de två gamla namnen omdirigeras (research R62 punkt 9)."""
    svar = _kor(produktionen, "/pris-och-boka/", vard=vard, fragestrang="timmar=4")

    assert svar.get("uri") == "/pris-och-boka/index.html", svar
    assert svar["querystring"] == {"timmar": {"value": "4"}}


@pytest.mark.parametrize("vard", [TESTMILJONS_NAMN, CLOUDFRONTS_ADRESS, *GAMLA_NAMNEN])
def test_testmiljon_omdirigerar_inget_namn(testmiljon: Template, vard: str) -> None:
    svar = _kor(testmiljon, "/pris-och-boka/", vard=vard)

    assert svar.get("uri") == "/pris-och-boka/index.html", svar


def test_de_ovriga_namnen_i_domaner_leder_till_det_forsta(sajt_med_andra_namn: Template) -> None:
    """Första namnet i `domaner` är sajtens adress (ägarens beslut 2026-12-30)."""
    svar = _kor(sajt_med_andra_namn, "/om-oss/", vard="gammal.exempel.se")

    assert _omdirigeringens_mal(svar) == "https://exempel.se/om-oss/"


@pytest.mark.parametrize("vard", ["exempel.se", *GAMLA_NAMNEN])
def test_ett_namn_som_ar_forst_eller_saknas_i_domaner_omdirigeras_inte(
    sajt_med_andra_namn: Template, vard: str
) -> None:
    svar = _kor(sajt_med_andra_namn, "/om-oss/", vard=vard)

    assert svar.get("uri") == "/om-oss/index.html", svar
