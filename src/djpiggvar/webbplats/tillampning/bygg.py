"""Bygger den statiska sajten i dist/ (research R2, R13, contracts/sajt.md).

Sidregistret växer med varje user story: startsidan, Pris och boka (US1), eventtypsidorna,
Om oss och Vanliga frågor (US3) och 404.
"""

import json
import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from jinja2 import Environment

from djpiggvar.foretaget import Foretagsuppgifter
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.innehall import Eventtyp, FelIInnehall, Fraga, InnehallsKalla, Sida, Tillvalstext
from djpiggvar.prissattning import Prisregler
from djpiggvar.webbplats.tillampning import eventtypssidor, om_oss, pris_och_boka, vanliga_fragor
from djpiggvar.webbplats.tillampning.bilder import bildkallor
from djpiggvar.webbplats.tillampning.kontroll import eventtyper_med_innehall, fragor_med_alla_amnen
from djpiggvar.webbplats.tillampning.meta import Meta
from djpiggvar.webbplats.tillampning.platshallare import Ifyllning
from djpiggvar.webbplats.tillampning.platshallare import Kallor as Platshallarkallor
from djpiggvar.webbplats.tillampning.sidmiljo import Sidunderlag, skapa_sidmiljo

PUBLICERADE_SPRAK = ("sv",)
GOOGLE_FONTS_IMPORT = '@import url("https://fonts.googleapis.com'


@dataclass(frozen=True)
class Kallor:
    """Allt bygget läser. Sökvägarna sätts av kompositionsroten."""

    innehall: InnehallsKalla
    foretag: Foretagsuppgifter
    prisregler: Prisregler
    sprak: Sprakfil
    mallar: Path
    designsystem: Path
    statiskt: Path
    bas_url: str
    faltregler: Mapping[str, Mapping[str, str | int]]


@dataclass(frozen=True)
class IfylltInnehall:
    """Sidorna, eventtyperna, frågorna och tillvalstexterna med platshållarna ifyllda, så att
    mallen, meta-taggarna och JSON-LD får samma text (contracts/innehallsmodell.md)."""

    sidor: Mapping[str, Sida]
    eventtyper: list[Eventtyp]
    fragor: list[Fraga]
    tillvalstexter: Mapping[str, Tillvalstext]


def bygg_sajt(kallor: Kallor, utkatalog: Path) -> list[Path]:
    """Skriver alla sidor och tillgångar till `utkatalog` och returnerar de skrivna sidorna."""
    utkatalog.mkdir(parents=True, exist_ok=True)
    _kopiera_tillgangar(kallor, utkatalog)
    miljo = skapa_sidmiljo(
        Sidunderlag(kallor.mallar, kallor.sprak, kallor.foretag, kallor.bas_url, kallor.faltregler)
    )
    miljo.globals["bildkallor"] = lambda fil: bildkallor(kallor.statiskt / "bilder", fil)
    _skriv_villkorsdatum(kallor, utkatalog)
    innehall = _ifyllt_innehall(kallor)
    return [
        _rendera(_startsidan(innehall, miljo), utkatalog / "index.html"),
        *_eventtypssidor(innehall.eventtyper, miljo, utkatalog),
        _rendera(
            pris_och_boka.rendera(
                miljo,
                pris_och_boka.Sidunderlag(kallor.prisregler, kallor.sprak, innehall.tillvalstexter),
                pris_och_boka.Kalkylatorlage(),
            ),
            utkatalog / pris_och_boka.SOKVAG.strip("/") / "index.html",
        ),
        _rendera(
            om_oss.rendera(miljo, innehall.sidor[om_oss.SID_ID], kallor.bas_url),
            utkatalog / om_oss.SID_ID / "index.html",
        ),
        _rendera(
            _vanliga_fragor(innehall, miljo, kallor.bas_url),
            utkatalog / vanliga_fragor.SID_ID / "index.html",
        ),
        _rendera(_sidan_finns_inte(kallor, miljo), utkatalog / "404.html"),
    ]


def _ifyllt_innehall(kallor: Kallor) -> IfylltInnehall:
    """Innehållet med platshållarna ifyllda. Kontrollerna att varje eventtyp, varje ämne och
    varje tillval har innehåll görs först (data-model.md avsnitt 7)."""
    ifyllning = Ifyllning(Platshallarkallor(kallor.prisregler, kallor.sprak, kallor.foretag))
    eventtyper = eventtyper_med_innehall(kallor.prisregler.eventtyper, kallor.innehall.eventtyper())
    fragor = fragor_med_alla_amnen(kallor.innehall.fragor())
    return IfylltInnehall(
        sidor={sid_id: ifyllning.sida(sida) for sid_id, sida in kallor.innehall.sidor().items()},
        eventtyper=[ifyllning.eventtyp(eventtyp) for eventtyp in eventtyper],
        fragor=[ifyllning.fraga(fraga) for fraga in fragor],
        tillvalstexter={
            tillval_id: ifyllning.tillvalstext(text)
            for tillval_id, text in _tillvalstexter(kallor).items()
        },
    )


def _tillvalstexter(kallor: Kallor) -> Mapping[str, Tillvalstext]:
    """Texten för varje tillval i prisreglerna. Saknas en stoppas bygget (FR-050)."""
    texter = kallor.innehall.tillvalstexter()
    for tillval in kallor.prisregler.tillval:
        if tillval.id not in texter:
            raise FelIInnehall(
                f"Tillvalet '{tillval.id}' saknar text (dokumenttypen tillval_text)."
            )
    return texter


def _skriv_villkorsdatum(kallor: Kallor, utkatalog: Path) -> None:
    """`/bokningsvillkor.json`: datumet i bekräftelsemejlet (contracts/sajt.md)."""
    galler_fran = kallor.innehall.bokningsvillkor().galler_fran.isoformat()
    (utkatalog / "bokningsvillkor.json").write_text(
        json.dumps({"galler_fran": galler_fran}) + "\n", encoding="utf-8"
    )


def _eventtypssidor(eventtyper: list[Eventtyp], miljo: Environment, utkatalog: Path) -> list[Path]:
    return [
        _rendera(
            eventtypssidor.rendera(miljo, eventtyp),
            utkatalog / eventtypssidor.ADRESSER[eventtyp.id].strip("/") / "index.html",
        )
        for eventtyp in eventtyper
    ]


def _startsidan(innehall: IfylltInnehall, miljo: Environment) -> str:
    start = innehall.sidor["start"]
    return miljo.get_template("sidor/start.html.j2").render(
        meta=Meta(start.titel.sv, start.beskrivning.sv, "/"),
        sida=start,
        eventtyper=innehall.eventtyper,
        adresser=eventtypssidor.ADRESSER,
        senast_uppdaterad=start.uppdaterad,
    )


def _vanliga_fragor(innehall: IfylltInnehall, miljo: Environment, bas_url: str) -> str:
    sida = innehall.sidor[vanliga_fragor.SID_ID]
    return vanliga_fragor.rendera(miljo, sida, innehall.fragor, bas_url)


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
