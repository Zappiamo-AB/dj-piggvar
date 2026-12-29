"""Bygget från Sanity med bilderna och det sparade innehållet (T111, T383 (a), US4-3, FR-030,
FR-040, research R20 *Ändring 2026-12-28*).

Testet kör kommandot `python -m djpiggvar.ingangar.bygg --innehall sanity` (`main`) i en egen
arbetskatalog, som `publicera.yml` gör i repots rot, med uppspelade svar från Sanitys query-API
och bild-API. Innehållet är testinnehållet som `scripts/ladda_testinnehall.py` gör det, med en
bakgrundsbild på startsidan och ett foto för DJ Stig som tillgångar i Sanity. Kommandot anropar
`urllib.request.urlopen`, som testet byter mot det låtsade nätet, så inget når Sanity.

Det testet prövar, enligt ägarens beslut 2026-12-28:

- Bilderna hamnar i `dist/bilder/` med samma namnmönster som de statiska,
  `<bild-id>-<format>-<bredd>.<filformat>`, och sidorna visar dem med `<picture>`. Startsidans
  bakgrundsbild är 16:9 och DJ-fotot 4:3 (`templates/delar/hero.html.j2`, `dj_foto.html.j2`).
- Ingen fil i `dist/` pekar på Sanity, så besökarens webbläsare kontaktar aldrig Sanity (FR-040).
- Bilderna sparas i bildcachen, katalogen `BILDCACHEN` i `djpiggvar.ingangar.bygg`, relativt
  arbetskatalogen, som `actions/cache` sparar mellan körningarna av `publicera.yml`.
- Innehållet som bygget hämtade sparas i ögonblicksbildens format i `build/innehall/` i
  arbetskatalogen, så att sajttesterna kan jämföra med det (T383 (a)): datumen från Sanity och
  bildernas namn i `dist/bilder/`.
- Bygget säger att innehållet kom från Sanity-projektet, i sin utskrift och i
  `build/innehallskalla.txt`, men inte i `dist/`, som publiceras (T380).
"""

import contextlib
import io
import json
import re
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import date
from email.message import Message
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.ingangar import bygg
from djpiggvar.innehall import las_ogonblicksbild

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "scripts"))

import ladda_testinnehall  # noqa: E402

DATA = ROT / "tests" / "data" / "innehall"
FORETAG = ROT / "tests" / "data" / "foretag.toml"
PROJEKT = "abc123xy"
UPPDATERAD = "2027-01-15T11:00:00Z"
"""`_updatedAt` i svaren, ett annat datum än ögonblicksbildens och mitt på dagen."""
SANITYS_DATUM = date(2027, 1, 15)
HERO_ID = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"
FOTO_ID = "f0e1d2c3b4a5968778695a4b3c2d1e0f98765432"
HERO_ALT = {"sv": "DJ Piggvar vid DJ-bordet en sommarkväll, med ljusslingor i taket"}
FOTO_ALT = {"sv": "En hand på jogghjulet till en DJ-kontroller, vars mitt lyser i mörkret"}
BILDFALTEN = {
    ("start", "bild"): (f"image-{HERO_ID}-2400x1350-jpg", HERO_ALT),
    ("dj-stig", "foto"): (f"image-{FOTO_ID}-640x480-jpg", FOTO_ALT),
    ("om-oss", "bild"): (f"image-{HERO_ID}-2400x1350-jpg", HERO_ALT),
}
"""Dokumentets id och fältet, och tillgången och alternativtexten i fältet. Startsidan och Om oss
har samma bakgrundsbild, men Om oss med redaktörens beskärning (förgranskningen av #218)."""
BESKARNINGAR = {
    ("om-oss", "bild"): {
        "_type": "sanity.imageCrop",
        "top": 0,
        "bottom": 0,
        "left": 0.25,
        "right": 0.25,
    },
}
"""Redaktörens beskärning per dokument och fält: Om oss visar mitten av bakgrundsbilden,
1 200 × 1 350 px, som räcker till 1 024 px i 16:9."""
SEKTION_ID = "0a1b2c3d4e5f60718293a4b5c6d7e8f901234567"
SEKTION_ALT = {"sv": "Dansgolvet på en sommarfest, med ljusslingor i taket"}
SEKTIONENS_HOTSPOT = {"_type": "sanity.imageHotspot", "x": 0.3, "y": 0.6, "height": 1, "width": 1}
"""Bilden i den första sektionen på Om oss (T384)."""
LOGO_ID = "9f8e7d6c5b4a39281706f5e4d3c2b1a098765432"
LOGOTYP = f"image-{LOGO_ID}-2000x500-png"
LOGOTYPENS_ALT = {"sv": "Linköpings bryggeris logotyp"}
FILFORMAT = ("avif", "webp", "jpg")
VARIANTERNA = [
    *(f"{HERO_ID}-16x9-{bredd}.{typ}" for bredd in (640, 1024, 1600, 2400) for typ in FILFORMAT),
    *(f"{FOTO_ID}-4x3-640.{typ}" for typ in FILFORMAT),
]
"""Bakgrundsbilden 2400 × 1350 räcker till 2 400 px i 16:9, och fotot 640 × 480 till 640 px."""
INNEHALLSTYP = {"jpg": "image/jpeg", "webp": "image/webp", "avif": "image/avif", "png": "image/png"}
TYP_I_FRAGAN = re.compile(r"""_type\s*==\s*["'](\w+)["']""")
ETT_DOKUMENT = re.compile(r"\[0\]")


@dataclass
class Svar:
    """Ett svar som `urlopen` brukar ge det."""

    innehall: bytes
    innehallstyp: str = "application/json"
    status: int = 200
    headers: Message = field(default_factory=Message)

    def __post_init__(self) -> None:
        self.headers["Content-Type"] = self.innehallstyp

    def getcode(self) -> int:
        return self.status

    def getheader(self, namn: str, standard: str | None = None) -> str | None:
        return self.headers.get(namn, standard)

    def info(self) -> Message:
        return self.headers

    def read(self) -> bytes:
        return self.innehall

    def __enter__(self) -> "Svar":
        return self

    def __exit__(self, *_: object) -> None:
        return None


def _fragan(adress: str) -> dict[str, str]:
    parametrar = urllib.parse.parse_qs(urllib.parse.urlsplit(adress).query)
    return {namn: varden[0] for namn, varden in parametrar.items()}


def _bildens_filformat(forfragan: urllib.request.Request) -> str:
    """`fm` för WebP och JPEG, och AVIF för `auto=format` när `Accept` tar AVIF."""
    fm = _fragan(forfragan.full_url).get("fm")
    if fm:
        return fm
    return "avif" if "image/avif" in str(forfragan.get_header("Accept", "")) else "webp"


@dataclass
class LatsatSanity:
    """Byter ut `urllib.request.urlopen` och svarar som Sanitys query-API på
    `<projekt>.api.sanity.io` och som bild-API:t på `cdn.sanity.io`. Andra värdar är fel."""

    dokument: list[dict[str, Any]]

    def __call__(self, forfragan: str | urllib.request.Request, **_: Any) -> Svar:
        if isinstance(forfragan, str):
            forfragan = urllib.request.Request(forfragan)
        varden = urllib.parse.urlsplit(forfragan.full_url).hostname
        if varden == "cdn.sanity.io":
            return self._bild(forfragan)
        assert varden == f"{PROJEKT}.api.sanity.io", forfragan.full_url
        return self._fraga(forfragan.full_url)

    def _bild(self, forfragan: urllib.request.Request) -> Svar:
        filformat = _bildens_filformat(forfragan)
        bredd = _fragan(forfragan.full_url).get("w", "")
        return Svar(f"{filformat}-{bredd}".encode(), INNEHALLSTYP[filformat])

    def _fraga(self, adress: str) -> Svar:
        groq = _fragan(adress)["query"]
        return Svar(json.dumps({"query": groq, "result": self._resultat(groq)}).encode())

    def _resultat(self, groq: str) -> Any:
        typer = set(TYP_I_FRAGAN.findall(groq))
        traffar = [d for d in self.dokument if d["_type"] in typer]
        if ETT_DOKUMENT.search(groq):
            return traffar[0] if traffar else None
        return traffar


def _bildfalt(tillgang: str, alt: dict[str, str]) -> dict[str, Any]:
    return {"_type": "image", "asset": {"_type": "reference", "_ref": tillgang}, "alt": alt}


def _med_beskarning(nyckel: tuple[str, str], falt: dict[str, Any]) -> dict[str, Any]:
    if nyckel not in BESKARNINGAR:
        return falt
    return {**falt, "crop": BESKARNINGAR[nyckel]}


def _med_bild_och_datum(dokument: dict[str, Any]) -> dict[str, Any]:
    bilder = {
        falt: _med_beskarning((id_, falt), _bildfalt(*varde))
        for (id_, falt), varde in BILDFALTEN.items()
        if id_ == dokument["_id"]
    }
    return {**dokument, **bilder, "_updatedAt": UPPDATERAD}


def _med_sektionsbild(dokument: dict[str, Any]) -> dict[str, Any]:
    """Om oss med en bild med hotspot i den första sektionen. Andra dokument är oförändrade."""
    if dokument["_id"] != "om-oss":
        return dokument
    falt = _bildfalt(f"image-{SEKTION_ID}-2400x1350-jpg", SEKTION_ALT)
    forsta, *resten = dokument["sektioner"]
    med_bild = {**forsta, "bild": {**falt, "hotspot": SEKTIONENS_HOTSPOT}}
    return {**dokument, "sektioner": [med_bild, *resten]}


def _fakta() -> dict[str, Any]:
    """Fakta med en kund vars logotyp är 2000 × 500 px (T111, kundernas logotyper visas hela)."""
    kund = {
        "_key": "k1",
        "namn": "Linköpings bryggeri",
        "logotyp": _bildfalt(LOGOTYP, LOGOTYPENS_ALT),
        "tillstand": True,
    }
    return {"_id": "fakta", "_type": "fakta", "_updatedAt": UPPDATERAD, "kunder": [kund]}


def _dokumenten() -> list[dict[str, Any]]:
    """Testinnehållet som testprojektet har det, med bilderna, faktan och `_updatedAt` från
    Sanity."""
    dokumenten = [_med_bild_och_datum(d) for d in ladda_testinnehall.sanity_dokument(DATA)]
    return [*map(_med_sektionsbild, dokumenten), _fakta()]


@dataclass(frozen=True)
class Bygget:
    """Arbetskatalogen efter bygget, med sajten i `dist/`, och det bygget skrev ut."""

    arbetskatalog: Path
    utskrift: str


@pytest.fixture(scope="module")
def bygget(tmp_path_factory: pytest.TempPathFactory) -> Bygget:
    """Ett bygge från Sanity i en egen arbetskatalog."""
    utskrift = io.StringIO()
    katalog = tmp_path_factory.mktemp("arbete")
    with pytest.MonkeyPatch.context() as miljo:
        miljo.chdir(katalog)
        miljo.setenv("SANITY_PROJEKT_ID", PROJEKT)
        miljo.setenv("DJPIGGVAR_FORETAG", str(FORETAG))
        miljo.setattr(urllib.request, "urlopen", LatsatSanity(_dokumenten()))
        miljo.setattr(sys, "argv", ["bygg", "--innehall", "sanity", "--ut", str(katalog / "dist")])
        with contextlib.redirect_stdout(utskrift):
            bygg.main()
    return Bygget(katalog, utskrift.getvalue())


@pytest.fixture(scope="module")
def arbetskatalog(bygget: Bygget) -> Path:
    """Arbetskatalogen efter bygget."""
    return bygget.arbetskatalog


def _sidan(arbetskatalog: Path, fil: str) -> str:
    return (arbetskatalog / "dist" / fil).read_text(encoding="utf-8")


def _img_med_src(html: str, src: str) -> str:
    img = re.search(rf'<img [^>]*src="{re.escape(src)}"[^>]*>', html)
    assert img is not None, f"ingen <img> med src={src}"
    return img.group(0)


# --- Bilderna i dist/bilder/ och på sidorna (T111) ----------------------------------------------


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize("fil", VARIANTERNA)
def test_us4_s3_bygget_fran_sanity_lagger_varianten_i_dist_bilder(
    fil: str, arbetskatalog: Path
) -> None:
    assert (arbetskatalog / "dist" / "bilder" / fil).is_file()


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_startsidan_visar_bakgrundsbilden_fran_sanity(arbetskatalog: Path) -> None:
    html = _sidan(arbetskatalog, "index.html")
    namn = f"/bilder/{HERO_ID}-16x9"

    assert f'<source type="image/avif" srcset="{namn}-640.avif 640w, ' in html
    assert f'<source type="image/webp" srcset="{namn}-640.webp 640w, ' in html
    img = _img_med_src(html, f"{namn}-1600.jpg")
    assert 'width="1600"' in img
    assert 'height="900"' in img


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_dj_sidan_visar_fotot_fran_sanity(arbetskatalog: Path) -> None:
    html = _sidan(arbetskatalog, "dj/stig/index.html")
    namn = f"/bilder/{FOTO_ID}-4x3"

    assert f'<source type="image/avif" srcset="{namn}-640.avif 640w"' in html
    img = _img_med_src(html, f"{namn}-640.jpg")
    assert 'width="640"' in img
    assert 'height="480"' in img
    assert f'alt="{FOTO_ALT["sv"]}"' in img


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_om_oss_visar_sitt_eget_utsnitt_av_bakgrundsbilden(arbetskatalog: Path) -> None:
    """Samma tillgång som på startsidan, men beskuren, får ett eget namn med en kontrollsumma
    (`<bild-id>-16x9-<8 tecken>`) och egna varianter. Reserven är 1 024 px, med höjden 576 px."""
    html = _sidan(arbetskatalog, "om-oss/index.html")
    reserven = re.search(
        rf'<img [^>]*src="/bilder/{HERO_ID}-16x9-[0-9a-f]{{8}}-1024\.jpg"[^>]*>', html
    )

    assert reserven is not None, "Om oss visar inte sitt eget utsnitt"
    assert 'width="1024"' in reserven.group(0)
    assert 'height="576"' in reserven.group(0)
    assert f"/bilder/{HERO_ID}-16x9-640." not in html, "Om oss visar startsidans utsnitt"


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_om_oss_visar_sektionens_bild_med_redaktorens_utsnitt(arbetskatalog: Path) -> None:
    """Varianterna som sidan visar är de som bygget hämtade, med utsnittets kontrollsumma."""
    html = _sidan(arbetskatalog, "om-oss/index.html")
    adresser = set(re.findall(rf"/bilder/({SEKTION_ID}-16x9-[0-9a-f]{{8}}-\d+\.\w+)", html))
    filerna = {fil.name for fil in (arbetskatalog / "dist" / "bilder").glob(f"{SEKTION_ID}-*")}

    assert {fil.rsplit(".", 1)[1] for fil in adresser} == set(FILFORMAT)
    assert adresser == filerna
    assert f'alt="{SEKTION_ALT["sv"]}"' in html


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_logotypen_finns_hel_som_webp_och_png(arbetskatalog: Path) -> None:
    """Logotypen beskärs inte, så bildens namn är tillgångens id utan format. JPEG har ingen
    genomskinlighet, och AVIF hämtas inte (research R20 *Ändring 2026-12-29*)."""
    filerna = {fil.name for fil in (arbetskatalog / "dist" / "bilder").glob(f"{LOGO_ID}-*")}

    assert filerna == {f"{LOGO_ID}-640.webp", f"{LOGO_ID}-640.png"}


def _logotypens_picture(html: str) -> str:
    """`<picture>` med logotypen i faktan."""
    alla = re.findall(r"<picture\b.*?</picture>", html, re.DOTALL)
    logotypens = [picture for picture in alla if LOGO_ID in picture]
    assert len(logotypens) == 1, f"hittade {len(logotypens)} <picture> med logotypen"
    return logotypens[0]


@pytest.mark.scenario("001", "us4_s3")
@pytest.mark.parametrize("fil", ["index.html", "om-oss/index.html"])
def test_us4_s3_faktan_visar_logotypen_som_webp_med_png_som_reserv(
    fil: str, arbetskatalog: Path
) -> None:
    """Reserven är 640 px bred, och logotypen 2000 × 500 ger höjden 160 px, inte 360 px som
    i 16:9."""
    picture = _logotypens_picture(_sidan(arbetskatalog, fil))
    img = _img_med_src(picture, f"/bilder/{LOGO_ID}-640.png")

    assert re.search(rf'<source type="image/webp" srcset="/bilder/{LOGO_ID}-640\.webp[ "]', picture)
    assert 'width="640"' in img
    assert 'height="160"' in img
    assert f'alt="{LOGOTYPENS_ALT["sv"]}"' in img


ADRESS = re.compile(r"""(?:https?:)?//[^\s"'<>()\[\]\\]+""")
"""En absolut adress, med eller utan protokoll (`https://…`, `//…`). Hakparenteser tas inte
med, så att `//[` i skript och stilmallar inte tolkas som en IPv6-adress."""
SANITY = "sanity.io"


def _vardnamnen(text: str) -> set[str]:
    """Värdnamnen i alla adresser i texten, med små bokstäver."""
    vardar = (urllib.parse.urlsplit(adress).hostname for adress in ADRESS.findall(text))
    return {vard for vard in vardar if vard}


def _ar_sanity(vard: str) -> bool:
    return vard == SANITY or vard.endswith(f".{SANITY}")


def _pekar_pa_sanity(text: str) -> bool:
    return any(_ar_sanity(vard) for vard in _vardnamnen(text))


def _filerna_som_pekar_pa_sanity(dist: Path) -> list[str]:
    filerna = (fil for fil in dist.rglob("*") if fil.is_file())
    return [
        str(fil.relative_to(dist))
        for fil in filerna
        if _pekar_pa_sanity(fil.read_bytes().decode("utf-8", errors="ignore"))
    ]


@pytest.mark.parametrize(
    ("text", "pekar_pa_sanity"),
    [
        ('<img src="https://cdn.sanity.io/images/abc/production/a-1x1.jpg">', True),
        ('<link href="//cdn.sanity.io/x.css">', True),
        ("https://SANITY.IO/", True),
        ('<img src="https://cdn.sanity.io.example.com/a.jpg">', False),
        ('<a href="https://example.com/?u=cdn.sanity.io">', False),
        ('<img src="/bilder/a-640.jpg">', False),
    ],
    ids=["cdn", "utan_protokoll", "versaler", "annan_doman", "i_fragan", "lokal"],
)
def test_adresser_till_sanity_kanns_igen_pa_vardnamnet(text: str, pekar_pa_sanity: bool) -> None:
    """Hjälparen i FR-040-testet tittar på adressernas värdnamn, inte på texten var som helst."""
    assert _pekar_pa_sanity(text) is pekar_pa_sanity


def test_fr_040_ingen_fil_i_dist_pekar_pa_sanity(arbetskatalog: Path) -> None:
    """Besökarens webbläsare kontaktar aldrig `cdn.sanity.io` (research R20)."""
    assert _filerna_som_pekar_pa_sanity(arbetskatalog / "dist") == []


@pytest.mark.scenario("001", "us4_s3")
def test_us4_s3_bygget_sparar_bilderna_i_bildcachen(arbetskatalog: Path) -> None:
    """Cachen ligger relativt arbetskatalogen, som `actions/cache` sparar."""
    cachen = arbetskatalog / bygg.BILDCACHEN

    assert not bygg.BILDCACHEN.is_absolute()
    assert [fil for fil in cachen.rglob("*") if fil.is_file()] != []


# --- Innehållet som bygget använde (T383 (a)) ---------------------------------------------------


def _sparade_innehallet(arbetskatalog: Path) -> Any:
    return las_ogonblicksbild(arbetskatalog / "build" / "innehall")


def test_bygget_fran_sanity_sparar_innehallet_med_sanitys_datum(arbetskatalog: Path) -> None:
    """Datumet sätts av Sanity, så sajttesterna kan inte jämföra med ögonblicksbilden (FR-052)."""
    assert _sparade_innehallet(arbetskatalog).sidor()["start"].uppdaterad == SANITYS_DATUM


def test_det_sparade_innehallet_har_bildernas_namn_i_dist(arbetskatalog: Path) -> None:
    innehallet = _sparade_innehallet(arbetskatalog)
    (stig,) = innehallet.djar()

    assert innehallet.sidor()["start"].bild.fil == f"{HERO_ID}-16x9"
    assert stig.foto.fil == f"{FOTO_ID}-4x3"


# --- Innehållskällan (T380) ----------------------------------------------------------------------

KALLAN = f"Sanity-projektet {PROJEKT}"


def test_bygget_fran_sanity_skriver_ut_projektet(bygget: Bygget) -> None:
    dist = re.escape(str(bygget.arbetskatalog / "dist"))

    assert re.search(
        rf"^Byggde \d+ sidor till {dist} från {KALLAN}$", bygget.utskrift, re.MULTILINE
    )


def test_bygget_fran_sanity_sparar_kallan_utanfor_dist(arbetskatalog: Path) -> None:
    kallan = arbetskatalog / "build" / "innehallskalla.txt"

    assert kallan.is_file(), "build/innehallskalla.txt saknas"
    assert kallan.read_text(encoding="utf-8").strip() == KALLAN
    assert list((arbetskatalog / "dist").rglob("*innehallskalla*")) == []
