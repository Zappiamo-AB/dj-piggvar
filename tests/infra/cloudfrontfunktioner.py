"""Hjälp för testerna av funktionerna i CloudFront, körda i Node (research R63).

Koden tas ur den syntetiserade mallen, via beteendet och händelsen som funktionen är kopplad till,
så att testerna prövar det som driftsätts och inte beror på funktionernas namn. Händelserna har
samma form som i CloudFront (AWS, *CloudFront Functions event structure*): headernas namn har små
bokstäver, och värdet står i `value`.

`request.rawQueryString()` ger frågesträngen oförändrad (AWS, *General helper methods*): utan
`?`, tom när bara `?` finns och `undefined` när den saknas.
"""

import json
import subprocess
from typing import Any

from aws_cdk.assertions import Template

SIDORNA = "*"
"""Standardbeteendet, som svarar för allt som inget annat beteende tar."""
API_T = "/api/*"
PA_ANROPET = "viewer-request"
PA_SVARET = "viewer-response"
SAJTENS_NAMN = "djpiggvar.se"
BESOKARENS_IP = "203.0.113.7"

KORNINGEN = """
const provadHandelse = HANDELSEN;
const provadFragestrang = FRAGESTRANGEN;
provadHandelse.request.rawQueryString = () => provadFragestrang;
console.log(JSON.stringify(await handler(provadHandelse)));
"""


def distributionen(mall: Template) -> dict[str, Any]:
    """Konfigurationen för stackens enda distribution."""
    (resurs,) = mall.find_resources("AWS::CloudFront::Distribution").values()
    return dict(resurs["Properties"]["DistributionConfig"])


def beteenden(mall: Template) -> dict[str, dict[str, Any]]:
    """Distributionens alla beteenden efter sökvägen, med standardbeteendet som `SIDORNA`."""
    konfiguration = distributionen(mall)
    ovriga = {b["PathPattern"]: b for b in konfiguration.get("CacheBehaviors", [])}
    return {SIDORNA: konfiguration["DefaultCacheBehavior"], **ovriga}


def kopplingar(mall: Template, sokvag: str) -> dict[str, Any]:
    """Funktionens ARN för varje händelse i beteendet. CloudFront tillåter en per händelse."""
    funktioner = beteenden(mall)[sokvag].get("FunctionAssociations", [])
    return {koppling["EventType"]: koppling["FunctionARN"] for koppling in funktioner}


def funktionens_kod(mall: Template, sokvag: str, handelsetyp: str) -> str:
    """Koden för funktionen som beteendet kör vid händelsen."""
    kopplade = kopplingar(mall, sokvag)
    assert handelsetyp in kopplade, f"beteendet {sokvag} har ingen funktion på {handelsetyp}"
    logiskt_id = kopplade[handelsetyp]["Fn::GetAtt"][0]
    funktion = mall.find_resources("AWS::CloudFront::Function")[logiskt_id]
    kod = funktion["Properties"]["FunctionCode"]
    assert isinstance(kod, str), "koden hämtar ett värde från en annan resurs i stacken"
    return kod


def begaran(
    uri: str, *, vard: str = SAJTENS_NAMN, metod: str = "GET", headers: dict[str, str] | None = None
) -> dict[str, Any]:
    """Besökarens anrop som objektet `event.request`, utan frågesträng."""
    alla = {"host": vard, **(headers or {})}
    return {
        "method": metod,
        "uri": uri,
        "querystring": {},
        "headers": som_headers(alla),
        "cookies": {},
    }


def som_headers(headers: dict[str, str]) -> dict[str, dict[str, str]]:
    return {namn: {"value": varde} for namn, varde in headers.items()}


def _kor(kod: str, handelse: dict[str, Any], fragestrang: str | None) -> dict[str, Any]:
    """Kör funktionen i Node och returnerar det som den lämnar till CloudFront."""
    ra = "undefined" if fragestrang is None else json.dumps(fragestrang)
    korningen = KORNINGEN.replace("FRAGESTRANGEN", ra).replace("HANDELSEN", json.dumps(handelse))
    resultat = subprocess.run(
        ["node", "--input-type=module", "-"],
        input=kod + korningen,
        capture_output=True,
        text=True,
        check=False,
    )
    assert resultat.returncode == 0, resultat.stderr
    return dict(json.loads(resultat.stdout))


def kor_pa_anropet(
    mall: Template, sokvag: str, request: dict[str, Any], *, ip: str = BESOKARENS_IP
) -> dict[str, Any]:
    """Funktionen på anropet. Den lämnar ett anrop (`uri`) eller ett svar (`statusCode`)."""
    handelse = {"viewer": {"ip": ip}, "request": request}
    return _kor(funktionens_kod(mall, sokvag, PA_ANROPET), handelse, None)


def kor_pa_anropet_till_sidorna(
    mall: Template, request: dict[str, Any], fragestrang: str | None
) -> dict[str, Any]:
    """Som `kor_pa_anropet`, för en sida och med frågesträngen som besökaren skickade."""
    handelse = {"viewer": {"ip": BESOKARENS_IP}, "request": request}
    return _kor(funktionens_kod(mall, SIDORNA, PA_ANROPET), handelse, fragestrang)


def sidans_svar(mall: Template, headers_fran_s3: dict[str, str]) -> dict[str, Any]:
    """Svaret till besökaren när S3 har svarat 200 med de här headers."""
    handelse = {
        "viewer": {"ip": BESOKARENS_IP},
        "request": begaran("/index.html"),
        "response": {
            "statusCode": 200,
            "statusDescription": "OK",
            "headers": som_headers(headers_fran_s3),
            "cookies": {},
        },
    }
    return _kor(funktionens_kod(mall, SIDORNA, PA_SVARET), handelse, None)
