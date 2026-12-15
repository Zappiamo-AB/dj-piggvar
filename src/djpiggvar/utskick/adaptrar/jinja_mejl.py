"""Mejlen till DJ Piggvar och besökaren, renderade med Jinja2 (T074, contracts/mejl.md).

Varje mejl är `multipart/alternative` med en textdel och en enkel HTML-del. Beloppen kommer
från prisförslaget som är sparat i förfrågan, aldrig från webbläsaren (FR-014).
Skickandet via SES görs av en annan adapter (T075).
"""

import tomllib
from dataclasses import dataclass
from email.headerregistry import Address
from email.message import EmailMessage
from pathlib import Path
from typing import Any

from djpiggvar.foretaget import Foretagsuppgifter
from djpiggvar.forfragningar import Bokningsforfragan
from djpiggvar.gemensamt.adaptrar.klocka import STOCKHOLM
from djpiggvar.gemensamt.adaptrar.mallar import datum, klockslag, kronor, skapa_miljo, tidsintervall
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.prissattning import Kommunkoppling, Prisrad, Prisregler
from djpiggvar.utskick.tillampning.portar import VillkorsKalla

TEXTMALL = "mejl/{namn}.txt.j2"
HTMLMALL = "mejl/{namn}.html.j2"
STILAR = Path("mejl") / "tokens.toml"


@dataclass(frozen=True)
class Visningsrad:
    text: str
    belopp: str | None


def _en_rad(text: str) -> str:
    """Namnet på en rad, utan radbrytningar som kunde ge en ny rubrik i mejlet."""
    return " ".join(text.split())


@dataclass(frozen=True)
class Huvud:
    """Det som står i mejlets huvud."""

    amne: str
    fran: Address
    till: Address
    svara_till: Address


@dataclass(frozen=True)
class Mejlunderlag:
    """Det som mejlen byggs av, förutom mallarna."""

    sprak: Sprakfil
    foretag: Foretagsuppgifter
    regler: Prisregler
    kommuner: Kommunkoppling
    bas_url: str
    villkor: VillkorsKalla


class JinjaMejl:
    """Bygger de två mejlen för en förfrågan. Skickar ingenting."""

    def __init__(self, mallar: Path, underlag: Mejlunderlag) -> None:
        self._sprak = underlag.sprak
        self._foretag = underlag.foretag
        self._regler = underlag.regler
        self._kommuner = underlag.kommuner
        self._villkor = underlag.villkor
        self._miljo = skapa_miljo(mallar)
        stilar = tomllib.loads((mallar / STILAR).read_text(encoding="utf-8"))
        self._miljo.globals.update(
            t=self._sprak.text, foretag=self._foretag, bas_url=underlag.bas_url, s=stilar
        )

    def till_dj(self, forfragan: Bokningsforfragan) -> EmailMessage:
        """Mejlet till DJ Piggvar. Ett svar går direkt till besökaren."""
        vy = self._vy(forfragan)
        markning = f"[{self._sprak.text('mejl.markning')}] " if vy["markning"] else ""
        amne = self._sprak.text(
            "mejl.amne_dj",
            referens=vy["referens"],
            eventtyp=vy["eventtyp"],
            datum=vy["datum"],
            kommun=vy["plats"],
        )
        huvud = Huvud(
            amne=markning + amne,
            fran=Address(
                self._sprak.text("mejl.avsandare_dj", varumarke=self._foretag.varumarke),
                addr_spec=self._foretag.epost,
            ),
            till=Address(addr_spec=self._foretag.epost),
            svara_till=Address(_en_rad(forfragan.kontakt.namn), addr_spec=forfragan.kontakt.epost),
        )
        return self._mejl("till_dj", vy, huvud)

    def till_besokare(self, forfragan: Bokningsforfragan) -> EmailMessage:
        """Bekräftelsen till besökaren: en förfrågan och inte en bokning."""
        vy = self._vy(forfragan)
        huvud = Huvud(
            amne=self._sprak.text("mejl.amne_besokare", referens=vy["referens"]),
            fran=Address(self._foretag.varumarke, addr_spec=self._foretag.epost),
            till=Address(addr_spec=forfragan.kontakt.epost),
            svara_till=Address(addr_spec=self._foretag.epost),
        )
        return self._mejl("till_besokare", vy, huvud)

    def _mejl(self, mall: str, vy: dict[str, Any], huvud: Huvud) -> EmailMessage:
        meddelande = EmailMessage()
        meddelande["Subject"] = huvud.amne
        meddelande["From"] = huvud.fran
        meddelande["To"] = huvud.till
        meddelande["Reply-To"] = huvud.svara_till
        meddelande.set_content(self._miljo.get_template(TEXTMALL.format(namn=mall)).render(v=vy))
        meddelande.add_alternative(
            self._miljo.get_template(HTMLMALL.format(namn=mall)).render(v=vy, rubrik=huvud.amne),
            subtype="html",
        )
        return meddelande

    def _vy(self, forfragan: Bokningsforfragan) -> dict[str, Any]:
        """Allt mallarna visar, färdigformaterat."""
        t = self._sprak.text
        event = forfragan.event
        forslag = forfragan.prisforslag
        return {
            "referens": str(forfragan.referens),
            "skickad": t(
                "mejl.skickad_tid",
                datum=datum(forfragan.skapad.astimezone(STOCKHOLM).date()),
                tid=klockslag(forfragan.skapad),
            ),
            "namn": _en_rad(forfragan.kontakt.namn),
            "kundtyp": t(f"mejl.kundtyp_{forfragan.kontakt.kundtyp}"),
            "epost": forfragan.kontakt.epost,
            "telefon": forfragan.kontakt.telefon,
            "fakturering": forfragan.fakturering,
            "eventtyp": t(f"eventtyper.{event.eventtyp}"),
            "datum": datum(event.datum),
            "tid": tidsintervall(event.starttid, event.timmar),
            "timmar": t("mejl.antal_timmar", timmar=event.timmar),
            "adress": event.adress,
            "postnummer": event.postnummer,
            "kommun": self._kommuner.kommunnamn_for(forslag.kommunkod),
            "plats": self._kommuner.plats_for(event.postnummer),
            "zon": t(f"mejl.zon_{forslag.zon}"),
            "gaster": None
            if event.antal_gaster is None
            else t("mejl.gaster", antal=event.antal_gaster),
            "fritext": event.fritext,
            "rader": tuple(self._rad(rad) for rad in forslag.rader),
            "summa": kronor(forslag.summa_inkl_moms),
            "moms": kronor(forslag.moms),
            "exklusive_resa": forslag.exklusive_resa,
            "exklusive_silent_disco": forslag.exklusive_silent_disco,
            "markning": forslag.kraver_kompletterande_offert,
            "orsaker": self._orsaker(forslag.exklusive_resa, forslag.exklusive_silent_disco),
            "prisversion": forslag.prisversion,
            "villkor_datum": datum(self._villkor.galler_fran()),
        }

    def _rad(self, rad: Prisrad) -> Visningsrad:
        text = self._sprak.text(
            rad.text_id, antal=rad.antal, timmar=self._regler.grundpaket.ingaende_timmar
        )
        belopp = None if rad.belopp_inkl_moms is None else kronor(rad.belopp_inkl_moms)
        return Visningsrad(text, belopp)

    def _orsaker(self, resa: bool, silent_disco: bool) -> tuple[str, ...]:
        orsaker: list[str] = []
        if resa:
            orsaker.append(self._sprak.text("mejl.orsak_plats"))
        if silent_disco:
            orsaker.append(self._sprak.text("mejl.orsak_silent_disco"))
        return tuple(orsaker)
