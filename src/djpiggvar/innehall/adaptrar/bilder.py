"""Bilderna från Sanity: varianterna som bygget lägger i `dist/bilder/` (T111, research R20
*Ändring 2026-12-28* och *Ändring 2026-12-29*, FR-030, FR-040).

Varje bild hämtas från Sanitys bild-API i AVIF, WebP och JPEG i bredderna 640, 1 024, 1 600 och
2 400 px, beskuren till formatet som sidan visar den i (16:9 eller 4:3). Bredder som är större
än den beskurna bilden hoppas över, så att ingen variant skalas upp, som i
`scripts/bildvarianter.py`. Filnamnet är `<bildens namn>-<bredd>.<format>`, där bildens namn är
tillgångens id och formatet, till exempel `<id>-16x9`, så att `bildkallor` och mallarna fungerar
som för de statiska bilderna. En bild med redaktörens beskärning eller hotspot får också åtta
tecken av cachens nyckel, `<id>-16x9-<nyckel>`, så att samma tillgång med olika utsnitt på olika
sidor inte skriver över sig själv.

En bild utan format (`bildformat` är `None`) visas hel, med sina egna proportioner: kundernas
logotyper i fakta. Den beskärs inte, heter bara tillgångens id och hämtas med `w` och `fit=max`,
som aldrig skalar upp. En logotyp hämtas som WebP med PNG som reserv, så att genomskinligheten
finns kvar, i en enda bredd: 640 px, eller originalets bredd om den är mindre. Den hämtas inte
som AVIF, eftersom den visas 32 px hög och bygget annars väntar på AVIF (T388).

Frågan till bild-API:t för en bild i ett format:

- `fit=crop` med `w` och `h` ger bilden i sidans format.
- Redaktörens beskärning (`crop`, andelar av bilden) blir `rect` i pixlar.
- Hotspotens mitt blir fokuspunkten, `crop=focalpoint&fp-x&fp-y`, räknad inom beskärningen.
- WebP, JPEG och PNG hämtas med `fm`. `fm` tar inte `avif`, så AVIF hämtas med `auto=format` och en
  `Accept` som tar `image/avif`. De första svaren kan vara WebP medan Sanity tar fram AVIF, så
  bygget frågar först efter alla bilder och försöker sedan igen, högst `AVIF_VANTAN_SEKUNDER`
  för hela bygget. Ett svar som inte är AVIF sparas aldrig som AVIF, och
  bygget fortsätter utan AVIF för den bredden med en varning (`::warning::`). Ett HTTP-fel, en
  tidsgräns eller ett nätverksfel på en fråga efter AVIF räknas som att AVIF inte är klar än, och
  syns bara i den varningen (T387).

Ett tillfälligt fel på en fråga efter WebP, JPEG eller PNG (HTTP 5xx eller 429, en tidsgräns eller
ett nätverksfel) görs om, högst `HOGST_FORSOK` gånger med `MELLAN_FORSOKEN_SEKUNDER` mellan
försöken. 404 och andra 4xx görs inte om. Bygget fallerar sedan med bildens namn och det sista
felet (T387).

Ett nätverksfel är alla fel från anslutningen, också när svaret läses: en anslutning som
återställs, eller som stängs före eller mitt i svaret (`NATVERKSFEL`).

Varianterna sparas i bildcachen, en katalog som `actions/cache` sparar mellan körningarna av
`publicera.yml` och `deploy.yml`. Cachens nyckel är bildens namn och en kontrollsumma av
tillgången, beskärningen och fokuspunkten, så att en ny beskärning hämtas igen. En variant som
finns i cachen hämtas inte igen. Efter hämtningen tar bygget bort katalogerna `<namn>/<nyckel>`
som ingen bild i bildlistan har, och `<namn>`-kataloger som blir tomma, så att cachen inte växer
utan gräns (T385). Bredder som väntar på AVIF ligger kvar, eftersom bilden finns i bildlistan.
Bara `urllib` i standardbiblioteket (research R17).
"""

import hashlib
import http.client
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

BREDDER = (640, 1024, 1600, 2400)
"""Samma bredder som de statiska bilderna (`scripts/bildvarianter.py`)."""
LOGOTYPENS_BREDD = 640
"""Den största bredden för en bild som visas hel, en logotyp."""
SMALASTE_UTAN_VARNING = 1200
LAGSTA_LOGOTYP_UTAN_VARNING = 96
"""Logotypen visas 32 px hög, också på skärmar med tredubbel upplösning."""
BILD_API = "https://cdn.sanity.io/images"
DATASET = "production"
TIDSGRANS_SEKUNDER = 30
AVIF_VANTAN_SEKUNDER = 40
"""Hur länge bygget väntar på AVIF. Sanity tar fram AVIF på ungefär 30 sekunder."""
MELLAN_FORSOKEN_SEKUNDER = 5
HOGST_FORSOK = 3
"""Hur många gånger bygget frågar efter WebP, JPEG och PNG innan det fallerar."""
NATVERKSFEL = (OSError, http.client.HTTPException)
"""Felen från en fråga till bild-API:t, när den skickas och när svaret läses. `OSError` omfattar
`URLError` (och dess `HTTPError`), `TimeoutError` och `ConnectionError`. `HTTPException` omfattar
ett svar som slutar för tidigt (`IncompleteRead`) och en anslutning som stängs före svaret
(`RemoteDisconnected`, som också är ett `ConnectionError`)."""
Natverksfel = OSError | http.client.HTTPException
ACCEPT_AVIF = "image/avif,image/webp,*/*"
AVIF = "avif"
MED_FM = ("webp", "jpg")
"""Formaten som bild-API:t ger med `fm`, för en bild i sidans format."""
LOGOTYPENS_FORMAT = ("webp", "png")
"""Formaten för en bild som visas hel. JPEG har ingen genomskinlighet."""
VARNING = "::warning::"
"""GitHub Actions visar raden som en varning i körningen."""

Bildformat = tuple[int, int]


@dataclass(frozen=True)
class Ruta:
    """Ett utsnitt av bilden i pixlar."""

    vanster: int
    topp: int
    bredd: int
    hojd: int

    def som_rect(self) -> str:
        return f"{self.vanster},{self.topp},{self.bredd},{self.hojd}"


@dataclass(frozen=True)
class Tillgang:
    """Bildfilen i Sanity, ur referensen `image-<id>-<bredd>x<höjd>-<ändelse>`."""

    id: str
    bredd: int
    hojd: int
    andelse: str

    def filnamn(self) -> str:
        return f"{self.id}-{self.bredd}x{self.hojd}.{self.andelse}"


@dataclass(frozen=True)
class Sanitybild:
    """En bild från Sanity i formatet som sidan visar den i."""

    tillgang: Tillgang
    ruta: Ruta
    """Redaktörens beskärning, eller hela bilden."""
    fokus: tuple[float, float] | None
    """Hotspotens mitt som andelar av rutan, eller `None` utan hotspot."""
    bildformat: Bildformat | None
    """Sidans format, eller `None` för en bild som visas hel."""

    @property
    def visas_hel(self) -> bool:
        """Sant för kundernas logotyper, som visas med sina egna proportioner."""
        return self.bildformat is None

    @property
    def namn(self) -> str:
        """Bildens namn i `dist/bilder/`: tillgångens id och formatet, eller bara id:t för en
        bild som visas hel. En bild med redaktörens utsnitt får också åtta tecken av nyckeln,
        så att samma tillgång med olika utsnitt inte skriver över sig själv."""
        if self.bildformat is None:
            return self.tillgang.id
        bredd, hojd = self.bildformat
        namn = f"{self.tillgang.id}-{bredd}x{hojd}"
        return f"{namn}-{self.nyckel()[:8]}" if self.har_utsnitt() else namn

    def har_utsnitt(self) -> bool:
        """Sant när redaktören har beskurit bilden eller satt en hotspot."""
        return self.ar_beskuren() or self.fokus is not None

    def ar_beskuren(self) -> bool:
        """Sant när rutan inte är hela bilden."""
        return self.ruta != _ruta(None, self.tillgang)

    def storsta_bredd(self) -> int:
        """Den största bredden som rutan räcker till i bildformatet."""
        if self.bildformat is None:
            return self.ruta.bredd
        bredd, hojd = self.bildformat
        return min(self.ruta.bredd, self.ruta.hojd * bredd // hojd)

    def bredder(self) -> tuple[int, ...]:
        """Bredderna som rutan räcker till. En bild smalare än alla bredder får sin egen. En bild
        som visas hel får en enda bredd."""
        if self.visas_hel:
            return (min(LOGOTYPENS_BREDD, self.storsta_bredd()),)
        bredder = tuple(bredd for bredd in BREDDER if bredd <= self.storsta_bredd())
        return bredder or (self.storsta_bredd(),)

    def format_med_fm(self) -> tuple[str, ...]:
        """Formaten utom AVIF som bilden hämtas i."""
        return LOGOTYPENS_FORMAT if self.visas_hel else MED_FM

    def beskarningen(self, bredd: int) -> dict[str, str]:
        """Frågans parametrar för storleken och beskärningen. En bild som visas hel får bara
        bredden och `fit=max`."""
        if self.bildformat is None:
            return {"w": str(bredd), "fit": "max"}
        format_bredd, format_hojd = self.bildformat
        hojd = round(bredd * format_hojd / format_bredd)
        return {"w": str(bredd), "h": str(hojd), "fit": "crop", **self._utsnittet()}

    def _utsnittet(self) -> dict[str, str]:
        """Redaktörens beskärning som `rect` och hotspoten som fokuspunkt, när de finns."""
        parametrar: dict[str, str] = {}
        if self.ar_beskuren():
            parametrar["rect"] = self.ruta.som_rect()
        if self.fokus is not None:
            x, y = self.fokus
            parametrar |= {"crop": "focalpoint", "fp-x": str(x), "fp-y": str(y)}
        return parametrar

    def nyckel(self) -> str:
        """Kontrollsumman av det som avgör hur bilden ser ut, till cachens nyckel."""
        underlag = f"{self.tillgang.filnamn()}|{self.ruta.som_rect()}|{self.fokus}"
        return hashlib.sha1(underlag.encode()).hexdigest()[:16]


def _tillgang(referens: str) -> Tillgang:
    id_, storlek, andelse = referens.removeprefix("image-").rsplit("-", 2)
    bredd, hojd = storlek.split("x")
    return Tillgang(id=id_, bredd=int(bredd), hojd=int(hojd), andelse=andelse)


def _ruta(beskarning: dict[str, float] | None, tillgang: Tillgang) -> Ruta:
    """Beskärningen, som är andelar av bilden från varje kant, i pixlar."""
    if not beskarning:
        return Ruta(0, 0, tillgang.bredd, tillgang.hojd)
    vanster = round(beskarning.get("left", 0) * tillgang.bredd)
    topp = round(beskarning.get("top", 0) * tillgang.hojd)
    hoger = round(beskarning.get("right", 0) * tillgang.bredd)
    botten = round(beskarning.get("bottom", 0) * tillgang.hojd)
    return Ruta(vanster, topp, tillgang.bredd - vanster - hoger, tillgang.hojd - topp - botten)


def _andel_inom(position: float, borjan: int, langd: int) -> float:
    """En position i pixlar som andel av sträckan från `borjan`, mellan 0 och 1."""
    return round(min(1.0, max(0.0, (position - borjan) / langd)), 4)


def _fokus(
    hotspot: dict[str, float] | None, tillgang: Tillgang, ruta: Ruta
) -> tuple[float, float] | None:
    """Hotspotens mitt, som är andelar av hela bilden, som andelar av rutan."""
    if not hotspot:
        return None
    x = _andel_inom(hotspot["x"] * tillgang.bredd, ruta.vanster, ruta.bredd)
    y = _andel_inom(hotspot["y"] * tillgang.hojd, ruta.topp, ruta.hojd)
    return (x, y)


def sanitybild(falt: dict[str, Any], bildformat: Bildformat | None) -> Sanitybild:
    """Bilden i Sanitys bildfält `{asset: {_ref}, crop, hotspot}` i sidans format. Med formatet
    `None` visas bilden hel, och beskärningen och hotspoten används inte."""
    tillgang = _tillgang(falt["asset"]["_ref"])
    if bildformat is None:
        return Sanitybild(tillgang, _ruta(None, tillgang), None, None)
    ruta = _ruta(falt.get("crop"), tillgang)
    return Sanitybild(tillgang, ruta, _fokus(falt.get("hotspot"), tillgang, ruta), bildformat)


@dataclass(frozen=True)
class Variant:
    """En variant av bilden: en bredd i ett format."""

    bild: Sanitybild
    bredd: int
    filformat: str

    @property
    def filnamn(self) -> str:
        return f"{self.bild.namn}-{self.bredd}.{self.filformat}"

    def formatets_parametrar(self) -> dict[str, str]:
        """`fm` för WebP, JPEG och PNG, och `auto=format` för AVIF."""
        if self.filformat == AVIF:
            return {"auto": "format"}
        return {"fm": self.filformat}


@dataclass(frozen=True)
class Platsen:
    """Var bilderna hämtas och läggs."""

    projekt_id: str
    katalog: Path
    cache: Path

    def bildens_katalog(self, bild: Sanitybild) -> Path:
        """Bildens katalog i cachen, `<namn>/<nyckel>`."""
        return self.cache / bild.namn / bild.nyckel()

    def i_cachen(self, variant: Variant) -> Path:
        return self.bildens_katalog(variant.bild) / variant.filnamn

    def adress(self, variant: Variant) -> str:
        parametrar = {**variant.bild.beskarningen(variant.bredd), **variant.formatets_parametrar()}
        fragan = urllib.parse.urlencode(parametrar, safe=",")
        tillgang = variant.bild.tillgang.filnamn()
        return f"{BILD_API}/{self.projekt_id}/{DATASET}/{tillgang}?{fragan}"


def _ladda_ner(adress: str, accept: str | None = None) -> tuple[bytes, str]:
    """Svaret från bild-API:t och dess innehållstyp. Ett fel från anslutningen, när frågan
    skickas eller när svaret läses, kommer ut som ett av `NATVERKSFEL`."""
    rubriker = {"Accept": accept} if accept else {}
    forfragan = urllib.request.Request(adress, headers=rubriker)
    with urllib.request.urlopen(forfragan, timeout=TIDSGRANS_SEKUNDER) as svar:
        return svar.read(), svar.headers.get_content_type()


def _gors_om(fel: Natverksfel) -> bool:
    """Sant för ett fel som kan gå över: HTTP 5xx och 429, en tidsgräns eller ett nätverksfel."""
    if isinstance(fel, urllib.error.HTTPError):
        return fel.code >= 500 or fel.code == 429
    return True


def _ladda_ner_med_omforsok(variant: Variant, platsen: Platsen) -> bytes:
    """WebP, JPEG eller PNG från bild-API:t. Ett tillfälligt fel görs om, högst `HOGST_FORSOK`
    gånger. Efter det sista försöket, eller vid ett fel som inte görs om, fallerar bygget."""
    forsok = 1
    while True:
        try:
            innehall, _ = _ladda_ner(platsen.adress(variant))
            return innehall
        except NATVERKSFEL as fel:
            if forsok == HOGST_FORSOK or not _gors_om(fel):
                raise _hamtningen_misslyckades(variant, forsok, fel) from fel
        forsok += 1
        time.sleep(MELLAN_FORSOKEN_SEKUNDER)


def _hamtningen_misslyckades(variant: Variant, forsok: int, fel: Natverksfel) -> RuntimeError:
    return RuntimeError(
        f"Bilden {variant.bild.namn}: {variant.filnamn} gick inte att hämta från Sanitys "
        f"bild-API efter {forsok} försök: {fel}"
    )


def _spara_i_cachen(fil: Path, innehall: bytes) -> None:
    fil.parent.mkdir(parents=True, exist_ok=True)
    fil.write_bytes(innehall)


def _hamta_variant(variant: Variant, platsen: Platsen) -> None:
    """WebP, JPEG eller PNG, ur cachen eller från bild-API:t."""
    fil = platsen.i_cachen(variant)
    if not fil.is_file():
        _spara_i_cachen(fil, _ladda_ner_med_omforsok(variant, platsen))
    shutil.copyfile(fil, platsen.katalog / variant.filnamn)


def _forsok_avif(variant: Variant, platsen: Platsen) -> bool:
    """Sant när AVIF finns i cachen, efter en fråga till bild-API:t om den saknades. Ett svar
    som inte är AVIF än sparas inte."""
    fil = platsen.i_cachen(variant)
    if fil.is_file():
        return True
    innehall = _fraga_efter_avif(platsen.adress(variant))
    if innehall is None:
        return False
    _spara_i_cachen(fil, innehall)
    return True


def _fraga_efter_avif(adress: str) -> bytes | None:
    """AVIF från bild-API:t, eller `None` när Sanity inte har AVIF än. Ett HTTP-fel, en
    tidsgräns eller ett nätverksfel räknas som att AVIF inte är klar än."""
    try:
        innehall, innehallstyp = _ladda_ner(adress, ACCEPT_AVIF)
    except NATVERKSFEL:
        return None
    return innehall if innehallstyp == "image/avif" else None


def _saknade_avif(varianter: list[Variant], platsen: Platsen) -> list[Variant]:
    return [variant for variant in varianter if not _forsok_avif(variant, platsen)]


def _hamta_avif(bilder: list[Sanitybild], platsen: Platsen) -> None:
    """AVIF för bilderna i varje bredd. Alla bilder frågas först, och de varianter som
    Sanity inte har gett AVIF för än frågas igen tills den gemensamma väntetiden är slut. Sedan
    läggs AVIF i katalogen för de bilder som har AVIF i alla bredder. En bild som saknar AVIF i
    någon bredd byggs utan AVIF, med en varning, och de bredder som blev klara ligger kvar i
    cachen till nästa bygge."""
    alla = [Variant(bild, bredd, AVIF) for bild in bilder for bredd in bild.bredder()]
    saknas = _saknade_avif(alla, platsen)
    sista_forsoket = time.monotonic() + AVIF_VANTAN_SEKUNDER
    while saknas and time.monotonic() < sista_forsoket:
        time.sleep(MELLAN_FORSOKEN_SEKUNDER)
        saknas = _saknade_avif(saknas, platsen)
    _varna_om_saknad_avif(saknas)
    _kopiera_hela_avif(alla, saknas, platsen)


def _kopiera_hela_avif(alla: list[Variant], saknas: list[Variant], platsen: Platsen) -> None:
    """Kopierar AVIF ur cachen för bilderna där ingen bredd saknas."""
    ofullstandiga = {variant.bild for variant in saknas}
    for variant in alla:
        if variant.bild not in ofullstandiga:
            shutil.copyfile(platsen.i_cachen(variant), platsen.katalog / variant.filnamn)


def _varna_om_saknad_avif(saknas: list[Variant]) -> None:
    """En varning per bild med bredderna som saknar AVIF. Bilden byggs utan AVIF."""
    bredder: dict[str, list[str]] = {}
    for variant in saknas:
        bredder.setdefault(variant.bild.namn, []).append(str(variant.bredd))
    for namn, lista in bredder.items():
        print(
            f"{VARNING}Bilden {namn}: Sanity gav ingen AVIF i bredderna {', '.join(lista)} px, "
            "så bilden byggs utan AVIF."
        )


def _varna_om_liten_bild(bild: Sanitybild) -> None:
    """En varning för en smal bild, eller för en låg logotyp (research R20)."""
    if bild.visas_hel:
        _varna_om_lag_logotyp(bild)
    else:
        _varna_om_smal_bild(bild)


def _varna_om_lag_logotyp(bild: Sanitybild) -> None:
    hojd = bild.tillgang.hojd
    if hojd < LAGSTA_LOGOTYP_UTAN_VARNING:
        print(
            f"{VARNING}Logotypen {bild.namn} är {hojd} px hög, "
            f"lägre än {LAGSTA_LOGOTYP_UTAN_VARNING} px."
        )


def _varna_om_smal_bild(bild: Sanitybild) -> None:
    if bild.storsta_bredd() < SMALASTE_UTAN_VARNING:
        print(
            f"{VARNING}Bilden {bild.namn} räcker bara till {bild.storsta_bredd()} px i bredd, "
            f"mindre än {SMALASTE_UTAN_VARNING} px."
        )


def _hamta_med_fm(bild: Sanitybild, platsen: Platsen) -> None:
    """Bilden i alla format utom AVIF."""
    _varna_om_liten_bild(bild)
    for variant in (Variant(bild, b, typ) for b in bild.bredder() for typ in bild.format_med_fm()):
        _hamta_variant(variant, platsen)


def _rensa_cachen(bildlistan: list[Sanitybild], platsen: Platsen) -> None:
    """Tar bort katalogerna `<namn>/<nyckel>` som ingen bild i bildlistan har: borttagna bilder
    och gamla beskärningar. Sedan tas `<namn>`-kataloger som blev tomma bort."""
    anvanda = {platsen.bildens_katalog(bild) for bild in bildlistan}
    for katalog in platsen.cache.glob("*/*"):
        if katalog.is_dir() and katalog not in anvanda:
            shutil.rmtree(katalog)
    _ta_bort_tomma_namn(platsen.cache)


def _ta_bort_tomma_namn(cache: Path) -> None:
    for namn in cache.glob("*"):
        if namn.is_dir() and not any(namn.iterdir()):
            namn.rmdir()


def hamta_bilder(
    bilder: Iterable[Sanitybild], *, projekt_id: str, katalog: Path, cache: Path
) -> None:
    """Lägger varianterna av bilderna i katalogen, ur cachen eller från Sanitys bild-API, och
    rensar sedan cachen från det som ingen bild i bildlistan använder."""
    katalog.mkdir(parents=True, exist_ok=True)
    platsen = Platsen(projekt_id=projekt_id, katalog=katalog, cache=cache)
    bildlistan = list(bilder)
    for bild in bildlistan:
        _hamta_med_fm(bild, platsen)
    _hamta_avif([bild for bild in bildlistan if not bild.visas_hel], platsen)
    _rensa_cachen(bildlistan, platsen)
