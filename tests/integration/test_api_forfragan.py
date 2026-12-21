"""Kontraktstester för POST /api/forfragan (T062 och T219, contracts/api.openapi.yaml).

Lambda-hanteraren anropas med händelser i formatet från API Gateway HTTP API (payload 2.0).
Förfrågningar, dubblettnycklar och räknare ligger i DynamoDB-tabellen `djpiggvar`, som moto
låtsas vara (data-model §6). Mejlen skickas av en annan Lambda via DynamoDB Streams (research
R6), så "inget skickas" betyder här att ingen post `FORFRAGAN#` sparas.
"""

import base64
import json
import re
import tomllib
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import boto3
import pytest
import yaml
from boto3.dynamodb.types import TypeDeserializer
from moto import mock_aws

from djpiggvar.forfragningar import ReferensKrock
from djpiggvar.gemensamt.adaptrar.klocka import STOCKHOLM
from djpiggvar.ingangar import lambda_api
from djpiggvar.prissattning import Prisberakning, Prisforfragan, Prisforslag
from djpiggvar.webbplats.tillampning import pris_och_boka

PROJEKTROT = Path(__file__).resolve().parents[2]
KONTRAKT = PROJEKTROT / "specs/001-webbplats-pris-bokning/contracts"
SCHEMAN = yaml.safe_load((KONTRAKT / "api.openapi.yaml").read_text(encoding="utf-8"))["components"][
    "schemas"
]
SPRAK = tomllib.loads((PROJEKTROT / "content/sv/ui.toml").read_text(encoding="utf-8"))
STILMALLAR = (
    PROJEKTROT / "design-system/tokens.css",
    PROJEKTROT / "design-system/components/bundle.css",
    PROJEKTROT / "static/css/sajt.css",
)
JSON_TYPER: dict[str, type | tuple[type, ...]] = {
    "integer": int,
    "string": str,
    "boolean": bool,
    "array": list,
    "object": dict,
}
REFERENSMONSTER = re.compile(r"^DP-[0-9A-HJKMNP-TV-Z]{6}$")
FORMULAR = "application/x-www-form-urlencoded"
HEMLIGHET = "test-hemlighet-som-inte-anvands-i-drift"
SOKVAG = "/api/forfragan"
PRIS_OCH_BOKA = "/pris-och-boka/"

# Texterna ordagrant ur kontraktet och specen (T070, T219).
PRIS_ANDRAT_MEDDELANDE = "Priset har ändrats. Kontrollera det nya priset och skicka igen."
PRIS_ANDRAT_SIDA = "Priset har ändrats"
JA_KNAPP = "Ja, skicka den här också"
NEJ_LANK = "Nej, behåll den första"
ALLMANT_FEL = SPRAK["fel"]["allmant"]


def _eventdatum(dagar_extra: int = 0) -> str:
    """Ett datum ett par månader fram, med en dag i månaden som finns alla år."""
    forsta = (date.today() + timedelta(days=60)).replace(day=15)
    return (forsta + timedelta(days=dagar_extra)).isoformat()


GILTIG: dict[str, Any] = {
    "eventtyp": "privatfest",
    "datum": _eventdatum(),
    "starttid": "20:00",
    "timmar": 3,
    "postnummer": "582 22",
    "tillval": [],
    "namn": "Testa Testsson",
    "epost": "testa@exempel.se",
    "telefon": "070-123 45 67",
    "kundtyp": "privat",
    "adress": "Storgatan 1, Linköping",
    "samtycke": True,
}
"""En giltig förfrågan från en privatperson (fiktiv testdata, T019). Priset är 4 000 kr."""

SUMMA_GILTIG = 4000

FAKTURERING: dict[str, Any] = {
    "foretagsnamn": "Testbolaget AB",
    "organisationsnummer": "5566778899",
    "fakturaadress": "Box 1, 581 01 Linköping",
    "fakturareferens": "Projekt 42",
    "faktura_epost": "faktura@exempel.se",
}

MED_TILLVAL: dict[str, Any] = {**GILTIG, "tillval": ["toppar", "discoljus"]}
"""En giltig förfrågan med två tillval, som JSON."""

GILTIGT_FORMULAR: dict[str, Any] = {
    **MED_TILLVAL,
    "samtycke": "on",
    "visad_summa_inkl_moms": "",
}
"""Samma förfrågan som MED_TILLVAL, som formuläret utan JavaScript skickar den."""


@pytest.fixture(autouse=True)
def tabell(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Som i drift: tabellen `djpiggvar` (data-model §6), tom för varje test, och hemligheten
    som CloudFront skickar i en header (T177). Hanterarens cachade adaptrar töms, så att
    ingen klient eller räknare följer med från ett annat test."""
    monkeypatch.setenv(lambda_api.URSPRUNG, HEMLIGHET)
    with mock_aws():
        monkeypatch.setenv("AWS_DEFAULT_REGION", "eu-north-1")
        boto3.client("dynamodb").create_table(
            TableName="djpiggvar",
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        monkeypatch.setenv(lambda_api.TABELL, "djpiggvar")
        _tom_cache()
        yield "djpiggvar"
        _tom_cache()


def _tom_cache() -> None:
    for varde in vars(lambda_api).values():
        if callable(getattr(varde, "cache_clear", None)):
            varde.cache_clear()


# --- Hjälpfunktioner ------------------------------------------------------------------------


def _handelse(
    kropp: str, content_type: str = "application/json", ip: str = "198.51.100.10"
) -> dict[str, Any]:
    accept = "application/json" if content_type == "application/json" else "text/html"
    return {
        "version": "2.0",
        "rawPath": SOKVAG,
        "headers": {
            "content-type": content_type,
            "accept": accept,
            "cloudfront-viewer-address": f"{ip}:46532",
            lambda_api.URSPRUNGSHEADER: HEMLIGHET,
        },
        "requestContext": {"http": {"method": "POST", "path": SOKVAG}},
        "body": kropp,
        "isBase64Encoded": False,
    }


def _anropa_json(data: dict[str, Any], ip: str = "198.51.100.10") -> tuple[int, dict[str, Any]]:
    svar = lambda_api.hantera(_handelse(json.dumps(data), ip=ip), None)
    assert svar["headers"]["content-type"].startswith("application/json")
    return svar["statusCode"], json.loads(svar["body"])


def _anropa_formular(data: dict[str, Any]) -> dict[str, Any]:
    svar = lambda_api.hantera(_handelse(urlencode(data, doseq=True), FORMULAR), None)
    assert svar["headers"]["content-type"].startswith("text/html")
    return svar


def _foljer_schemat(varde: dict[str, Any], schema_namn: str) -> None:
    """Obligatoriska fält, typer, enum och const enligt kontraktets schema (en nivå djupt)."""
    schema = SCHEMAN[schema_namn]
    assert set(schema["required"]) <= set(varde), f"{schema_namn} saknar fält"
    for namn, egenskap in schema["properties"].items():
        if namn in varde:
            _foljer_egenskapen(varde[namn], egenskap, namn)


def _foljer_egenskapen(varde: object, egenskap: dict[str, Any], namn: str) -> None:
    """Ett fälts värde mot dess egenskap i schemat: const, typ och enum."""
    if "const" in egenskap:
        assert varde == egenskap["const"], namn
    if "type" in egenskap:
        _har_typen(varde, egenskap["type"], namn)
    if "enum" in egenskap:
        assert varde in egenskap["enum"], namn


def _har_typen(varde: object, typ: str | list[str], namn: str) -> None:
    """Typen eller en av typerna. `null` tillåter None."""
    typer = typ if isinstance(typ, list) else [typ]
    if varde is None:
        assert "null" in typer, namn
        return
    tillatna = tuple(JSON_TYPER[t] for t in typer if t != "null")
    assert isinstance(varde, tillatna), namn


def _ar_kvitto(kropp: dict[str, Any]) -> None:
    _foljer_schemat(kropp, "Kvitto")
    _foljer_schemat(kropp["prisforslag"], "Prisforslag")
    assert REFERENSMONSTER.fullmatch(kropp["referens"])


def _ar_mojlig_dubblett(kropp: dict[str, Any]) -> datetime:
    """Kontrollerar svaret och returnerar tiden för den första förfrågan."""
    _foljer_schemat(kropp, "MojligDubblett")
    assert REFERENSMONSTER.fullmatch(kropp["referens"])
    skapad = datetime.fromisoformat(kropp["skapad"])
    assert skapad.tzinfo is not None, "skapad är en date-time med tidszon"
    return skapad


def _poster(tabell: str) -> list[dict[str, Any]]:
    las = TypeDeserializer()
    poster = boto3.client("dynamodb").scan(TableName=tabell, ConsistentRead=True)["Items"]
    return [{namn: las.deserialize(varde) for namn, varde in post.items()} for post in poster]


def _forfragningar(tabell: str) -> dict[str, dict[str, Any]]:
    """De sparade förfrågningarna, per referens."""
    return {
        post["referens"]: post
        for post in _poster(tabell)
        if str(post["pk"]).startswith("FORFRAGAN#")
    }


def _ogonblicksbild(tabell: str) -> list[dict[str, Any]]:
    """Allt i tabellen, så att ett test kan se att inget sparades eller räknades."""
    return sorted(_poster(tabell), key=lambda post: str(post["pk"]))


def _rakna_utrakningarna(monkeypatch: pytest.MonkeyPatch) -> list[Prisforfragan]:
    """Varje prisförfrågan som Prissättning räknar ut under testet, i tur och ordning."""
    utrakningar: list[Prisforfragan] = []
    rakna_ut = Prisberakning.rakna_ut

    def raknande(sjalv: Prisberakning, forfragan: Prisforfragan) -> Prisforslag:
        utrakningar.append(forfragan)
        return rakna_ut(sjalv, forfragan)

    monkeypatch.setattr(Prisberakning, "rakna_ut", raknande)
    return utrakningar


def _klockslag(tid: datetime) -> str:
    """Tiden som besökaren läser den, i svensk tid: "14.03" (kontraktets exempel)."""
    return tid.astimezone(STOCKHOLM).strftime("%H.%M")


def _ar_noindex(html: str) -> bool:
    return '<meta name="robots" content="noindex">' in html and 'rel="canonical"' not in html


def _visar_texten(sida: str, text_id: str) -> None:
    """Sidan visar texten med `text_id` ur content/sv/ui.toml.

    Har texten platshållare (`{referens}`) prövas varje fast del för sig, eftersom
    värdena sätts in när sidan renderas.
    """
    nod: Any = SPRAK
    for del_ in text_id.split("."):
        assert isinstance(nod, dict), f"{text_id} saknas i content/sv/ui.toml"
        assert del_ in nod, f"{text_id} saknas i content/sv/ui.toml"
        nod = nod[del_]
    assert isinstance(nod, str), f"{text_id} är ingen text"
    text = " ".join(unescape(sida).split())
    for fast_del in re.split(r"\{[^}]*\}", nod):
        assert " ".join(fast_del.split()) in text, f"sidan visar inte {text_id}"


def _visas_i_mono(html: str, text: str) -> bool:
    """Sant om texten står ensam i ett element med en klass vars stil har `--font-mono`."""
    monster = rf'<\w+[^>]*class="([^"]*)"[^>]*>\s*{re.escape(text)}\s*<'
    stilar = "\n".join(fil.read_text(encoding="utf-8") for fil in STILMALLAR)
    for klasser in re.findall(monster, html):
        for klass in klasser.split():
            regel = rf"\.{re.escape(klass)}(?![\w-])[^{{}}]*\{{[^}}]*var\(--font-mono\)"
            if re.search(regel, stilar):
                return True
    return False


class _Sidan(HTMLParser):
    """Formuläret mot /api/forfragan på en sida: dolda fält och knappar, och sidans länkar."""

    def __init__(self) -> None:
        super().__init__()
        self.dolda: list[tuple[str, str]] = []
        self.knappar: list[str] = []
        self.lankar: list[tuple[str, str]] = []
        self.metod = ""
        self._i_formularet = False
        self._i_knapp = False
        self._lank: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attribut = {namn: varde or "" for namn, varde in attrs}
        if tag == "a":
            self._oppna_lank(attribut)
        elif tag == "form":
            self._oppna_formular(attribut)
        elif self._i_formularet:
            self._falt_i_formularet(tag, attribut)

    def _oppna_lank(self, attribut: dict[str, str]) -> None:
        self._lank = attribut.get("href", "")
        self.lankar.append((self._lank, ""))

    def _oppna_formular(self, attribut: dict[str, str]) -> None:
        """Bara formuläret mot /api/forfragan räknas."""
        if attribut.get("action") == SOKVAG:
            self._i_formularet = True
            self.metod = attribut.get("method", "").lower()

    def _falt_i_formularet(self, tag: str, attribut: dict[str, str]) -> None:
        if tag == "input":
            self._input(attribut)
        elif tag == "button":
            self._i_knapp = True
            self.knappar.append("")

    def _input(self, attribut: dict[str, str]) -> None:
        if attribut.get("type") == "hidden":
            self.dolda.append((attribut.get("name", ""), attribut.get("value", "")))
        elif attribut.get("type") == "submit":
            self.knappar.append(attribut.get("value", ""))

    def handle_endtag(self, tag: str) -> None:
        if tag == "form":
            self._i_formularet = False
        elif tag == "button":
            self._i_knapp = False
        elif tag == "a":
            self._lank = None

    def handle_data(self, data: str) -> None:
        if self._i_knapp:
            self.knappar[-1] += data
        if self._lank is not None:
            href, text = self.lankar[-1]
            self.lankar[-1] = (href, text + data)


def _las_sidan(html: str) -> _Sidan:
    sidan = _Sidan()
    sidan.feed(html)
    return sidan


def _ifyllda_par(data: dict[str, Any]) -> list[tuple[str, str]]:
    """Fälten som formuläret skickar, som par, utan tomma fält."""
    par: list[tuple[str, str]] = []
    for namn, varde in data.items():
        for del_ in varde if isinstance(varde, list) else [varde]:
            if str(del_) != "":
                par.append((namn, str(del_)))
    return sorted(par)


# --- 201 ------------------------------------------------------------------------------------


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_giltig_forfragan_ger_201_med_kvitto_och_sparas(tabell: str) -> None:
    status, kropp = _anropa_json(GILTIG)
    assert status == 201
    _ar_kvitto(kropp)
    assert kropp["prisforslag"]["summa_inkl_moms"] == SUMMA_GILTIG
    sparade = _forfragningar(tabell)
    assert list(sparade) == [kropp["referens"]]
    assert sparade[kropp["referens"]]["pk"] == f"FORFRAGAN#{kropp['referens']}"


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_formular_ger_tack_sidan_med_referensen_i_mono(tabell: str) -> None:
    svar = _anropa_formular(GILTIGT_FORMULAR)
    assert svar["statusCode"] == 201
    [referens] = _forfragningar(tabell)
    assert _visas_i_mono(svar["body"], referens), "referensnumret visas i mono"
    assert _ar_noindex(svar["body"]), "tack-sidan har noindex och ingen kanonisk URL"


@pytest.mark.scenario("001", "us2_s2")
def test_us2_s2_sparat_pris_ar_omraknat_pa_servern(tabell: str) -> None:
    """FR-014, research R10: beloppen från webbläsaren används aldrig som pris."""
    forfalskat = {
        **GILTIG,
        "summa_inkl_moms": 1,
        "prisforslag": {"summa_inkl_moms": 1, "rader": []},
    }
    status, kropp = _anropa_json(forfalskat)
    assert status == 201
    assert kropp["prisforslag"]["summa_inkl_moms"] == SUMMA_GILTIG
    sparad = _forfragningar(tabell)[kropp["referens"]]
    assert int(sparad["prisforslag"]["summa_inkl_moms"]) == SUMMA_GILTIG
    assert sparad["prisforslag"]["prisversion"] == kropp["prisforslag"]["prisversion"]


@pytest.mark.scenario("001", "us2_s2")
def test_us2_s2_samma_visade_summa_tas_emot() -> None:
    status, kropp = _anropa_json({**GILTIG, "visad_summa_inkl_moms": SUMMA_GILTIG})
    assert status == 201
    assert kropp["prisforslag"]["summa_inkl_moms"] == SUMMA_GILTIG


def test_fr019_radera_efter_ar_eventdatum_plus_12_manader(tabell: str) -> None:
    status, kropp = _anropa_json({**GILTIG, "radera_efter": 1})
    assert status == 201
    eventdatum = date.fromisoformat(GILTIG["datum"])
    ett_ar_senare = datetime(
        eventdatum.year + 1, eventdatum.month, eventdatum.day, tzinfo=STOCKHOLM
    )
    sparad = _forfragningar(tabell)[kropp["referens"]]
    assert int(sparad["radera_efter"]) == int(ett_ar_senare.timestamp())


def test_fr045_faktureringsuppgifter_sparas_for_foretag(tabell: str) -> None:
    status, kropp = _anropa_json({**GILTIG, "kundtyp": "foretag", **FAKTURERING})
    assert status == 201
    fakturering = _forfragningar(tabell)[kropp["referens"]]["fakturering"]
    assert fakturering["foretagsnamn"] == "Testbolaget AB"
    assert fakturering["organisationsnummer"] == "556677-8899"
    assert fakturering["fakturaadress"] == "Box 1, 581 01 Linköping"
    assert fakturering["fakturareferens"] == "Projekt 42"
    assert fakturering["faktura_epost"] == "faktura@exempel.se"


def test_fr045_faktureringsuppgifter_sparas_inte_for_privatperson(tabell: str) -> None:
    status, kropp = _anropa_json({**GILTIG, **FAKTURERING})
    assert status == 201
    assert "fakturering" not in _forfragningar(tabell)[kropp["referens"]]


# --- Klubb utan tillval (US2-15, FR-059) ----------------------------------------------------

KLUBB: dict[str, Any] = {"eventtyp": "klubb", "timmar": 4, "postnummer": "602 22"}
"""Klubb i Norrköping i 4 timmar, som i US1-14. Priset är 6 250 kr."""

SUMMA_KLUBB = 6250


def _klubben_sparades_utan_tillval(tabell: str) -> None:
    """Den enda sparade förfrågan är klubben, utan tillval och med priset för klubb."""
    [sparad] = _forfragningar(tabell).values()
    assert sparad["event"]["tillval"] == []
    assert [rad["typ"] for rad in sparad["prisforslag"]["rader"]] == [
        "grundpaket",
        "extra_timmar",
        "resa",
    ]
    assert int(sparad["prisforslag"]["summa_inkl_moms"]) == SUMMA_KLUBB


@pytest.mark.scenario("001", "us2_s15")
def test_us2_s15_tillval_for_klubb_sparas_inte(tabell: str) -> None:
    status, kropp = _anropa_json({**MED_TILLVAL, **KLUBB, "visad_summa_inkl_moms": SUMMA_KLUBB})
    assert status == 201
    _ar_kvitto(kropp)
    assert kropp["prisforslag"]["summa_inkl_moms"] == SUMMA_KLUBB
    assert sorted(kropp["prisforslag"]["ignorerade_tillval"]) == ["discoljus", "toppar"]
    _klubben_sparades_utan_tillval(tabell)


@pytest.mark.scenario("001", "us2_s15")
def test_us2_s15_formular_utan_javascript_sparar_klubb_utan_tillval(tabell: str) -> None:
    svar = _anropa_formular({**GILTIGT_FORMULAR, **KLUBB})
    assert svar["statusCode"] == 201
    _visar_texten(svar["body"], "tack.besked")
    _klubben_sparades_utan_tillval(tabell)


# --- Honeypot (US2-7) -----------------------------------------------------------------------


@pytest.mark.scenario("001", "us2_s7")
def test_us2_s7_honeypot_ger_201_med_kvitto_utan_att_nagot_sparas(tabell: str) -> None:
    """Ägarens beslut 2026-12-13 (T070): svaret har en nyskapad referens som inte sparas."""
    status, kropp = _anropa_json({**GILTIG, "webbplats": "https://spam.example"})
    assert status == 201
    _ar_kvitto(kropp)
    assert _poster(tabell) == [], "inget sparas, inget räknas och inget mejl skickas"


@pytest.mark.scenario("001", "us2_s7")
def test_us2_s7_kvittot_vid_honeypot_har_det_utraknade_priset() -> None:
    """Ägarens beslut 2026-12-13 (T223): priset räknas i användningsfallet före honeypot."""
    spam = {**GILTIG, "webbplats": "https://spam.example", "visad_summa_inkl_moms": 3500}
    status, kropp = _anropa_json(spam)
    assert status == 201
    assert kropp["prisforslag"]["summa_inkl_moms"] == SUMMA_GILTIG


@pytest.mark.scenario("001", "us2_s7")
def test_us2_s7_honeypot_med_ogiltigt_event_ger_422(tabell: str) -> None:
    """Ägarens beslut 2026-12-13 (T223): ett ogiltigt event ger 422 även vid honeypot."""
    spam = {**GILTIG, "postnummer": "000 00", "webbplats": "https://spam.example"}
    status, kropp = _anropa_json(spam)
    assert status == 422
    assert kropp["fel"] == {"postnummer": SPRAK["fel"]["postnummer_finns_inte"]}
    assert _poster(tabell) == []


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_tack_sidan_sager_att_det_ar_en_forfragan() -> None:
    """US2-1: bekräftelsen är en förfrågan, inte en bekräftad bokning (text-id `tack.besked`)."""
    svar = _anropa_formular(GILTIGT_FORMULAR)
    assert svar["statusCode"] == 201
    _visar_texten(svar["body"], "tack.besked")


@pytest.mark.scenario("001", "us2_s7")
def test_us2_s7_tack_sidan_vid_honeypot_sager_att_det_ar_en_forfragan() -> None:
    """US2-7: spam får samma tack-sida som ett lyckat inskick."""
    svar = _anropa_formular({**GILTIGT_FORMULAR, "webbplats": "https://spam.example"})
    assert svar["statusCode"] == 201
    _visar_texten(svar["body"], "tack.besked")


@pytest.mark.scenario("001", "us2_s7")
def test_us2_s7_honeypot_i_formular_ger_tack_sidan_utan_att_nagot_sparas(tabell: str) -> None:
    svar = _anropa_formular({**GILTIGT_FORMULAR, "webbplats": "https://spam.example"})
    assert svar["statusCode"] == 201
    referenser = set(re.findall(r"DP-[0-9A-HJKMNP-TV-Z]{6}", svar["body"]))
    assert len(referenser) == 1, "tack-sidan visar en nyskapad referens"
    assert _visas_i_mono(svar["body"], referenser.pop())
    assert _poster(tabell) == []


# --- 409 pris_andrat (research R10) ---------------------------------------------------------


def test_409_pris_andrat_med_nytt_prisforslag_och_inget_sparas(tabell: str) -> None:
    status, kropp = _anropa_json({**GILTIG, "visad_summa_inkl_moms": 3500})
    assert status == 409
    _foljer_schemat(kropp, "PrisAndrat")
    _foljer_schemat(kropp["prisforslag"], "Prisforslag")
    assert kropp["orsak"] == "pris_andrat"
    assert kropp["meddelande"] == PRIS_ANDRAT_MEDDELANDE
    assert kropp["prisforslag"]["summa_inkl_moms"] == SUMMA_GILTIG
    assert _forfragningar(tabell) == {}


def test_409_pris_andrat_foljt_av_nytt_inskick_ger_inte_fragan(tabell: str) -> None:
    """Research R5: ett 409 `pris_andrat` lämnar ingen dubblettnyckel efter sig."""
    assert _anropa_json({**GILTIG, "visad_summa_inkl_moms": 3500})[0] == 409
    status, kropp = _anropa_json({**GILTIG, "visad_summa_inkl_moms": SUMMA_GILTIG})
    assert status == 201
    assert list(_forfragningar(tabell)) == [kropp["referens"]]


def test_409_pris_andrat_i_formular_ger_pris_och_boka_med_det_nya_priset(tabell: str) -> None:
    svar = _anropa_formular({**GILTIG, "samtycke": "on", "visad_summa_inkl_moms": "3500"})
    assert svar["statusCode"] == 409
    assert PRIS_ANDRAT_SIDA in svar["body"]
    assert "4 000 kr" in svar["body"]
    assert _forfragningar(tabell) == {}


def test_mallen_visar_det_allmanna_felet_under_konstantens_nyckel(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T227: mallen läser felet genom `Kalkylatorlage`, inte under en egen nyckel, så att
    konstanten `ALLMANT` och mallen inte kan glida isär."""
    monkeypatch.setattr(pris_och_boka, "ALLMANT", "allmant")
    svar = _anropa_formular({**GILTIG, "samtycke": "on", "visad_summa_inkl_moms": "3500"})
    assert svar["statusCode"] == 409
    assert PRIS_ANDRAT_MEDDELANDE in svar["body"]


# --- 409 mojlig_dubblett (US2-9, FR-056, research R5) ---------------------------------------


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_omsandning_inom_10_minuter_ger_fragan_och_inget_sparas(tabell: str) -> None:
    fore = datetime.now(UTC)
    _, forsta = _anropa_json(GILTIG)
    efter = datetime.now(UTC)
    tabellen_fore = _ogonblicksbild(tabell)

    rattad = {**GILTIG, "telefon": "070-765 43 21", "kundtyp": "foretag", **FAKTURERING}
    status, kropp = _anropa_json(rattad)

    assert status == 409
    skapad = _ar_mojlig_dubblett(kropp)
    assert kropp["orsak"] == "mojlig_dubblett"
    assert kropp["referens"] == forsta["referens"]
    assert fore - timedelta(seconds=1) <= skapad <= efter + timedelta(seconds=1)
    assert kropp["meddelande"] == (
        f"Du skickade en förfrågan för samma event kl. {_klockslag(skapad)} "
        f"({forsta['referens']}). Vill du skicka den här också?"
    )
    assert _ogonblicksbild(tabell) == tabellen_fore, "inget sparas och inget räknas"


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_fragan_stalls_aven_nar_innehallet_ar_exakt_detsamma() -> None:
    _, forsta = _anropa_json(GILTIG)
    status, kropp = _anropa_json(GILTIG)
    assert status == 409
    assert kropp["orsak"] == "mojlig_dubblett"
    assert kropp["referens"] == forsta["referens"]


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_ja_med_skicka_igen_sparar_en_ny_forfragan_med_ny_referens(tabell: str) -> None:
    _, forsta = _anropa_json(GILTIG)
    assert _anropa_json(GILTIG)[0] == 409

    status, kropp = _anropa_json({**GILTIG, "skicka_igen": forsta["referens"]})

    assert status == 201
    _ar_kvitto(kropp)
    assert kropp["referens"] != forsta["referens"]
    assert set(_forfragningar(tabell)) == {forsta["referens"], kropp["referens"]}


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_andra_ja_med_samma_referens_ger_fragan_om_den_nya(tabell: str) -> None:
    """Dubbelklick på "Ja": det andra klicket får frågan om den nyss sparade (research R5)."""
    _, forsta = _anropa_json(GILTIG)
    _, andra = _anropa_json({**GILTIG, "skicka_igen": forsta["referens"]})

    status, kropp = _anropa_json({**GILTIG, "skicka_igen": forsta["referens"]})

    assert status == 409
    _ar_mojlig_dubblett(kropp)
    assert kropp["referens"] == andra["referens"]
    assert set(_forfragningar(tabell)) == {forsta["referens"], andra["referens"]}


def test_skicka_igen_med_en_annan_referens_ger_fragan() -> None:
    _, forsta = _anropa_json(GILTIG)
    status, kropp = _anropa_json({**GILTIG, "skicka_igen": "DP-7K3M9Q"})
    assert status == 409
    assert kropp["referens"] == forsta["referens"]


@pytest.mark.parametrize("varde", ["inte-en-referens", "dp-7k3m9q", "", 42, None])
def test_skicka_igen_utanfor_monstret_behandlas_som_om_faltet_saknades(varde: object) -> None:
    """Ägarens beslut 2026-12-13 (T070): inget valideringsfel, utan frågan som vanligt."""
    _, forsta = _anropa_json(GILTIG)
    status, kropp = _anropa_json({**GILTIG, "skicka_igen": varde})
    assert status == 409
    assert kropp["orsak"] == "mojlig_dubblett"
    assert kropp["referens"] == forsta["referens"]


def test_skicka_igen_utanfor_monstret_utan_dubblett_tas_emot() -> None:
    status, kropp = _anropa_json({**GILTIG, "skicka_igen": "inte-en-referens"})
    assert status == 201
    _ar_kvitto(kropp)


def test_nyckel_aldre_an_10_minuter_som_inte_ar_raderad_ger_inte_fragan(tabell: str) -> None:
    """TTL raderar oftast först inom ett par dygn, så nyckeln kan finnas kvar (research R5)."""
    _, forsta = _anropa_json(GILTIG)
    [nyckel] = [post for post in _poster(tabell) if str(post["pk"]).startswith("DUBBLETT#")]
    gammal = (datetime.now(UTC) - timedelta(minutes=11)).isoformat(timespec="microseconds")
    boto3.client("dynamodb").update_item(
        TableName=tabell,
        Key={"pk": {"S": nyckel["pk"]}},
        UpdateExpression="SET skapad = :gammal",
        ExpressionAttributeValues={":gammal": {"S": gammal}},
    )

    status, kropp = _anropa_json(GILTIG)

    assert status == 201
    assert kropp["referens"] != forsta["referens"]
    assert set(_forfragningar(tabell)) == {forsta["referens"], kropp["referens"]}


def test_mojlig_dubblett_raknas_inte_mot_begransningarna(tabell: str) -> None:
    """FR-056: omladdningar utan JavaScript förbrukar inte gränsen på 3 per e-post och dygn."""
    assert _anropa_json(GILTIG)[0] == 201
    for _ in range(6):
        assert _anropa_json(GILTIG)[0] == 409
    assert _anropa_json({**GILTIG, "datum": _eventdatum(1)})[0] == 201
    assert _anropa_json({**GILTIG, "datum": _eventdatum(2)})[0] == 201


# --- T219: sidan för möjlig dubblett utan JavaScript ----------------------------------------


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_sidan_for_mojlig_dubblett_ger_beskedet_att_den_forsta_galler() -> None:
    """US2-9: utan JavaScript är sidan själv beskedet (text-id `mojlig_dubblett.besked`)."""
    _anropa_json(MED_TILLVAL)
    svar = _anropa_formular(GILTIGT_FORMULAR)
    assert svar["statusCode"] == 409
    _visar_texten(svar["body"], "mojlig_dubblett.besked")


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_formular_ger_sidan_for_mojlig_dubblett(tabell: str) -> None:
    _, forsta = _anropa_json(MED_TILLVAL)
    skapad = datetime.fromisoformat(_anropa_json(MED_TILLVAL)[1]["skapad"])
    tabellen_fore = _ogonblicksbild(tabell)

    svar = _anropa_formular(GILTIGT_FORMULAR)

    assert svar["statusCode"] == 409
    html = svar["body"]
    assert _ar_noindex(html)
    assert _visas_i_mono(html, forsta["referens"]), "den första förfrågans referensnummer i mono"
    assert _klockslag(skapad) in html, "tiden för den första förfrågan"
    sidan = _las_sidan(html)
    assert sidan.metod == "post"
    assert [knapp.strip() for knapp in sidan.knappar] == [JA_KNAPP]
    assert (PRIS_OCH_BOKA, NEJ_LANK) in [(href, text.strip()) for href, text in sidan.lankar]
    assert _ogonblicksbild(tabell) == tabellen_fore


def test_t219_ja_knappens_formular_har_alla_falt_dolda_och_skicka_igen() -> None:
    _, forsta = _anropa_json(MED_TILLVAL)
    sidan = _las_sidan(_anropa_formular(GILTIGT_FORMULAR)["body"])
    dolda = [(namn, varde) for namn, varde in sidan.dolda if varde != ""]
    assert ("skicka_igen", forsta["referens"]) in dolda
    utan_skicka_igen = sorted(par for par in dolda if par[0] != "skicka_igen")
    assert utan_skicka_igen == _ifyllda_par(GILTIGT_FORMULAR)


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_ja_utan_javascript_sparar_en_ny_forfragan(tabell: str) -> None:
    """Knappen "Ja" skickar sidans formulär. Det ger tack-sidan med en ny referens."""
    forsta = _anropa_formular(GILTIGT_FORMULAR)
    assert forsta["statusCode"] == 201
    [forsta_referens] = _forfragningar(tabell)
    fragan = _las_sidan(_anropa_formular(GILTIGT_FORMULAR)["body"])

    svar = lambda_api.hantera(_handelse(urlencode(fragan.dolda), FORMULAR), None)

    assert svar["statusCode"] == 201
    [ny_referens] = set(_forfragningar(tabell)) - {forsta_referens}
    assert _visas_i_mono(svar["body"], ny_referens)
    assert _ar_noindex(svar["body"])


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_andra_klicket_pa_ja_utan_javascript_ger_fragan_om_den_nya(tabell: str) -> None:
    """Kantfallet i specen: dubbelklick på "Ja" utan JavaScript sparar bara en ny förfrågan."""
    _anropa_formular(GILTIGT_FORMULAR)
    fragan = _las_sidan(_anropa_formular(GILTIGT_FORMULAR)["body"])
    ja = _handelse(urlencode(fragan.dolda), FORMULAR)
    assert lambda_api.hantera(ja, None)["statusCode"] == 201
    sparade = set(_forfragningar(tabell))

    andra_klicket = lambda_api.hantera(ja, None)

    assert andra_klicket["statusCode"] == 409
    assert set(_forfragningar(tabell)) == sparade
    nya = {referens for referens in sparade if _visas_i_mono(andra_klicket["body"], referens)}
    assert len(nya) == 1, "frågan gäller den nyss sparade förfrågan"


# --- 422 (US2-5) ----------------------------------------------------------------------------


@pytest.mark.scenario("001", "us2_s5")
def test_us2_s5_falt_som_saknas_och_ogiltig_epost_ger_422_per_falt(tabell: str) -> None:
    data = {**GILTIG, "epost": "inte-en-adress"}
    del data["namn"]
    status, kropp = _anropa_json(data)
    assert status == 422
    _foljer_schemat(kropp, "Valideringsfel")
    assert kropp["fel"] == {
        "namn": SPRAK["fel"]["forfragan"]["namn"],
        "epost": SPRAK["fel"]["forfragan"]["epost"],
    }
    assert _poster(tabell) == [], "inget sparas och inget räknas"


@pytest.mark.scenario("001", "us2_s5")
def test_us2_s5_fel_i_eventet_anges_per_falt_med_prissattningens_texter() -> None:
    status, kropp = _anropa_json({**GILTIG, "postnummer": "000 00"})
    assert status == 422
    assert kropp["fel"] == {"postnummer": SPRAK["fel"]["postnummer_finns_inte"]}


@pytest.mark.scenario("001", "us2_s8")
def test_us2_s8_organisationsnummer_med_fel_format_och_fel_kontrollsiffra_ger_olika_texter() -> (
    None
):
    """T250 (R38 punkt 4): servern skiljer på formatet och kontrollsiffran."""
    foretag = {**GILTIG, "kundtyp": "foretag", "foretagsnamn": "Testbolaget AB"}
    foretag["fakturaadress"] = "Box 1, 581 01 Linköping"

    format_fel = _anropa_json({**foretag, "organisationsnummer": "55667788"})
    kontrollsiffra = _anropa_json({**foretag, "organisationsnummer": "556677-8890"})

    assert format_fel[0] == kontrollsiffra[0] == 422
    assert format_fel[1]["fel"] == {
        "organisationsnummer": SPRAK["fel"]["forfragan"]["organisationsnummer"]
    }
    assert kontrollsiffra[1]["fel"] == {
        "organisationsnummer": SPRAK["fel"]["forfragan"]["organisationsnummer_kontrollsiffra"]
    }
    assert SPRAK["fel"]["forfragan"]["organisationsnummer_kontrollsiffra"] == (
        "Kontrollera organisationsnumret"
    )
    assert "Kontrollera" not in SPRAK["fel"]["forfragan"]["organisationsnummer"]


@pytest.mark.scenario("001", "us2_s5")
def test_us2_s5_fel_i_eventet_sparar_och_raknar_inget(tabell: str) -> None:
    """T223: ett ogiltigt event stoppar före dubblettnyckeln och begränsningarna."""
    assert _anropa_json({**GILTIG, "postnummer": "000 00"})[0] == 422
    assert _poster(tabell) == [], "inget sparas och inget räknas"


@pytest.mark.parametrize(
    ("andring", "status"),
    [
        ({}, 201),
        ({"visad_summa_inkl_moms": 3500}, 409),
        ({"webbplats": "https://spam.example"}, 201),
    ],
    ids=["mottagen", "pris_andrat", "honeypot"],
)
def test_priset_raknas_ut_en_gang_per_forfragan(
    monkeypatch: pytest.MonkeyPatch, andring: dict[str, Any], status: int
) -> None:
    """T223: ingången räknar inte ut priset före användningsfallet."""
    utrakningar = _rakna_utrakningarna(monkeypatch)
    assert _anropa_json({**GILTIG, **andring})[0] == status
    assert len(utrakningar) == 1


@pytest.mark.scenario("001", "us2_s5")
def test_us2_s5_422_i_formular_ger_pris_och_boka_med_felen(tabell: str) -> None:
    svar = _anropa_formular({**GILTIGT_FORMULAR, "epost": "inte-en-adress"})
    assert svar["statusCode"] == 422
    assert SPRAK["fel"]["forfragan"]["epost"] in svar["body"]
    assert _forfragningar(tabell) == {}


# --- 429 (FR-018, research R7) --------------------------------------------------------------


def test_429_efter_3_forfragningar_per_epost_och_dygn(tabell: str) -> None:
    for dag in range(3):
        assert _anropa_json({**GILTIG, "datum": _eventdatum(dag)})[0] == 201
    status, kropp = _anropa_json({**GILTIG, "datum": _eventdatum(3)}, ip="203.0.113.7")
    assert status == 429
    _foljer_schemat(kropp, "Fel")
    assert len(_forfragningar(tabell)) == 3


def test_429_efter_5_forfragningar_per_ip_och_timme(tabell: str) -> None:
    for nummer in range(5):
        assert _anropa_json({**GILTIG, "epost": f"testa{nummer}@exempel.se"})[0] == 201
    status, kropp = _anropa_json({**GILTIG, "epost": "testa5@exempel.se"})
    assert status == 429
    _foljer_schemat(kropp, "Fel")
    assert len(_forfragningar(tabell)) == 5


def test_429_for_forfragan_har_en_egen_text_i_sprakfilen() -> None:
    """Ägarens beslut 2026-12-13 (T070): inte texten om att räkna ut priser."""
    for nummer in range(5):
        _anropa_json({**GILTIG, "epost": f"testa{nummer}@exempel.se"})
    _, kropp = _anropa_json({**GILTIG, "epost": "testa5@exempel.se"})
    assert kropp["meddelande"] == SPRAK["fel"]["for_manga_forfragningar"]


def test_429_i_formular_ger_pris_och_boka_med_felet() -> None:
    for nummer in range(5):
        _anropa_json({**GILTIG, "epost": f"testa{nummer}@exempel.se"})
    svar = _anropa_formular({**GILTIGT_FORMULAR, "epost": "testa5@exempel.se"})
    assert svar["statusCode"] == 429
    _, kropp = _anropa_json({**GILTIG, "epost": "testa6@exempel.se"})
    assert kropp["meddelande"] in svar["body"]


# --- 400, 403 och 503 -----------------------------------------------------------------------


def test_trasig_json_ger_400(tabell: str) -> None:
    svar = lambda_api.hantera(_handelse("{inte json"), None)
    assert svar["statusCode"] == 400
    _foljer_schemat(json.loads(svar["body"]), "Fel")
    assert _poster(tabell) == []


def test_json_som_inte_ar_ett_objekt_ger_400() -> None:
    assert lambda_api.hantera(_handelse("[1, 2]"), None)["statusCode"] == 400


@pytest.mark.parametrize(
    "kropp",
    [base64.b64encode(b"namn=\xff").decode(), "inte base64!"],
    ids=["ogiltig_utf8", "trasig_base64"],
)
def test_formular_som_inte_gar_att_avkoda_ger_400_som_html(kropp: str) -> None:
    handelse = _handelse(kropp, FORMULAR)
    handelse["isBase64Encoded"] = True
    svar = lambda_api.hantera(handelse, None)
    assert svar["statusCode"] == 400
    assert svar["headers"]["content-type"].startswith("text/html")
    assert ALLMANT_FEL in svar["body"]


def test_t177_anrop_utan_cloudfronts_header_ger_403_och_inget_sparas(tabell: str) -> None:
    handelse = _handelse(json.dumps(GILTIG))
    del handelse["headers"][lambda_api.URSPRUNGSHEADER]
    svar = lambda_api.hantera(handelse, None)
    assert svar["statusCode"] == 403
    _foljer_schemat(json.loads(svar["body"]), "Fel")
    assert _poster(tabell) == []


def test_t177_lokalt_utan_tabell_och_hemlighet_tas_forfragan_emot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Den lokala servern har ingen CloudFront och ingen tabell, och sparar i minnet."""
    monkeypatch.delenv(lambda_api.URSPRUNG)
    monkeypatch.delenv(lambda_api.TABELL)
    _tom_cache()
    handelse = _handelse(json.dumps(GILTIG))
    del handelse["headers"][lambda_api.URSPRUNGSHEADER]
    assert lambda_api.hantera(handelse, None)["statusCode"] == 201
    assert lambda_api.hantera(handelse, None)["statusCode"] == 409


def test_503_nar_dynamodb_inte_svarar(tabell: str) -> None:
    """Ägarens beslut 2026-12-13: stoppa hellre än släppa igenom (research R7)."""
    boto3.client("dynamodb").delete_table(TableName=tabell)
    status, kropp = _anropa_json(GILTIG)
    assert status == 503
    _foljer_schemat(kropp, "Fel")
    svar = _anropa_formular(GILTIGT_FORMULAR)
    assert svar["statusCode"] == 503
    assert ALLMANT_FEL in svar["body"]


def test_503_vid_referenskrock(monkeypatch: pytest.MonkeyPatch, tabell: str) -> None:
    """Kontraktet (förgranskningen av #92): fem krockar i rad ger 503, inte ett ohanterat fel."""

    def krockar(*_: object) -> None:
        raise ReferensKrock("Ingen ledig referens efter 5 försök.")

    monkeypatch.setattr(lambda_api, "ta_emot_forfragan", krockar)
    status, kropp = _anropa_json(GILTIG)
    assert status == 503
    _foljer_schemat(kropp, "Fel")
    svar = _anropa_formular(GILTIGT_FORMULAR)
    assert svar["statusCode"] == 503
    assert ALLMANT_FEL in svar["body"]
    assert _forfragningar(tabell) == {}
