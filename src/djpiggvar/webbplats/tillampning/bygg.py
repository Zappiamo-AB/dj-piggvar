"""Bygger den statiska sajten i dist/ (research R2, R13, contracts/sajt.md).

Sidregistret växer med varje user story: startsidan, Pris och boka (US1), eventtypsidorna,
Utrustning, Om oss, Vanliga frågor, Kontakt, Integritet, Bokningsvillkor och områdessidorna (US3),
DJ-sidorna (US4) och 404.
Varje publicerad sida finns i `sitemap.xml` och `llms.txt` med samma datum som sidan visar.
"""

import json
import shutil
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from jinja2 import Environment

from djpiggvar.foretaget import Foretagsuppgifter
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.innehall import Bokningsvillkor, DjProfil, InnehallsKalla
from djpiggvar.prissattning import Prisregler
from djpiggvar.webbplats.tillampning.bilder import bildkallor
from djpiggvar.webbplats.tillampning.kontroll import (
    eventtyper_med_innehall,
    fakta_att_visa,
    fragor_med_alla_amnen,
    omraden_med_innehall,
    tillvalstexter_for_alla,
)
from djpiggvar.webbplats.tillampning.llms import Llmsunderlag, llms_txt
from djpiggvar.webbplats.tillampning.meta import Meta
from djpiggvar.webbplats.tillampning.platshallare import Ifyllning
from djpiggvar.webbplats.tillampning.platshallare import Kallor as Platshallarkallor
from djpiggvar.webbplats.tillampning.rik_text import som_html
from djpiggvar.webbplats.tillampning.sidmiljo import Sidunderlag, skapa_sidmiljo
from djpiggvar.webbplats.tillampning.sidram import ByggdSida, Sidram
from djpiggvar.webbplats.tillampning.sidregister import IfylltInnehall, Sidkallor, alla_sidor
from djpiggvar.webbplats.tillampning.sitemap import robots_txt, sitemap_xml

PUBLICERADE_SPRAK = ("sv",)
STANDARDFORMAT = (16, 9)
"""Bildformatet när mallen inte anger något (research R20)."""
GOOGLE_FONTS_IMPORT = '@import url("https://fonts.googleapis.com'
# Bildarkivet och dess README ligger i static/bilder men används inte av sidorna (T368, T371).
OPUBLICERADE_BILDER = shutil.ignore_patterns("arkiv", "README.md")


@dataclass(frozen=True)
class Kallor:
    """Allt bygget läser. Sökvägarna och prisreglernas datum sätts av kompositionsroten."""

    innehall: InnehallsKalla
    foretag: Foretagsuppgifter
    prisregler: Prisregler
    prisreglernas_datum: date
    """Datumet för den senaste ändringen av prisreglerna (research R54 punkt 5)."""
    sprak: Sprakfil
    mallar: Path
    designsystem: Path
    statiskt: Path
    bas_url: str
    faltregler: Mapping[str, Mapping[str, str | int]]
    indexnow_nyckel: str
    """Nyckeln som sökmotorn hämtar från `/<nyckel>.txt` (FR-053, research R57 punkt 2)."""


def bygg_sajt(kallor: Kallor, utkatalog: Path) -> list[Path]:
    """Skriver alla sidor, tillgångar, `sitemap.xml`, `robots.txt`, `llms.txt` och
    IndexNow-nyckeln till `utkatalog` och returnerar de skrivna sidorna."""
    utkatalog.mkdir(parents=True, exist_ok=True)
    _kopiera_tillgangar(kallor, utkatalog)
    bildkatalog = utkatalog / "bilder"
    miljo = _sidmiljo(kallor, bildkatalog)
    villkor = kallor.innehall.bokningsvillkor()
    _skriv_villkorsdatum(villkor, utkatalog)
    sidkallor = Sidkallor(
        foretag=kallor.foretag,
        prisregler=kallor.prisregler,
        prisreglernas_datum=kallor.prisreglernas_datum,
        sprak=kallor.sprak,
        bas_url=kallor.bas_url,
        bildkatalog=bildkatalog,
    )
    innehall = _ifyllt_innehall(kallor, villkor)
    sidor = alla_sidor(sidkallor, innehall, miljo)
    filer = [_rendera(sida.html, _filen(utkatalog, sida.ram.sokvag)) for sida in sidor]
    _skriv_sokmotorernas_filer(kallor, Sokmotorsunderlag(sidor, innehall.djar), utkatalog)
    return [*filer, _rendera(_sidan_finns_inte(kallor, miljo), utkatalog / "404.html")]


def _sidmiljo(kallor: Kallor, bildkatalog: Path) -> Environment:
    """Mallarnas miljö. `bildkallor` letar efter varianterna i `bildkatalog`, dit de statiska
    bilderna kopieras och där bilderna från CMS:et redan ligger (T111). Utan format, eller med
    formatet `None` för en bild utan egna proportioner, räknas höjden i 16:9."""
    miljo = skapa_sidmiljo(
        Sidunderlag(kallor.mallar, kallor.sprak, kallor.foretag, kallor.bas_url, kallor.faltregler)
    )
    miljo.globals["bildkallor"] = lambda fil, bildformat=None: bildkallor(
        bildkatalog, fil, bildformat or STANDARDFORMAT
    )
    miljo.filters["rik_text"] = som_html
    return miljo


def _ifyllt_innehall(kallor: Kallor, villkor: Bokningsvillkor) -> IfylltInnehall:
    """Innehållet med platshållarna ifyllda. Kontrollerna att varje eventtyp, varje ämne,
    varje område, grundpaketet och varje tillval har innehåll, och att kunderna i fakta har
    gett tillstånd, görs först (data-model.md avsnitt 7)."""
    ifyllning = Ifyllning(Platshallarkallor(kallor.prisregler, kallor.sprak, kallor.foretag))
    innehall, regler = kallor.innehall, kallor.prisregler
    eventtyper = eventtyper_med_innehall(regler.eventtyper, innehall.eventtyper())
    omraden = omraden_med_innehall(innehall.omraden())
    tillvalstexter = tillvalstexter_for_alla(
        (tillval.id for tillval in regler.tillval), innehall.tillvalstexter()
    )
    return IfylltInnehall(
        sidor={sid_id: ifyllning.sida(sida) for sid_id, sida in innehall.sidor().items()},
        eventtyper=[ifyllning.eventtyp(eventtyp) for eventtyp in eventtyper],
        omraden=[ifyllning.omrade(omrade) for omrade in omraden],
        fragor=[ifyllning.fraga(fraga) for fraga in fragor_med_alla_amnen(innehall.fragor())],
        tillvalstexter={
            tillval_id: ifyllning.tillvalstext(text) for tillval_id, text in tillvalstexter.items()
        },
        bokningsvillkor=ifyllning.bokningsvillkor(villkor),
        fakta=fakta_att_visa(innehall.fakta()),
        djar=innehall.djar(),
    )


def _skriv_villkorsdatum(villkor: Bokningsvillkor, utkatalog: Path) -> None:
    """`/bokningsvillkor.json`: datumet i bekräftelsemejlet (contracts/sajt.md)."""
    galler_fran = villkor.galler_fran.isoformat()
    (utkatalog / "bokningsvillkor.json").write_text(
        json.dumps({"galler_fran": galler_fran}) + "\n", encoding="utf-8"
    )


@dataclass(frozen=True)
class Sokmotorsunderlag:
    """De byggda sidorna och DJ:arna, som `llms.txt` har ett eget avsnitt för."""

    sidor: Sequence[ByggdSida]
    djar: Sequence[DjProfil]

    @property
    def ramar(self) -> list[Sidram]:
        return [sida.ram for sida in self.sidor]


def _skriv_sokmotorernas_filer(
    kallor: Kallor, underlag: Sokmotorsunderlag, utkatalog: Path
) -> None:
    """`sitemap.xml`, `robots.txt`, `llms.txt` (contracts/sajt.md) och nyckelfilen för
    IndexNow (research R57 punkt 2)."""
    llms = Llmsunderlag(
        kallor.prisregler, kallor.sprak, kallor.bas_url, underlag.ramar, underlag.djar
    )
    filer = {
        "sitemap.xml": sitemap_xml(kallor.bas_url, underlag.ramar),
        "robots.txt": robots_txt(kallor.bas_url),
        "llms.txt": llms_txt(llms),
        f"{kallor.indexnow_nyckel}.txt": kallor.indexnow_nyckel + "\n",
    }
    for namn, text in filer.items():
        (utkatalog / namn).write_text(text, encoding="utf-8")


def _filen(utkatalog: Path, sokvag: str) -> Path:
    """`/` ger `index.html` och `/kontakt/` ger `kontakt/index.html`."""
    return utkatalog / sokvag.strip("/") / "index.html"


def _sidan_finns_inte(kallor: Kallor, miljo: Environment) -> str:
    return miljo.get_template("sidor/404.html.j2").render(
        meta=Meta(
            kallor.sprak.text("sidan_finns_inte.titel"),
            kallor.sprak.text("sidan_finns_inte.beskrivning"),
            None,
        ),
        senast_uppdaterad=None,
    )


def _rendera(html: str, fil: Path) -> Path:
    fil.parent.mkdir(parents=True, exist_ok=True)
    fil.write_text(html, encoding="utf-8")
    return fil


def _kopiera_tillgangar(kallor: Kallor, utkatalog: Path) -> None:
    css = utkatalog / "css"
    css.mkdir(exist_ok=True)
    shutil.copyfile(kallor.designsystem / "tokens.css", css / "tokens.css")
    bundle = (kallor.designsystem / "components" / "bundle.css").read_text(encoding="utf-8")
    utan_google = "\n".join(
        rad for rad in bundle.splitlines() if not rad.startswith(GOOGLE_FONTS_IMPORT)
    )
    (css / "bundle.css").write_text(utan_google + "\n", encoding="utf-8")
    shutil.copyfile(kallor.statiskt / "fonts.css", css / "fonts.css")
    shutil.copyfile(kallor.statiskt / "css" / "sajt.css", css / "sajt.css")
    shutil.copytree(kallor.statiskt / "fonts", utkatalog / "fonts", dirs_exist_ok=True)

    bilder = utkatalog / "bilder"
    shutil.copytree(
        kallor.statiskt / "bilder", bilder, ignore=OPUBLICERADE_BILDER, dirs_exist_ok=True
    )
    logotyper = kallor.designsystem / "assets"
    for kalla, mal in (
        ("DJ Piggvar/DJ_Piggvar_Logotyp_Ljus.svg", "dj-piggvar-ljus.svg"),
        ("DJ Piggvar/DJ_Piggvar_Logotyp_Mork.svg", "dj-piggvar-mork.svg"),
        ("DJ Piggvar/DJ_Piggvar_Logotyp_Ljus.png", "dj-piggvar-logotyp.png"),
        ("DJ Piggvar/DJ_Piggvar_Ikon.svg", "dj-piggvar-ikon.svg"),
        ("Logotyper/Zappiamo_Logotyp_Invers.svg", "zappiamo-invers.svg"),
        ("Logotyper/Zappiamo_Logotyp_Primar.svg", "zappiamo-primar.svg"),
    ):
        shutil.copyfile(logotyper / kalla, bilder / mal)
