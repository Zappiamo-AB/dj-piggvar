"""Bygger den statiska sajten i dist/ (research R2, R13, contracts/sajt.md).

Sidregistret växer med varje user story. I skiva 0 finns startsidan och 404.
"""

import shutil
from dataclasses import dataclass
from pathlib import Path

from djpiggvar.foretaget import Foretagsuppgifter
from djpiggvar.gemensamt.adaptrar.mallar import skapa_miljo
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.innehall import InnehallsKalla
from djpiggvar.webbplats.tillampning.bilder import bildkallor

PUBLICERADE_SPRAK = ("sv",)
GOOGLE_FONTS_IMPORT = '@import url("https://fonts.googleapis.com'


@dataclass(frozen=True)
class Kallor:
    """Allt bygget läser. Sökvägarna sätts av kompositionsroten."""

    innehall: InnehallsKalla
    foretag: Foretagsuppgifter
    sprak: Sprakfil
    mallar: Path
    designsystem: Path
    statiskt: Path
    bas_url: str


@dataclass(frozen=True)
class Meta:
    titel: str
    beskrivning: str
    sokvag: str | None  # None = ingen kanonisk URL och noindex (till exempel 404)


def bygg_sajt(kallor: Kallor, utkatalog: Path) -> list[Path]:
    """Skriver alla sidor och tillgångar till `utkatalog` och returnerar de skrivna sidorna."""
    utkatalog.mkdir(parents=True, exist_ok=True)
    _kopiera_tillgangar(kallor, utkatalog)
    return [*_skriv_sidor(kallor, utkatalog)]


def _skriv_sidor(kallor: Kallor, utkatalog: Path) -> list[Path]:
    miljo = skapa_miljo(kallor.mallar)
    miljo.globals.update(
        t=kallor.sprak.text,
        bas_url=kallor.bas_url,
        foretag=kallor.foretag,
        bildkallor=lambda fil: bildkallor(kallor.statiskt / "bilder", fil),
    )
    sidor = kallor.innehall.sidor()
    start = sidor["start"]
    eventtyper = list(kallor.sprak.texter["eventtyper"])

    skrivna = [
        _rendera(
            miljo.get_template("sidor/start.html.j2").render(
                meta=Meta(start.titel.sv, start.beskrivning.sv, "/"),
                sida=start,
                eventtyper=eventtyper,
                senast_uppdaterad=start.uppdaterad,
            ),
            utkatalog / "index.html",
        ),
        _rendera(
            miljo.get_template("sidor/404.html.j2").render(
                meta=Meta(
                    kallor.sprak.text("sidan_finns_inte.titel"),
                    kallor.sprak.text("sidan_finns_inte.beskrivning"),
                    None,
                ),
                senast_uppdaterad=None,
            ),
            utkatalog / "404.html",
        ),
    ]
    return skrivna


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
    shutil.copytree(kallor.statiskt / "bilder", bilder, dirs_exist_ok=True)
    logotyper = kallor.designsystem / "assets"
    for kalla, mal in (
        ("DJ Piggvar/DJ_Piggvar_Logotyp_Ljus.svg", "dj-piggvar-ljus.svg"),
        ("DJ Piggvar/DJ_Piggvar_Logotyp_Mork.svg", "dj-piggvar-mork.svg"),
        ("DJ Piggvar/DJ_Piggvar_Logotyp_Ljus.png", "dj-piggvar-logotyp.png"),
        ("Logotyper/Zappiamo_Logotyp_Invers.svg", "zappiamo-invers.svg"),
        ("Logotyper/Zappiamo_Logotyp_Primar.svg", "zappiamo-primar.svg"),
    ):
        shutil.copyfile(logotyper / kalla, bilder / mal)
