"""`scripts/ladda_testinnehall.py` laddar upp testinnehållet i `tests/data/innehall` till
testprojektets dataset i Sanity, så att hela sajten kan byggas med `INNEHALL=sanity` mot
testprojektet (T375, T158, contracts/innehallsmodell.md).

Skriptets delar som testerna använder:

- `sanity_dokument(katalog)` gör om ögonblicksbilden till dokument i Sanitys format.
- `main()` läser `SANITY_PROJEKT_ID` och `SANITY_TEST_TOKEN` och skriver dokumenten med
  `createOrReplace` till datasetet `production` i testprojektet. Det returnerar 0 när allt gick
  bra och något annat vid fel.

Id:t kommer ur testdatan: det fasta id:t där kontraktet anger ett, typens namn för enskilda
dokument och annars `<typ>-<slug eller tillval_id>`, för `fraga` `fraga-<löpnummer>`.
`_updatedAt` sätts av Sanity, så dokumenten har inget datum. Skriptet anropar
`urllib.request.urlopen`, som testerna byter mot ett låtsat anrop, så inget når Sanity.

Bilderna laddas upp med Sanitys assets-API, `POST .../assets/images/production` med samma
token, och dokumenten pekar på tillgången som svaret ger (T383 (b), ägarens beslut 2026-12-28):
`{_type: image, asset: {_type: reference, _ref}, alt}`. Uppladdningen tar den största varianten
som finns i `static/bilder`, `start-hero-2400.jpg` för startsidans bild och `dj-stig-640.jpg`
för DJ Stigs foto. Det låtsade assets-API:t svarar med en tillgång vars id har filens SHA-1.

Skriptet läser först dokumenten som finns i testprojektet, med Sanitys query-API, och skriver
bara dem som saknas eller skiljer sig från testinnehållet (T403, research R19, ändring
2026-12-29). Det låtsade testprojektet är tomt om testet inte fyller det med `fyllt_projekt`.
"""

import hashlib
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from email.message import Message
from pathlib import Path
from typing import Any

import pytest

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "scripts"))

import ladda_testinnehall as skript  # noqa: E402

DATA = ROT / "tests" / "data" / "innehall"
PROJEKT = "abc123xy"
TOKEN = "hemlig-testtoken"
MUTATE = re.compile(r"/v\d{4}-\d{2}-\d{2}/data/mutate/production")
QUERY = re.compile(r"/v\d{4}-\d{2}-\d{2}/data/query/production")
ASSETS = re.compile(r"/v\d{4}-\d{2}-\d{2}/assets/images/production")
BILDERNA = ROT / "static" / "bilder"
UPPLADDADE = {"start-hero": "start-hero-2400.jpg", "dj-stig": "dj-stig-640.jpg"}
"""Bildens namn i ögonblicksbilden och den största varianten som finns, som laddas upp."""

FASTA_ID = {
    "start": "sida",
    "om-oss": "sida",
    "utrustning": "sida",
    "vanliga-fragor": "sida",
    "pris-och-boka": "sida",
    "kontakt": "sida",
    "integritet": "sida",
    "brollop": "eventtyp",
    "foretagsfest": "eventtyp",
    "fodelsedag": "eventtyp",
    "student": "eventtyp",
    "klubb": "eventtyp",
    "privatfest": "eventtyp",
    "linkoping-och-ostergotland": "omrade",
    "goteborgsregionen": "omrade",
}
"""Dokumenten med fasta id i kontraktet (`sida`, `eventtyp` och `omrade`) och deras typ."""

ENSKILDA = {"installningar": "installningar", "bokningsvillkor": "bokningsvillkor"}
"""Enskilda dokument har typens namn som id. Ögonblicksbilden har ingen `fakta`."""

OVRIGA_ID = {
    "dj-stig": "dj",
    "tillval_text-grundpaket": "tillval_text",
    "tillval_text-toppar": "tillval_text",
    "tillval_text-baslada": "tillval_text",
    "tillval_text-discoljus": "tillval_text",
    "tillval_text-stroboskop": "tillval_text",
    "tillval_text-mikrofon": "tillval_text",
    "tillval_text-mixer": "tillval_text",
    "tillval_text-silent_disco": "tillval_text",
    "tillval_text-rokmaskin": "tillval_text",
}
"""`<typ>-<slug eller tillval_id>` för dokumenten i ögonblicksbilden."""

FRAGOR_I_OGONBLICKSBILDEN = 15
FRAGANS_ID = re.compile(r"fraga-\d+")

SANITYS_EGNA_FALT = {
    "_rev": "k3Jd8sLq0aZ",
    "_createdAt": "2026-12-28T09:00:00Z",
    "_updatedAt": "2026-12-29T07:30:00Z",
    "_system": {"base": {"id": "start", "rev": "a1B2c3"}},
}
"""Fälten som Sanity sätter själv, och som därför inte är en skillnad. Alla fält som börjar med
understreck räknas dit, utom `_id` och `_type`, så `_system` står för dem som skriptet inte
nämner."""


MUTATE_SVAR = {"transactionId": "t1", "results": []}


def _tillgangens_id(innehall: bytes) -> str:
    """Id:t som det låtsade assets-API:t ger en uppladdad bild."""
    return f"image-{_kontrollsumma(innehall)}-1x1-jpg"


@dataclass
class Svar:
    """Svaret från något av Sanitys API:er, med det som `urlopen` brukar ge."""

    kropp: dict[str, Any] = field(default_factory=lambda: dict(MUTATE_SVAR))
    status: int = 200

    def getcode(self) -> int:
        return self.status

    def read(self) -> bytes:
        return json.dumps(self.kropp).encode()

    def __enter__(self) -> "Svar":
        return self

    def __exit__(self, *_: object) -> None:
        return None


@dataclass
class LatsatNat:
    """Byter ut `urllib.request.urlopen`: sparar varje anrop och svarar, eller kastar `fel` i
    anropen till API:t `fel_i`. En läsning får `dokument`, som är testprojektets innehåll."""

    fel: Exception | None = None
    fel_i: re.Pattern[str] = MUTATE
    dokument: dict[str, dict[str, Any]] = field(default_factory=dict)
    anrop: list[urllib.request.Request] = field(default_factory=list)

    def __call__(self, forfragan: str | urllib.request.Request, **_: Any) -> Svar:
        if isinstance(forfragan, str):
            forfragan = urllib.request.Request(forfragan)
        self.anrop.append(forfragan)
        if self.fel is not None and _gar_till(self.fel_i, forfragan):
            raise self.fel
        return self._svar(forfragan)

    def _svar(self, forfragan: urllib.request.Request) -> Svar:
        if _gar_till(QUERY, forfragan):
            return Svar({"result": list(self.dokument.values())})
        if _gar_till(ASSETS, forfragan):
            return Svar({"document": {"_id": _tillgangens_id(_bildens_innehall(forfragan))}})
        return Svar()

    def anropen_till(self, api: re.Pattern[str]) -> list[urllib.request.Request]:
        return [anrop for anrop in self.anrop if _gar_till(api, anrop)]

    def mutationer(self) -> list[dict[str, Any]]:
        """Alla mutationer i alla anrop till mutate-API:t, i den ordning de skickades."""
        mutate = self.anropen_till(MUTATE)
        return [mutation for anrop in mutate for mutation in _kropp(anrop)["mutations"]]

    def uppladdningar(self) -> list[urllib.request.Request]:
        return self.anropen_till(ASSETS)


def _gar_till(api: re.Pattern[str], anrop: urllib.request.Request) -> bool:
    return bool(api.fullmatch(urllib.parse.urlsplit(anrop.full_url).path))


def _bildens_innehall(anrop: urllib.request.Request) -> bytes:
    assert isinstance(anrop.data, bytes), "uppladdningen saknar bildens innehåll"
    return anrop.data


def _kropp(anrop: urllib.request.Request) -> dict[str, Any]:
    assert isinstance(anrop.data, bytes), "anropet till Sanity saknar en kropp"
    return dict(json.loads(anrop.data))


@pytest.fixture
def nat(monkeypatch: pytest.MonkeyPatch) -> LatsatNat:
    latsat = LatsatNat()
    monkeypatch.setattr(urllib.request, "urlopen", latsat)
    return latsat


@pytest.fixture
def miljo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SANITY_PROJEKT_ID", PROJEKT)
    monkeypatch.setenv("SANITY_TEST_TOKEN", TOKEN)


def _dokumenten() -> dict[str, dict[str, Any]]:
    return {dokument["_id"]: dokument for dokument in skript.sanity_dokument(DATA)}


def _snapshot(filnamn: str) -> Any:
    return json.loads((DATA / f"{filnamn}.json").read_text(encoding="utf-8"))


def _skickade_dokument(nat: LatsatNat) -> list[dict[str, Any]]:
    return [mutation["createOrReplace"] for mutation in nat.mutationer()]


@pytest.mark.parametrize(("id_", "typ"), {**FASTA_ID, **ENSKILDA, **OVRIGA_ID}.items())
def test_dokumentet_har_id_och_typ_ur_testdatan(id_: str, typ: str) -> None:
    dokumenten = _dokumenten()

    assert id_ in dokumenten, sorted(dokumenten)
    assert dokumenten[id_]["_type"] == typ


def test_fragorna_har_id_med_lopnummer() -> None:
    fragor = [d["_id"] for d in _dokumenten().values() if d["_type"] == "fraga"]

    assert len(fragor) == FRAGOR_I_OGONBLICKSBILDEN
    assert [id_ for id_ in fragor if not FRAGANS_ID.fullmatch(id_)] == []


def test_det_finns_inga_andra_dokument() -> None:
    antal_med_namngivet_id = len(FASTA_ID) + len(ENSKILDA) + len(OVRIGA_ID)

    assert len(_dokumenten()) == antal_med_namngivet_id + FRAGOR_I_OGONBLICKSBILDEN


def test_inget_dokument_har_ett_datum() -> None:
    """`_updatedAt` sätts av Sanity, och `uppdaterad` finns bara i ögonblicksbilden."""
    med_datum = [
        id_
        for id_, dokument in _dokumenten().items()
        if "_updatedAt" in dokument or "uppdaterad" in dokument
    ]

    assert med_datum == []


def test_sidans_sprakfalt_har_testdatans_svenska_text() -> None:
    start = next(sida for sida in _snapshot("sida") if sida["id"] == "start")

    dokument = _dokumenten()["start"]

    assert dokument["titel"]["sv"] == start["titel"]["sv"]
    assert dokument["beskrivning"]["sv"] == start["beskrivning"]["sv"]


def test_djns_slug_ar_en_sanity_slug() -> None:
    assert _dokumenten()["dj-stig"]["slug"]["current"] == "stig"


def test_djns_eventtyper_ar_referenser_till_eventtyperna() -> None:
    (stig,) = _snapshot("dj")

    referenser = _dokumenten()["dj-stig"]["eventtyper"]

    assert [referens["_ref"] for referens in referenser] == stig["eventtyper"]


def test_fragans_omraden_ar_referenser_till_omradena() -> None:
    fragor = [d for d in _dokumenten().values() if d["_type"] == "fraga" and d.get("omraden")]

    assert len(fragor) == 1
    assert [referens["_ref"] for referens in fragor[0]["omraden"]] == [
        "linkoping-och-ostergotland",
        "goteborgsregionen",
    ]


@pytest.mark.usefixtures("miljo")
def test_skriptet_skriver_till_testprojektets_dataset_med_token(nat: LatsatNat) -> None:
    """Läsningen går till samma dataset med samma token, men med GET (T403)."""
    assert skript.main([]) == 0

    assert nat.anropen_till(MUTATE), "skriptet skrev inget till Sanity"
    for anrop in nat.anrop:
        adress = urllib.parse.urlsplit(anrop.full_url)
        assert anrop.get_method() == ("GET" if _gar_till(QUERY, anrop) else "POST")
        assert adress.scheme == "https"
        assert adress.hostname == f"{PROJEKT}.api.sanity.io"
        assert any(api.fullmatch(adress.path) for api in (QUERY, MUTATE, ASSETS)), adress.path
        assert anrop.get_header("Authorization") == f"Bearer {TOKEN}"


@pytest.mark.usefixtures("miljo")
def test_skriptet_skriver_varje_dokument_med_create_or_replace(nat: LatsatNat) -> None:
    skript.main([])

    andra_slag = [m for m in nat.mutationer() if list(m) != ["createOrReplace"]]

    assert andra_slag == []
    assert sorted(d["_id"] for d in _skickade_dokument(nat)) == sorted(_dokumenten())


@pytest.mark.usefixtures("miljo")
def test_skriptet_ror_inte_testdokument(nat: LatsatNat) -> None:
    """Testdokumenten har prefixet `test-` och tas bort av testerna själva (T157)."""
    skript.main([])

    assert [d["_id"] for d in _skickade_dokument(nat) if d["_id"].startswith("test-")] == []


@pytest.mark.usefixtures("miljo")
def test_tva_korningar_skriver_samma_dokument(nat: LatsatNat) -> None:
    """Samma id och samma innehåll varje gång, så att en ny körning inte skapar dubbletter."""
    skript.main([])
    forsta = nat.mutationer()
    nat.anrop.clear()

    skript.main([])

    assert nat.mutationer() == forsta


@pytest.mark.parametrize("variabel", ["SANITY_PROJEKT_ID", "SANITY_TEST_TOKEN"])
@pytest.mark.usefixtures("miljo")
def test_utan_miljovariabeln_avbryts_skriptet_och_namner_den(
    variabel: str,
    nat: LatsatNat,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv(variabel)

    assert skript.main([]) != 0

    assert variabel in capsys.readouterr().err
    assert nat.anrop == []


@pytest.mark.usefixtures("miljo")
def test_ett_fel_fran_sanity_ger_en_annan_slutstatus_an_noll(
    nat: LatsatNat, capsys: pytest.CaptureFixture[str]
) -> None:
    nat.fel = urllib.error.HTTPError("https://sanity.io", 403, "Forbidden", Message(), None)

    assert skript.main([]) != 0

    assert "403" in capsys.readouterr().err


@pytest.mark.usefixtures("miljo")
def test_nar_sanity_inte_gar_att_na_avbryts_skriptet_och_namner_orsaken(
    nat: LatsatNat, capsys: pytest.CaptureFixture[str]
) -> None:
    nat.fel = urllib.error.URLError("nodename nor servname provided")

    assert skript.main([]) != 0

    assert "nodename nor servname provided" in capsys.readouterr().err


# --- Rik text som block (contracts/innehallsmodell.md, *Begränsad rik text*) ----------------


def _blockens_text(block: list[dict[str, Any]]) -> list[str]:
    return ["".join(spann["text"] for spann in blocket["children"]) for blocket in block]


@pytest.mark.parametrize(
    ("html", "stycken"),
    [
        pytest.param("<p>Första.</p>\n  <p>Andra.</p>\n", ["Första.", "Andra."], id="stycken"),
        pytest.param("<ul>\n  <li>Ett</li>\n  <li>Två</li>\n</ul>", ["Ett", "Två"], id="lista"),
    ],
)
def test_blanksteg_mellan_blocken_blir_inga_egna_block(html: str, stycken: list[str]) -> None:
    assert _blockens_text(skript.block_ur_html(html)) == stycken


# --- Bilderna (T383 (b), ägarens beslut 2026-12-28) ------------------------------------------


def _kontrollsumma(innehall: bytes) -> str:
    return hashlib.sha1(innehall).hexdigest()


def _uppladdade_filer(nat: LatsatNat) -> list[str]:
    """Kontrollsumman för varje uppladdad bild, så att ett fel visar korta värden."""
    return [_kontrollsumma(_bildens_innehall(anrop)) for anrop in nat.uppladdningar()]


def _bildfaltet(fil: str, alt: dict[str, str]) -> dict[str, Any]:
    """Bildfältet som pekar på tillgången som uppladdningen av filen gav."""
    tillgang = _tillgangens_id((BILDERNA / fil).read_bytes())
    return {"_type": "image", "asset": {"_type": "reference", "_ref": tillgang}, "alt": alt}


def _skickat_dokument(nat: LatsatNat, id_: str) -> dict[str, Any]:
    return next(d for d in _skickade_dokument(nat) if d["_id"] == id_)


@pytest.mark.usefixtures("miljo")
def test_skriptet_laddar_upp_bilderna_med_assets_api(nat: LatsatNat) -> None:
    skript.main([])

    assert len(nat.uppladdningar()) == len(UPPLADDADE)
    for anrop in nat.uppladdningar():
        assert anrop.get_method() == "POST"
        assert anrop.get_header("Authorization") == f"Bearer {TOKEN}"


@pytest.mark.parametrize("fil", UPPLADDADE.values())
@pytest.mark.usefixtures("miljo")
def test_skriptet_laddar_upp_den_storsta_varianten_av_bilden(fil: str, nat: LatsatNat) -> None:
    skript.main([])

    assert _kontrollsumma((BILDERNA / fil).read_bytes()) in _uppladdade_filer(nat)


@pytest.mark.usefixtures("miljo")
def test_startsidans_bild_pekar_pa_den_uppladdade_tillgangen(nat: LatsatNat) -> None:
    start = next(sida for sida in _snapshot("sida") if sida["id"] == "start")

    skript.main([])

    bild = _skickat_dokument(nat, "start").get("bild")
    assert bild == _bildfaltet(UPPLADDADE["start-hero"], start["bild"]["alt"])


@pytest.mark.usefixtures("miljo")
def test_djns_foto_pekar_pa_den_uppladdade_tillgangen(nat: LatsatNat) -> None:
    (stig,) = _snapshot("dj")

    skript.main([])

    foto = _skickat_dokument(nat, "dj-stig").get("foto")
    assert foto == _bildfaltet(UPPLADDADE["dj-stig"], stig["foto"]["alt"])


# --- Bara det som är ändrat skrivs (T403, research R19, ändring 2026-12-29) -------------------


def _uppladdat_bildfalt(bild: dict[str, Any]) -> dict[str, Any]:
    return _bildfaltet(UPPLADDADE[bild["fil"]], bild["alt"])


def _testinnehallet() -> dict[str, dict[str, Any]]:
    """Testinnehållets dokument med bilderna, som skriptet skriver dem."""
    dokumenten = skript.sanity_dokument(DATA, _uppladdat_bildfalt)
    return {dokument["_id"]: dokument for dokument in dokumenten}


@pytest.fixture
def fyllt_projekt(nat: LatsatNat) -> LatsatNat:
    """Testprojektet har redan hela testinnehållet, med fälten som Sanity sätter själv."""
    nat.dokument = {
        id_: {**dokument, **SANITYS_EGNA_FALT} for id_, dokument in _testinnehallet().items()
    }
    return nat


def _byt_titeln(projektet: dict[str, dict[str, Any]]) -> None:
    projektet["start"]["titel"] = {"sv": "En äldre titel"}


def _ta_bort_titeln(projektet: dict[str, dict[str, Any]]) -> None:
    del projektet["start"]["titel"]


def _lagg_till_ett_falt(projektet: dict[str, dict[str, Any]]) -> None:
    projektet["start"]["borttaget_falt"] = "Finns inte i testinnehållet"


def _byt_bilden(projektet: dict[str, dict[str, Any]]) -> None:
    projektet["start"]["bild"]["asset"]["_ref"] = "image-aldre-1x1-jpg"


def _ta_bort_dokumentet(projektet: dict[str, dict[str, Any]]) -> None:
    del projektet["start"]


@pytest.mark.usefixtures("miljo")
def test_skriptet_laser_testprojektet_fore_allt_annat(nat: LatsatNat) -> None:
    skript.main([])

    assert _gar_till(QUERY, nat.anrop[0]), nat.anrop[0].full_url


@pytest.mark.usefixtures("miljo")
def test_oforandrat_innehall_ger_ingen_skrivning(fyllt_projekt: LatsatNat) -> None:
    """Sanitys egna fält skiljer sig alltid från testinnehållet, och räknas inte."""
    assert skript.main([]) == 0

    assert len(fyllt_projekt.anropen_till(MUTATE)) == 0


@pytest.mark.parametrize(
    "skillnad",
    [
        pytest.param(_byt_titeln, id="andrat-falt"),
        pytest.param(_ta_bort_titeln, id="falt-som-saknas-i-sanity"),
        pytest.param(_lagg_till_ett_falt, id="falt-som-bara-finns-i-sanity"),
        pytest.param(_byt_bilden, id="andrad-bild"),
        pytest.param(_ta_bort_dokumentet, id="dokument-som-saknas"),
    ],
)
@pytest.mark.usefixtures("miljo")
def test_bara_dokumentet_som_skiljer_sig_skrivs(
    skillnad: Callable[[dict[str, dict[str, Any]]], None], fyllt_projekt: LatsatNat
) -> None:
    skillnad(fyllt_projekt.dokument)

    assert skript.main([]) == 0

    assert [d["_id"] for d in _skickade_dokument(fyllt_projekt)] == ["start"]
    assert _skickat_dokument(fyllt_projekt, "start") == _testinnehallet()["start"]


def _namner_antalet_oforandrade(utskriften: str, antal: int) -> bool:
    """Om antalet står intill ordet oförändrade, före eller efter, utan ett annat tal emellan."""
    monster = rf"\b{antal}\b\D*oförändrad|oförändrad\D*\b{antal}\b"
    return re.search(monster, utskriften, re.IGNORECASE) is not None


@pytest.mark.parametrize(
    ("saknade", "oforandrade"),
    [
        pytest.param([], 42, id="inget-andrat"),
        pytest.param(["start", "dj-stig"], 40, id="tva-saknas"),
        pytest.param(list(_dokumenten()), 0, id="tomt-projekt"),
    ],
)
@pytest.mark.usefixtures("miljo")
def test_skriptet_skriver_ut_antalet_skrivna_och_oforandrade(
    saknade: list[str],
    oforandrade: int,
    fyllt_projekt: LatsatNat,
    capsys: pytest.CaptureFixture[str],
) -> None:
    for id_ in saknade:
        del fyllt_projekt.dokument[id_]

    skript.main([])

    utskriften = capsys.readouterr().out
    assert str(len(saknade)) in re.findall(r"\d+", utskriften)
    assert _namner_antalet_oforandrade(utskriften, oforandrade), utskriften


@pytest.mark.parametrize(
    ("fel", "orsaken"),
    [
        pytest.param(
            urllib.error.HTTPError("https://sanity.io", 403, "Forbidden", Message(), None),
            "403",
            id="sanity-svarar-med-fel",
        ),
        pytest.param(
            urllib.error.URLError("nodename nor servname provided"),
            "nodename nor servname provided",
            id="sanity-gar-inte-att-na",
        ),
    ],
)
@pytest.mark.usefixtures("miljo")
def test_ett_fel_vid_lasningen_avbryter_utan_att_nagot_skrivs(
    fel: Exception, orsaken: str, nat: LatsatNat, capsys: pytest.CaptureFixture[str]
) -> None:
    nat.fel, nat.fel_i = fel, QUERY

    assert skript.main([]) != 0

    assert orsaken in capsys.readouterr().err
    assert len(nat.anropen_till(MUTATE)) == 0
    assert len(nat.uppladdningar()) == 0
