"""Lambda-hanteraren för /api/* (kompositionsrot, contracts/api.openapi.yaml).

POST /api/prisforslag och POST /api/forfragan tar JSON eller formulär och svarar med JSON eller
HTML (content negotiation i `http.py`). Varje IP-adress får 120 prisförslag per timme (research
R7). Förfrågans begränsningar gör användningsfallet `ta_emot_forfragan` själv. Räknarna och
förfrågningarna ligger i DynamoDB-tabellen i miljövariabeln DJPIGGVAR_TABELL. Utan den ligger de
i minnet, vilket den lokala servern och testerna använder. Anrop som inte kommer via CloudFront
(utan hemligheten i DJPIGGVAR_URSPRUNG) får 403 innan något räknas (T177).
"""

import hmac
import logging
import os
from collections.abc import Callable, Mapping
from dataclasses import asdict
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError
from jinja2 import Environment

from djpiggvar.foretaget import las_foretagsuppgifter
from djpiggvar.forfragningar import (
    FALTREGLER,
    Beroenden,
    DynamoDbForfragningar,
    ForfraganMottagen,
    ForfraganRepository,
    HoneypotIfylld,
    MinnesForfragningar,
    MojligDubblett,
    Mottagen,
    OgiltigForfragan,
    OgiltigtEvent,
    PrisAndrat,
    Referens,
    ReferensKrock,
    Utfall,
    las_bokningsforfragan,
    ta_emot_forfragan,
)
from djpiggvar.gemensamt.adaptrar.dynamodb_begransning import DynamoDbBegransning
from djpiggvar.gemensamt.adaptrar.klocka import Systemklocka, idag_i_stockholm
from djpiggvar.gemensamt.adaptrar.loggning import logga
from djpiggvar.gemensamt.adaptrar.mallar import klockslag
from djpiggvar.gemensamt.adaptrar.minne_begransning import MinnesBegransning
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.gemensamt.tillampning.begransning import (
    PRIS_IP_TIMME,
    Begransning,
    RaknarenSvararInte,
    inom_gransen,
)
from djpiggvar.ingangar.http import HttpForfragan, html_svar, json_svar
from djpiggvar.ingangar.sokvagar import BAS_URL, projektrot
from djpiggvar.prissattning import (
    Faltfel,
    JsonKommunKalla,
    OgiltigPrisforfragan,
    Prisberakning,
    Prisforslag,
    TomlPrisregelKalla,
    las_prisforfragan,
)
from djpiggvar.webbplats.tillampning import forfragan_sidor, pris_och_boka
from djpiggvar.webbplats.tillampning.prisvisning import Prisvisning, prisvisning, radtext
from djpiggvar.webbplats.tillampning.sidmiljo import Sidunderlag, skapa_sidmiljo

TABELL = "DJPIGGVAR_TABELL"
URSPRUNG = "DJPIGGVAR_URSPRUNG"
URSPRUNGSHEADER = "x-djpiggvar-ursprung"
LISTFALT = frozenset({"tillval"})


@cache
def _sprak() -> Sprakfil:
    return Sprakfil.las(projektrot() / "content" / "sv" / "ui.toml")


@cache
def _berakning() -> Prisberakning:
    """Skapas en gång per Lambda-instans. Fel i prisreglerna stoppar starten."""
    rot = projektrot()
    return Prisberakning(
        TomlPrisregelKalla(rot / "config" / "prisregler.toml"),
        JsonKommunKalla(rot / "data" / "postnummer.json"),
        idag=idag_i_stockholm,
    )


@cache
def _begransning() -> Begransning:
    tabell = os.environ.get(TABELL)
    return DynamoDbBegransning(tabell) if tabell else MinnesBegransning()


@cache
def forfragningsarkiv() -> ForfraganRepository:
    tabell = os.environ.get(TABELL)
    return DynamoDbForfragningar(tabell) if tabell else MinnesForfragningar()


def _beroenden() -> Beroenden:
    return Beroenden(
        prisberakning=_berakning(),
        begransning=_begransning(),
        repository=forfragningsarkiv(),
        klocka=Systemklocka(),
    )


@cache
def _sidmiljo() -> Environment:
    rot = projektrot()
    foretag = Path(os.environ.get("DJPIGGVAR_FORETAG", rot / "config" / "foretag.toml"))
    return skapa_sidmiljo(
        Sidunderlag(
            rot / "templates", _sprak(), las_foretagsuppgifter(foretag), BAS_URL, FALTREGLER
        )
    )


VidMottagen = Callable[[ForfraganMottagen], None]


def hantera(
    handelse: dict[str, Any], kontext: object, vid_mottagen: VidMottagen | None = None
) -> dict[str, Any]:
    """Ingången för API Gateway HTTP API (payload 2.0).

    `vid_mottagen` anropas direkt efter att en förfrågan har sparats. I drift är den tom, för då
    startar DynamoDB Streams mejl-Lambdan. Den lokala servern skickar mejlen den vägen.
    """
    del kontext
    forfragan = HttpForfragan.fran_handelse(handelse)
    if not _via_cloudfront(forfragan):
        logga("inte_via_cloudfront")
        return json_svar(403, {"meddelande": _sprak().text("fel.allmant")})
    if forfragan.metod == "POST" and forfragan.sokvag == "/api/prisforslag":
        return _prisforslag(forfragan)
    if forfragan.metod == "POST" and forfragan.sokvag == "/api/forfragan":
        return _forfragan(forfragan, vid_mottagen)
    return json_svar(404, {"meddelande": "Finns inte."})


def _via_cloudfront(forfragan: HttpForfragan) -> bool:
    """Om anropet har CloudFronts hemliga header (T177, research R7).

    Utan hemligheten godtas alla anrop bara lokalt, alltså när tabellen inte heller är satt.
    Finns tabellen men inte hemligheten är driften felkonfigurerad, och då avvisas allt.
    """
    hemlighet = os.environ.get(URSPRUNG)
    if not hemlighet:
        return not os.environ.get(TABELL)
    skickad = forfragan.headers.get(URSPRUNGSHEADER, "")
    return hmac.compare_digest(skickad.encode(), hemlighet.encode())


def _prisforslag(forfragan: HttpForfragan) -> dict[str, Any]:
    try:
        inom = inom_gransen(_begransning(), PRIS_IP_TIMME, forfragan.avsandare, datetime.now(UTC))
    except RaknarenSvararInte as fel:
        logga("begransning_svarar_inte", fel=str(fel))
        return _allmant_fel(forfragan, 503, "fel.allmant")
    if not inom:
        logga("begransning", regel=PRIS_IP_TIMME.namn)
        return _allmant_fel(forfragan, 429, "fel.for_manga")
    try:
        data = forfragan.data(LISTFALT)
    except ValueError:
        return _allmant_fel(forfragan, 400, "fel.allmant")
    try:
        forslag = _berakning().rakna_ut(las_prisforfragan(data))
    except OgiltigPrisforfragan as ogiltig:
        return _valideringsfel(forfragan, data, ogiltig.fel)
    logga("prisforslag", summa=forslag.summa_inkl_moms, prisversion=forslag.prisversion)
    if forfragan.vill_ha_html:
        lage = pris_och_boka.Kalkylatorlage(varden=data, forslag=_prisvisning(forslag, data))
        return html_svar(200, _sida(lage))
    return json_svar(200, _som_json(forslag))


def _forfragan(forfragan: HttpForfragan, vid_mottagen: VidMottagen | None) -> dict[str, Any]:
    """POST /api/forfragan (T070). DynamoDB som inte svarar ger 503 (research R7), och så gör
    också fem referenskrockar i rad (förgranskningen av #92).

    Användningsfallet räknar priset en gång. Ett fel i eventet, som ett postnummer som inte
    finns, blir utfallet `OgiltigtEvent` och ger 422 innan något räknas mot begränsningarna.
    """
    try:
        data = forfragan.data(LISTFALT)
    except ValueError:
        return _allmant_fel(forfragan, 400, "fel.allmant")
    try:
        inskick = las_bokningsforfragan(data)
    except OgiltigForfragan as ogiltig:
        return _valideringsfel(forfragan, data, ogiltig.fel)
    try:
        utfall = ta_emot_forfragan(inskick, forfragan.avsandare, _beroenden())
    except (RaknarenSvararInte, BotoCoreError, ClientError, ReferensKrock) as fel:
        logga("forfragningar_svarar_inte", fel=str(fel))
        return _allmant_fel(forfragan, 503, "fel.allmant")
    if isinstance(utfall, Mottagen) and vid_mottagen is not None:
        vid_mottagen(ForfraganMottagen(utfall.referens, tidpunkt=Systemklocka().nu()))
    return _svar_pa_utfall(forfragan, data, utfall)


def _svar_pa_utfall(
    forfragan: HttpForfragan, data: Mapping[str, object], utfall: Utfall
) -> dict[str, Any]:
    """Svaret på användningsfallets utfall."""
    if isinstance(utfall, Mottagen):
        _logga_mottagen(utfall)
        tack = forfragan_sidor.Tack(utfall.referens.varde, utfall.bekraftelse_skickas)
        return _kvitto(forfragan, tack, utfall.prisforslag)
    if isinstance(utfall, OgiltigtEvent):
        return _valideringsfel(forfragan, data, utfall.fel)
    if isinstance(utfall, HoneypotIfylld):
        logga("honeypot")
        return _kvitto(forfragan, forfragan_sidor.Tack(Referens.ny().varde), utfall.prisforslag)
    if isinstance(utfall, MojligDubblett):
        logga("mojlig_dubblett", referens=utfall.referens.varde)
        return _mojlig_dubblett(forfragan, data, utfall)
    if isinstance(utfall, PrisAndrat):
        logga("pris_andrat", prisversion=utfall.prisforslag.prisversion)
        return _pris_andrat(forfragan, data, utfall.prisforslag)
    logga("begransning", regel=utfall.regel.namn)
    return _allmant_fel(forfragan, 429, "fel.for_manga_forfragningar")


def _logga_mottagen(mottagen: Mottagen) -> None:
    """Över taket för bekräftelser loggas också `bekraftelsetak_natt`, som larmet bygger på
    (contracts/mejl.md, Leverans)."""
    referens = mottagen.referens.varde
    logga("forfragan_mottagen", referens=referens)
    if not mottagen.bekraftelse_skickas:
        logga("bekraftelsetak_natt", logging.WARNING, referens=referens)


def _kvitto(
    forfragan: HttpForfragan, tack: forfragan_sidor.Tack, forslag: Prisforslag
) -> dict[str, Any]:
    """201. Vid honeypot är referensen nyskapad och sparas inte (ägarens beslut 2026-12-13), och
    kvittot säger att bekräftelsen skickas (contracts/api.openapi.yaml, Kvitto)."""
    if forfragan.vill_ha_html:
        return html_svar(201, forfragan_sidor.rendera_tack(_sidmiljo(), _sprak(), tack))
    return json_svar(
        201,
        {
            "referens": tack.referens,
            "prisforslag": _som_json(forslag),
            "bekraftelse_skickas": tack.bekraftelse_skickas,
        },
    )


def _mojlig_dubblett(
    forfragan: HttpForfragan, data: Mapping[str, object], dubblett: MojligDubblett
) -> dict[str, Any]:
    """409 med frågan om besökaren vill skicka förfrågan också (FR-056, T219)."""
    referens = dubblett.referens.varde
    tid = klockslag(dubblett.skapad)
    if forfragan.vill_ha_html:
        fraga = forfragan_sidor.Dubblettfraga(
            referens=referens, klockslag=tid, dolda_falt=forfragan_sidor.dolda_falt(data, referens)
        )
        return html_svar(409, forfragan_sidor.rendera_mojlig_dubblett(_sidmiljo(), _sprak(), fraga))
    return json_svar(
        409,
        {
            "orsak": "mojlig_dubblett",
            "meddelande": _sprak().text("mojlig_dubblett.fraga", tid=tid, referens=referens),
            "referens": referens,
            "skapad": dubblett.skapad.isoformat(),
        },
    )


def _pris_andrat(
    forfragan: HttpForfragan, data: Mapping[str, object], forslag: Prisforslag
) -> dict[str, Any]:
    """409 med det nya priset (research R10). Utan JavaScript: Pris och boka med priset."""
    meddelande = _sprak().text("fel.pris_andrat")
    if forfragan.vill_ha_html:
        lage = pris_och_boka.Kalkylatorlage(
            varden=data,
            forslag=_prisvisning(forslag, data),
            fel={pris_och_boka.ALLMANT: meddelande},
        )
        return html_svar(409, _sida(lage))
    return json_svar(
        409, {"orsak": "pris_andrat", "meddelande": meddelande, "prisforslag": _som_json(forslag)}
    )


def _allmant_fel(forfragan: HttpForfragan, status: int, text_id: str) -> dict[str, Any]:
    meddelande = _sprak().text(text_id)
    if forfragan.vill_ha_html:
        return html_svar(
            status, _sida(pris_och_boka.Kalkylatorlage(fel={pris_och_boka.ALLMANT: meddelande}))
        )
    return json_svar(status, {"meddelande": meddelande})


def _valideringsfel(
    forfragan: HttpForfragan, data: Mapping[str, object], fel: tuple[Faltfel, ...]
) -> dict[str, Any]:
    """Fältnamn till felmeddelande. Det första felet per fält visas."""
    per_falt: dict[str, str] = {}
    for faltfel in fel:
        per_falt.setdefault(faltfel.falt, _text(faltfel.text_id))
    if forfragan.vill_ha_html:
        return html_svar(422, _sida(pris_och_boka.Kalkylatorlage(varden=data, fel=per_falt)))
    return json_svar(422, {"fel": per_falt})


def _text(text_id: str) -> str:
    """Texten från språkfilen, med prisreglernas gränser för timmar insatta."""
    timmar = _berakning().prisregler().timmar
    return _sprak().text(text_id, min=timmar.min, max=timmar.max)


def _prisvisning(forslag: Prisforslag, data: Mapping[str, object]) -> Prisvisning:
    """Prisförslaget med texter för eventtypen som besökaren valde."""
    eventtyp = str(data.get("eventtyp", ""))
    return prisvisning(forslag, _berakning().prisregler(), _sprak(), eventtyp)


def _sida(lage: pris_och_boka.Kalkylatorlage) -> str:
    underlag = pris_och_boka.Sidunderlag(_berakning().prisregler(), _sprak())
    return pris_och_boka.rendera(_sidmiljo(), underlag, lage)


def _som_json(forslag: Prisforslag) -> dict[str, Any]:
    regler = _berakning().prisregler()
    data = asdict(forslag)
    for rad, original in zip(data["rader"], forslag.rader, strict=True):
        rad["text"] = radtext(original, regler, _sprak())
        del rad["text_id"]
    return data
