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
from urllib.parse import urlencode, urlsplit

from djpiggvar.foretaget import Foretagsuppgifter
from djpiggvar.forfragningar import Bokningsforfragan, Eventuppgifter
from djpiggvar.gemensamt.adaptrar.klocka import STOCKHOLM
from djpiggvar.gemensamt.adaptrar.mallar import datum, klockslag, kronor, skapa_miljo, tidsintervall
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.prissattning import (
    Kommunkoppling,
    Prisforslag,
    Prisrad,
    Prisregler,
    Tillval,
    radtext_for,
)
from djpiggvar.utskick.tillampning.portar import VillkorsKalla

TEXTMALL = "mejl/{namn}.txt.j2"
HTMLMALL = "mejl/{namn}.html.j2"
STILAR = Path("mejl") / "tokens.toml"
LOGGA = Path("mejl") / "logga.png"
LOGGA_CID = "logga@djpiggvar.zappiamo.se"
PRIS_OCH_BOKA = "/pris-och-boka/"
MARKNING = "pris.exklusive_tillval"
"""Märkningen "exklusive <tillval>" för ett tillval utan pris (US1-13)."""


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
    dj_mottagare: str | None = None
    """Mottagaren av DJ-mejlet. `None` betyder företagets adress (T268)."""


def andra_lank(bas_url: str, event: Eventuppgifter) -> str:
    """Länken till Pris och boka med eventets uppgifter ifyllda (FR-057). Inga personuppgifter."""
    uppgifter = [
        ("eventtyp", event.eventtyp),
        ("datum", event.datum.isoformat()),
        ("starttid", event.starttid.strftime("%H:%M")),
        ("timmar", event.timmar),
        ("postnummer", "".join(event.postnummer.split())),
    ]
    uppgifter += [("tillval", id_) for id_ in sorted(event.tillval)]
    return f"{bas_url}{PRIS_OCH_BOKA}?{urlencode(uppgifter)}"


class JinjaMejl:
    """Bygger de två mejlen för en förfrågan. Skickar ingenting."""

    def __init__(self, mallar: Path, underlag: Mejlunderlag) -> None:
        self._sprak = underlag.sprak
        self._foretag = underlag.foretag
        self._regler = underlag.regler
        self._kommuner = underlag.kommuner
        self._villkor = underlag.villkor
        self._bas_url = underlag.bas_url
        self._dj_mottagare = underlag.dj_mottagare or self._foretag.epost
        self._miljo = skapa_miljo(mallar)
        self._logga = (mallar / LOGGA).read_bytes()
        stilar = tomllib.loads((mallar / STILAR).read_text(encoding="utf-8"))
        self._miljo.globals.update(
            t=self._sprak.text, foretag=self._foretag, bas_url=underlag.bas_url, s=stilar
        )

    def till_dj(self, forfragan: Bokningsforfragan) -> EmailMessage:
        """Mejlet till DJ Piggvar. Ett svar går direkt till besökaren.

        Mejlet är skrivet så att kunden kan läsa det, eftersom DJ:ns svar citerar det (US2-14).
        Över taket för bekräftelser säger det att kunden inte fick någon bekräftelse (FR-059).
        """
        vy = self._vy(forfragan) | {
            "rubrik_dj": self._rubrik_dj(str(forfragan.referens)),
            "over_taket": forfragan.mejl_besokare == "over_taket",
        }
        markning = f"[{self._sprak.text('mejl.markning_amne')}] " if vy["markning"] else ""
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
            till=Address(addr_spec=self._dj_mottagare),
            svara_till=Address(_en_rad(forfragan.kontakt.namn), addr_spec=forfragan.kontakt.epost),
        )
        return self._mejl("till_dj", vy, huvud)

    def _rubrik_dj(self, referens: str) -> str:
        """Rubriken som visar var förfrågan slutar och dialogen börjar i tråden (US2-14)."""
        webbplats = urlsplit(self._bas_url).netloc
        return self._sprak.text("mejl.rubrik_dj", referens=referens, webbplats=webbplats)

    def till_besokare(self, forfragan: Bokningsforfragan) -> EmailMessage:
        """Bekräftelsen till besökaren: en förfrågan och inte en bokning."""
        vy = self._vy(forfragan)
        huvud = Huvud(
            amne=self._sprak.text("mejl.amne_besokare", referens=vy["referens"]),
            fran=Address(self._foretag.varumarke, addr_spec=self._foretag.epost),
            till=Address(addr_spec=forfragan.kontakt.epost),
            svara_till=Address(addr_spec=self._foretag.epost),
        )
        meddelande = self._mejl("till_besokare", vy | {"logga_cid": LOGGA_CID}, huvud)
        self._badda_in_loggan(meddelande)
        return meddelande

    def _badda_in_loggan(self, meddelande: EmailMessage) -> None:
        """HTML-delen blir `multipart/related` med loggan som inbäddad bild (contracts/mejl.md)."""
        html_del = list(meddelande.iter_parts())[1]
        html_del.add_related(
            self._logga, "image", "png", cid=f"<{LOGGA_CID}>", disposition="inline"
        )

    def _mejl(self, mall: str, vy: dict[str, Any], huvud: Huvud) -> EmailMessage:
        meddelande = EmailMessage()
        meddelande["Subject"] = huvud.amne
        meddelande["From"] = huvud.fran
        meddelande["To"] = huvud.till
        meddelande["Reply-To"] = huvud.svara_till
        text = self._miljo.get_template(TEXTMALL.format(namn=mall)).render(v=vy)
        # Quoted-printable håller textdelen i 7 bitar. Utan `cte` väljer `email` 8 bitar när
        # alla rader är korta, och då når å, ä och ö mottagaren bara om varje led klarar 8 bitar.
        meddelande.set_content(text, cte="quoted-printable")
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
            "exklusive_tillval": self._markningar(forslag),
            "markning": forslag.kraver_kompletterande_offert,
            "orsaker": self._orsaker(forslag),
            "prisversion": forslag.prisversion,
            "villkor_datum": datum(self._villkor.galler_fran()),
            "andra_lank": andra_lank(self._bas_url, event),
        }

    def _rad(self, rad: Prisrad) -> Visningsrad:
        radtext = radtext_for(self._regler, rad)
        text = self._sprak.text(radtext.text_id, antal=radtext.antal, timmar=radtext.timmar)
        belopp = None if rad.belopp_inkl_moms is None else kronor(rad.belopp_inkl_moms)
        return Visningsrad(text, belopp)

    def _orsaker(self, forslag: Prisforslag) -> tuple[str, ...]:
        """Orsakerna till märkningen: platsen och namnet på varje tillval utan pris."""
        plats = (self._sprak.text("mejl.orsak_plats"),) if forslag.exklusive_resa else ()
        tillval = self._tillval_utan_pris(forslag)
        return plats + tuple(self._sprak.text(f"tillvalsnamn.{t.id}") for t in tillval)

    def _markningar(self, forslag: Prisforslag) -> tuple[str, ...]:
        """Märkningen "exklusive <tillval>" för varje valt tillval utan pris (US1-13)."""
        t = self._sprak.text
        tillval = self._tillval_utan_pris(forslag)
        return tuple(t(MARKNING, tillval=t(val.markningsnamn_text_id)) for val in tillval)

    def _tillval_utan_pris(self, forslag: Prisforslag) -> tuple[Tillval, ...]:
        """De valda tillvalen utan pris, i prisreglernas ordning."""
        return tuple(t for t in self._regler.tillval if t.id in forslag.exklusive_tillval)
