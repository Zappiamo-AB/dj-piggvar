"""Funktionen "Omskrivning" i CloudFront, körd i Node mot en stubbe för `cloudfront` (T113,
US4-7, research R21).

Koden tas ur den syntetiserade mallen, så att testet prövar det som driftsätts, med det id
som CDK sätter in för KeyValueStore. Stubben svarar att en nyckel finns när den står i
`NYCKLAR_I_STOREN`, och antecknar vilken store som öppnas och vilka nycklar som läses.
"""

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest
from aws_cdk.assertions import Template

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
const svar = await handler({ request: { uri: process.argv[2], headers: {} } });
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


@pytest.fixture(scope="module", params=SAJTER)
def katalog(
    request: pytest.FixtureRequest,
    mallar: dict[str, Template],
    tmp_path_factory: pytest.TempPathFactory,
) -> Path:
    """En katalog med funktionen ur sajtens mall, stubben och skriptet som kör funktionen."""
    katalog = tmp_path_factory.mktemp(request.param)
    _skriv_stubben(katalog)
    funktionen = _koden(mallar[request.param]) + "\nexport { handler };\n"
    (katalog / "omskrivning.mjs").write_text(funktionen, encoding="utf-8")
    (katalog / "kor.mjs").write_text(KORNINGEN, encoding="utf-8")
    return katalog


def _kor(katalog: Path, uri: str) -> dict[str, Any]:
    """Kör funktionen för adressen och returnerar svaret och anropen till storen."""
    miljo = {**os.environ, "NYCKLAR_I_STOREN": json.dumps(NYCKLAR_I_STOREN)}
    utdata = subprocess.run(
        ["node", "kor.mjs", uri],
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
