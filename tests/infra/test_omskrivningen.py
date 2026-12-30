"""Funktionen "Omskrivning" i CloudFront, körd i Node mot en stubbe för `cloudfront` (T113,
US4-7, research R21), och omdirigeringen från de gamla namnen (T426, US6-2, research R62).

Koden tas ur den syntetiserade mallen, så att testet prövar det som driftsätts, med det id
som CDK sätter in för KeyValueStore. Stubben svarar att en nyckel finns när den står i
`NYCKLAR_I_STOREN`, och antecknar vilken store som öppnas och vilka nycklar som läses.

Händelsen har värdnamnet i `headers.host.value` och frågesträngen som ett objekt, som i
CloudFront (AWS, *CloudFront Functions event structure*). Dokumentationen säger inte om värdena i
frågesträngen är avkodade. Stubben lämnar dem som de står i länken, och röktestet i
tests/smoke/test_gamla_namnen.py prövar det mot den driftsatta sajten.
"""

import json
import os
import subprocess
from datetime import date, time
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import aws_cdk as cdk
import pytest
from aws_cdk.assertions import Template

from djpiggvar.forfragningar import Eventuppgifter
from djpiggvar.utskick.adaptrar.jinja_mejl import andra_lank
from stackar.site_stack import SiteStack
from stackar.steg_installningar import steg_for_produktion

SAJTENS_NAMN = "djpiggvar.se"
GAMLA_NAMNEN = ["www.djpiggvar.se", "djpiggvar.zappiamo.se"]
"""Namnen som leder till `https://djpiggvar.se` (US6-2, research R62 punkt 1)."""
TESTMILJONS_NAMN = "test.djpiggvar.zappiamo.se"
CLOUDFRONTS_ADRESS = "d111111abcdef8.cloudfront.net"
SOKVAGAR = ["/", "/pris-och-boka/", "/om-oss", "/dj/stig/", "/sitemap.xml"]
CERTIFIKAT = "arn:aws:acm:us-east-1:111111111111:certificate/11111111-1111-1111-1111-111111111111"
EN_TIMME = "max-age=3600"
"""Cachetiden för 301 (research R62 punkt 10)."""
SAJTER = ["site", "test_site"]
STORENS_ID = "kvs-id-fran-mallen"
NYCKLAR_I_STOREN = ["/dj/borta/"]
OM_OSS = "/om-oss/"

STUBBEN = """
const nycklar = new Set(JSON.parse(process.env.NYCKLAR_I_STOREN));
export const anrop = { oppnade: [], lasta: [] };
export default {
  kvs(id) {
    anrop.oppnade.push(id);
    return {
      async exists(nyckel) {
        anrop.lasta.push(nyckel);
        return nycklar.has(nyckel);
      },
    };
  },
};
"""

KORNINGEN = """
import { anrop } from 'cloudfront';
import { handler } from './omskrivning.mjs';
const svar = await handler({ request: JSON.parse(process.argv[2]) });
console.log(JSON.stringify({ svar, ...anrop }));
"""


def _storens_logiska_id(mall: Template) -> str:
    (logiskt_id,) = mall.find_resources("AWS::CloudFront::KeyValueStore")
    return str(logiskt_id)


def _funktionskoden(mall: Template) -> Any:
    funktioner = mall.find_resources("AWS::CloudFront::Function")
    (funktion,) = [f for namn, f in funktioner.items() if namn.startswith("Omskrivning")]
    return funktion["Properties"]["FunctionCode"]


def _kodens_delar(kod: Any) -> list[Any]:
    """Delarna i `Fn::Join`, eller hela koden när CDK inte har satt in något värde."""
    return kod["Fn::Join"][1] if isinstance(kod, dict) else [kod]


def _som_text(del_: Any, storens_logiska_id: str) -> str:
    """En del av koden. Storens id från mallen blir `STORENS_ID`, och inget annat får stå där."""
    if isinstance(del_, str):
        return del_
    assert del_ == {"Fn::GetAtt": [storens_logiska_id, "Id"]}
    return STORENS_ID


def _koden(mall: Template) -> str:
    storens_logiska_id = _storens_logiska_id(mall)
    delar = _kodens_delar(_funktionskoden(mall))
    return "".join(_som_text(del_, storens_logiska_id) for del_ in delar)


def _skriv_stubben(katalog: Path) -> None:
    modul = katalog / "node_modules" / "cloudfront"
    modul.mkdir(parents=True)
    paket = {"name": "cloudfront", "type": "module", "main": "index.js"}
    (modul / "package.json").write_text(json.dumps(paket), encoding="utf-8")
    (modul / "index.js").write_text(STUBBEN, encoding="utf-8")


def _skriv_funktionen(katalog: Path, mall: Template) -> Path:
    """Fyller katalogen med funktionen ur mallen, stubben och skriptet som kör funktionen."""
    _skriv_stubben(katalog)
    funktionen = _koden(mall) + "\nexport { handler };\n"
    (katalog / "omskrivning.mjs").write_text(funktionen, encoding="utf-8")
    (katalog / "kor.mjs").write_text(KORNINGEN, encoding="utf-8")
    return katalog


@pytest.fixture(scope="module", params=SAJTER)
def katalog(
    request: pytest.FixtureRequest,
    mallar: dict[str, Template],
    tmp_path_factory: pytest.TempPathFactory,
) -> Path:
    """Funktionen i produktionen och i testmiljön, för det som gäller båda."""
    return _skriv_funktionen(tmp_path_factory.mktemp(request.param), mallar[request.param])


@pytest.fixture(scope="module")
def produktionen(mallar: dict[str, Template], tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _skriv_funktionen(tmp_path_factory.mktemp("produktionen"), mallar["site"])


@pytest.fixture(scope="module")
def testmiljon(mallar: dict[str, Template], tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _skriv_funktionen(tmp_path_factory.mktemp("testmiljon"), mallar["test_site"])


@pytest.fixture(scope="module")
def sajt_med_andra_namn(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Produktionens sajtstack med en annan lista i `domaner` än den i infra/cdk.json."""
    steg = steg_for_produktion(["exempel.se", "gammal.exempel.se"], CERTIFIKAT, "lambda.zip")
    stack = SiteStack(
        cdk.App(),
        "Sajt",
        steg=steg,
        api_doman="api.exempel.se",
        env=cdk.Environment(account="111111111111", region="eu-north-1"),
    )
    return _skriv_funktionen(tmp_path_factory.mktemp("andra-namn"), Template.from_stack(stack))


def _parameter(varden: list[str]) -> dict[str, Any]:
    """En parameter i frågesträngen. En som upprepas har alla värdena i `multiValue`."""
    if len(varden) == 1:
        return {"value": varden[0]}
    return {"value": varden[0], "multiValue": [{"value": varde} for varde in varden]}


def _som_objekt(fragestrang: str) -> dict[str, Any]:
    """Frågesträngen som CloudFront lämnar den till funktionen, tom när den saknas."""
    varden: dict[str, list[str]] = {}
    for del_ in filter(None, fragestrang.split("&")):
        namn, _, varde = del_.partition("=")
        varden.setdefault(namn, []).append(varde)
    return {namn: _parameter(lista) for namn, lista in varden.items()}


def _kor(
    katalog: Path, uri: str, *, vard: str = SAJTENS_NAMN, fragestrang: str = ""
) -> dict[str, Any]:
    """Kör funktionen för adressen och returnerar svaret och anropen till storen."""
    begaran = {
        "method": "GET",
        "uri": uri,
        "querystring": _som_objekt(fragestrang),
        "headers": {"host": {"value": vard}},
    }
    miljo = {**os.environ, "NYCKLAR_I_STOREN": json.dumps(NYCKLAR_I_STOREN)}
    utdata = subprocess.run(
        ["node", "kor.mjs", json.dumps(begaran)],
        cwd=katalog,
        env=miljo,
        capture_output=True,
        text=True,
        check=True,
    )
    return dict(json.loads(utdata.stdout))


@pytest.mark.scenario("001", "us4_s7")
@pytest.mark.parametrize("uri", ["/dj/borta", "/dj/borta/", "/dj/borta/index.html"])
def test_us4_s7_en_forsvunnen_dj_sida_svarar_301_till_om_oss(katalog: Path, uri: str) -> None:
    svar = _kor(katalog, uri)["svar"]

    assert svar.get("statusCode") == 301, svar
    assert svar["headers"]["location"]["value"] == OM_OSS


@pytest.mark.parametrize("uri", ["/dj/stig/", "/dj/stig"])
def test_en_dj_sida_som_inte_finns_i_storen_skrivs_om_till_index_html(
    katalog: Path, uri: str
) -> None:
    svar = _kor(katalog, uri)["svar"]

    assert svar["uri"] == "/dj/stig/index.html"


def test_om_oss_laser_inte_storen(katalog: Path) -> None:
    resultat = _kor(katalog, OM_OSS)

    assert resultat["svar"]["uri"] == "/om-oss/index.html"
    assert resultat["lasta"] == []


def test_storen_oppnas_med_id_som_cdk_satter_in(katalog: Path) -> None:
    assert _kor(katalog, "/dj/stig/")["oppnade"] == [STORENS_ID]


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
    produktionen: Path, vard: str, uri: str
) -> None:
    svar = _kor(produktionen, uri, vard=vard)["svar"]

    assert _omdirigeringens_mal(svar) == f"https://djpiggvar.se{uri}"


@pytest.mark.scenario("001", "us6_s2")
@pytest.mark.parametrize("vard", GAMLA_NAMNEN)
def test_us6_s2_lanken_i_ett_aldre_mejl_behaller_fragestrangen(
    produktionen: Path, vard: str
) -> None:
    lanken = urlsplit(_lanken_i_ett_aldre_mejl())
    assert "starttid=21%3A30" in lanken.query
    assert lanken.query.count("tillval=") == 2

    svar = _kor(produktionen, lanken.path, vard=vard, fragestrang=lanken.query)["svar"]

    assert _omdirigeringens_mal(svar) == f"https://djpiggvar.se{lanken.path}?{lanken.query}"


@pytest.mark.scenario("001", "us6_s2")
@pytest.mark.parametrize("vard", GAMLA_NAMNEN)
def test_us6_s2_en_parameter_utan_varde_ar_kvar(produktionen: Path, vard: str) -> None:
    """`?kampanj` och `?kampanj=` betyder samma sak och ser likadana ut för funktionen."""
    svar = _kor(produktionen, "/brollop/", vard=vard, fragestrang="kampanj=&timmar=4")["svar"]

    assert _omdirigeringens_mal(svar) in {
        "https://djpiggvar.se/brollop/?kampanj=&timmar=4",
        "https://djpiggvar.se/brollop/?kampanj&timmar=4",
    }


@pytest.mark.scenario("001", "us6_s2")
@pytest.mark.parametrize("vard", GAMLA_NAMNEN)
def test_us6_s2_omdirigeringen_far_sparas_i_en_timme(produktionen: Path, vard: str) -> None:
    """Så att bytet går att backa (research R62 punkt 10)."""
    svar = _kor(produktionen, "/", vard=vard)["svar"]

    assert _omdirigeringens_mal(svar) == "https://djpiggvar.se/"
    assert EN_TIMME in svar["headers"]["cache-control"]["value"].replace(" ", "").split(",")


@pytest.mark.scenario("001", "us6_s2")
@pytest.mark.parametrize("vard", GAMLA_NAMNEN)
def test_us6_s2_en_forsvunnen_dj_sida_leds_forst_till_sajtens_namn_och_sedan_till_om_oss(
    produktionen: Path, vard: str
) -> None:
    """Ägarens beslut 2026-12-30: två omdirigeringar efter varandra."""
    forsta = _kor(produktionen, "/dj/borta/", vard=vard)["svar"]
    andra = _kor(produktionen, "/dj/borta/", vard=SAJTENS_NAMN)["svar"]

    assert _omdirigeringens_mal(forsta) == "https://djpiggvar.se/dj/borta/"
    assert _omdirigeringens_mal(andra) == OM_OSS


@pytest.mark.parametrize("vard", [SAJTENS_NAMN, CLOUDFRONTS_ADRESS])
def test_produktionens_ovriga_namn_omdirigeras_inte(produktionen: Path, vard: str) -> None:
    """Bara de två gamla namnen omdirigeras (research R62 punkt 9)."""
    svar = _kor(produktionen, "/pris-och-boka/", vard=vard, fragestrang="timmar=4")["svar"]

    assert svar.get("uri") == "/pris-och-boka/index.html", svar
    assert svar["querystring"] == {"timmar": {"value": "4"}}


@pytest.mark.parametrize("vard", [TESTMILJONS_NAMN, CLOUDFRONTS_ADRESS, *GAMLA_NAMNEN])
def test_testmiljon_omdirigerar_inget_namn(testmiljon: Path, vard: str) -> None:
    svar = _kor(testmiljon, "/pris-och-boka/", vard=vard)["svar"]

    assert svar.get("uri") == "/pris-och-boka/index.html", svar


def test_de_ovriga_namnen_i_domaner_leder_till_det_forsta(sajt_med_andra_namn: Path) -> None:
    """Första namnet i `domaner` är sajtens adress (ägarens beslut 2026-12-30)."""
    svar = _kor(sajt_med_andra_namn, "/om-oss/", vard="gammal.exempel.se")["svar"]

    assert _omdirigeringens_mal(svar) == "https://exempel.se/om-oss/"


@pytest.mark.parametrize("vard", ["exempel.se", *GAMLA_NAMNEN])
def test_ett_namn_som_ar_forst_eller_saknas_i_domaner_omdirigeras_inte(
    sajt_med_andra_namn: Path, vard: str
) -> None:
    svar = _kor(sajt_med_andra_namn, "/om-oss/", vard=vard)["svar"]

    assert svar.get("uri") == "/om-oss/index.html", svar
