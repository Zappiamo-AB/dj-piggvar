"""Användningsfallet ta_emot_forfragan (T069, T220, T223, research R5, R7 och R10, FR-056).

Ordningen är (1) omräkning av priset, där ett ogiltigt event stoppar, (2) honeypot, (3) läsning
av dubblettnyckeln, (4) begränsningarna, (5) jämförelse med visad summa och (6) sparande med
nyckeln från steg 3. Priset räknas en gång (T223). Ett väntat utfall returneras som ett värde.
Tekniska fel är undantag.

Förfrågningsarkivet är minnesvarianten. Testerna ser vad som sparades genom en underklass som
noterar varje lyckad sparning.
"""

import dataclasses
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.forfragningar import (
    EPOST_DYGN,
    IP_TIMME,
    Begransad,
    Bokningsforfragan,
    HoneypotIfylld,
    Inskick,
    MojligDubblett,
    Mottagen,
    OgiltigtEvent,
    PrisAndrat,
    Referens,
    ReferensKrock,
    dubblettnyckel,
    las_bokningsforfragan,
    ta_emot_forfragan,
)
from djpiggvar.forfragningar.adaptrar.minne_forfragningar import MinnesForfragningar
from djpiggvar.forfragningar.doman.referens import CROCKFORD_BASE32, Slump
from djpiggvar.forfragningar.doman.varden import Forfragningsuppgifter
from djpiggvar.forfragningar.tillampning import ta_emot as ta_emot_modul
from djpiggvar.forfragningar.tillampning.portar import Sparad, Sparresultat
from djpiggvar.forfragningar.tillampning.ta_emot import Beroenden
from djpiggvar.gemensamt.adaptrar.minne_begransning import MinnesBegransning
from djpiggvar.gemensamt.tillampning.begransning import RaknarenSvararInte
from djpiggvar.gemensamt.tillampning.klocka import Klocka
from djpiggvar.prissattning import (
    Faltfel,
    JsonKommunKalla,
    Prisberakning,
    Prisforfragan,
    Prisforslag,
    TomlPrisregelKalla,
)

PROJEKTROT = Path(__file__).resolve().parents[3]
IDAG = date(2027, 3, 1)
NU = datetime(2027, 3, 1, 12, 0, tzinfo=UTC)
IP = "198.51.100.10"
TIO_MINUTER = timedelta(minutes=10)


class FastKlocka:
    """En klocka som står still tills testet flyttar den."""

    def __init__(self, tid: datetime) -> None:
        self.tid = tid

    def nu(self) -> datetime:
        return self.tid


class SparandeArkiv(MinnesForfragningar):
    """Minnesvarianten, som också noterar varje förfrågan som sparades."""

    def __init__(self) -> None:
        super().__init__()
        self.sparade: list[Bokningsforfragan] = []

    def spara(
        self,
        forfragan: Bokningsforfragan,
        dubblettnyckel: str,
        skicka_igen: Referens | None,
    ) -> Sparresultat:
        resultat = super().spara(forfragan, dubblettnyckel=dubblettnyckel, skicka_igen=skicka_igen)
        if resultat == Sparad():
            self.sparade.append(forfragan)
        return resultat


class HinnerInteLasa(SparandeArkiv):
    """Två samtidiga inskick: båda läser nyckeln innan någon av dem har sparat den."""

    def gallande_dubblett(self, dubblettnyckel: str, nu: datetime) -> MojligDubblett | None:
        del dubblettnyckel, nu
        return None


class RaknandeBegransning(MinnesBegransning):
    """Räknarna i minnet, som också noterar varje nyckel som räknades."""

    def __init__(self) -> None:
        super().__init__()
        self.anrop: list[str] = []

    def oka(self, nyckel: str, radera_efter: int) -> int:
        self.anrop.append(nyckel)
        return super().oka(nyckel, radera_efter)


class SvararInte:
    """Räknarna går inte att nå."""

    def oka(self, nyckel: str, radera_efter: int) -> int:
        raise RaknarenSvararInte("DynamoDB svarar inte")


class RaknandePrisberakning(Prisberakning):
    """Prisberäkningen med de riktiga prisreglerna, som också räknar sina uträkningar."""

    def __init__(self, idag: date = IDAG) -> None:
        super().__init__(
            TomlPrisregelKalla(PROJEKTROT / "config" / "prisregler.toml"),
            JsonKommunKalla(PROJEKTROT / "data" / "postnummer.json"),
            idag=lambda: idag,
        )
        self.antal_utrakningar = 0

    def rakna_ut(self, forfragan: Prisforfragan) -> Prisforslag:
        self.antal_utrakningar += 1
        return super().rakna_ut(forfragan)


def _slump(*referenser: str) -> Slump:
    """Slumpen som ger referenserna i tur och ordning."""
    index: Iterator[int] = iter(
        CROCKFORD_BASE32.index(tecken) for ref in referenser for tecken in ref.removeprefix("DP-")
    )
    return lambda _grans: next(index)


@dataclasses.dataclass
class Miljo:
    """Användningsfallets beroenden, som testet kan titta i och ändra."""

    arkiv: SparandeArkiv
    begransning: RaknandeBegransning
    klocka: FastKlocka
    prisberakning: RaknandePrisberakning

    def beroenden(self, slump: Slump | None = None, **andringar: Any) -> Beroenden:
        klocka: Klocka = self.klocka
        falt: dict[str, Any] = {
            "prisberakning": self.prisberakning,
            "begransning": self.begransning,
            "repository": self.arkiv,
            "klocka": klocka,
            **andringar,
        }
        if slump is not None:
            falt["slump"] = slump
        return Beroenden(**falt)

    def ta_emot(self, inskick: Inskick, slump: Slump | None = None, **andringar: Any) -> object:
        return ta_emot_forfragan(inskick, IP, self.beroenden(slump, **andringar))


@pytest.fixture
def miljo() -> Miljo:
    return Miljo(
        arkiv=SparandeArkiv(),
        begransning=RaknandeBegransning(),
        klocka=FastKlocka(NU),
        prisberakning=RaknandePrisberakning(),
    )


def _inskick(data: dict[str, Any], prisforslag: Prisforslag, **andringar: Any) -> Inskick:
    """Ett inskick med den summa och prisversion som besökaren såg."""
    data = {
        **data,
        "visad_summa_inkl_moms": prisforslag.summa_inkl_moms,
        "prisversion": prisforslag.prisversion,
        **andringar,
    }
    return las_bokningsforfragan(data)


@pytest.fixture
def inskick(privat: dict[str, Any], prisforslag: Prisforslag) -> Inskick:
    return _inskick(privat, prisforslag)


def _skicka_igen(inskick: Inskick, referens: Referens) -> Inskick:
    return dataclasses.replace(inskick, skicka_igen=referens)


# --- Mottagen (US2-1, US2-2, US2-8) ---


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_giltig_forfragan_tas_emot_med_referens(miljo: Miljo, inskick: Inskick) -> None:
    utfall = miljo.ta_emot(inskick)

    assert isinstance(utfall, Mottagen)
    assert len(miljo.arkiv.sparade) == 1
    sparad = miljo.arkiv.sparade[0]
    assert utfall.referens == sparad.referens
    assert sparad.mejl_dj == "vantar"
    assert sparad.mejl_besokare == "vantar"
    assert sparad.kontakt == inskick.uppgifter.kontakt
    assert sparad.event == inskick.uppgifter.event


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_forfragan_far_tiden_fran_klockan(miljo: Miljo, inskick: Inskick) -> None:
    miljo.ta_emot(inskick)

    assert miljo.arkiv.sparade[0].skapad == NU


@pytest.mark.scenario("001", "us2_s2")
def test_us2_s2_priset_ar_omraknat_av_servern(
    miljo: Miljo, inskick: Inskick, prisforslag: Prisforslag
) -> None:
    utfall = miljo.ta_emot(inskick)

    assert isinstance(utfall, Mottagen)
    assert utfall.prisforslag == prisforslag
    assert miljo.arkiv.sparade[0].prisforslag == prisforslag


@pytest.mark.scenario("001", "us2_s8")
def test_us2_s8_foretag_sparas_med_fakturering(miljo: Miljo, foretag: dict[str, Any]) -> None:
    forslag = miljo.prisberakning.rakna_ut(las_bokningsforfragan(foretag).prisforfragan)
    utfall = miljo.ta_emot(_inskick(foretag, forslag))

    assert isinstance(utfall, Mottagen)
    fakturering = miljo.arkiv.sparade[0].fakturering
    assert fakturering is not None
    assert fakturering.foretagsnamn == "Testbolaget AB"
    assert str(fakturering.organisationsnummer) == "556677-8899"
    assert fakturering.fakturaadress == "Box 1, 581 01 Linköping"
    assert fakturering.fakturareferens == "Projekt 42"


@pytest.mark.scenario("001", "us2_s16")
def test_us2_s16_klubb_med_tillval_sparas_utan_tillval(
    miljo: Miljo, privat: dict[str, Any]
) -> None:
    """FR-060: tillvalen tas bort och priset räknas för klubb, 4 000 kr i Linköping."""
    klubb = {**privat, "eventtyp": "klubb", "tillval": ["toppar", "discoljus"]}
    utfall = miljo.ta_emot(las_bokningsforfragan(klubb))

    assert isinstance(utfall, Mottagen)
    sparad = miljo.arkiv.sparade[0]
    assert sparad.event.tillval == frozenset()
    assert [rad.typ for rad in sparad.prisforslag.rader] == ["grundpaket"]
    assert sparad.prisforslag.summa_inkl_moms == 4000
    assert utfall.prisforslag == sparad.prisforslag


def test_skicka_igen_saknas_om_besokaren_inte_har_svarat_ja(inskick: Inskick) -> None:
    assert inskick.skicka_igen is None


def test_dubblettnyckeln_pekar_pa_den_sparade_forfragan(miljo: Miljo, inskick: Inskick) -> None:
    utfall = miljo.ta_emot(inskick)

    assert isinstance(utfall, Mottagen)
    nyckel = dubblettnyckel(inskick.uppgifter)
    assert miljo.arkiv.gallande_dubblett(nyckel, NU) == MojligDubblett(utfall.referens, NU)


# --- Honeypot (US2-7) ---


@pytest.mark.scenario("001", "us2_s7")
def test_us2_s7_honeypot_ser_lyckad_ut_men_inget_sparas_eller_raknas(
    miljo: Miljo, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    spam = _inskick(privat, prisforslag, webbplats="https://spam.example")

    utfall = miljo.ta_emot(spam)

    assert utfall == HoneypotIfylld(prisforslag=prisforslag)
    assert miljo.arkiv.sparade == []
    assert miljo.begransning.anrop == []
    assert miljo.arkiv.gallande_dubblett(dubblettnyckel(spam.uppgifter), NU) is None


@pytest.mark.scenario("001", "us2_s7")
def test_us2_s7_honeypot_har_det_utraknade_priset_for_det_falska_kvittot(
    miljo: Miljo, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    """Ägarens beslut 2026-12-13 (T223): kvittot vid honeypot visar det uträknade priset,
    också när den visade summan är en annan."""
    spam = _inskick(
        privat,
        prisforslag,
        webbplats="https://spam.example",
        visad_summa_inkl_moms=prisforslag.summa_inkl_moms - 500,
    )

    assert miljo.ta_emot(spam) == HoneypotIfylld(prisforslag=prisforslag)


def test_honeypot_provas_fore_dubblettnyckeln(
    miljo: Miljo, inskick: Inskick, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    miljo.ta_emot(inskick)
    spam = _inskick(privat, prisforslag, webbplats="https://spam.example")

    assert miljo.ta_emot(spam) == HoneypotIfylld(prisforslag=prisforslag)


# --- Ogiltigt event (US2-5, T223) ---


@pytest.mark.scenario("001", "us2_s5")
def test_us2_s5_ogiltigt_event_ger_felen_och_inget_sparas_eller_raknas(
    miljo: Miljo, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    okant_postnummer = _inskick(privat, prisforslag, postnummer="000 00")

    utfall = miljo.ta_emot(okant_postnummer)

    assert utfall == OgiltigtEvent(fel=(Faltfel("postnummer", "fel.postnummer_finns_inte"),))
    assert miljo.arkiv.sparade == []
    assert miljo.begransning.anrop == []
    assert miljo.arkiv.gallande_dubblett(dubblettnyckel(okant_postnummer.uppgifter), NU) is None


@pytest.mark.scenario("001", "us2_s7")
def test_us2_s7_ogiltigt_event_provas_fore_honeypot(
    miljo: Miljo, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    """Ägarens beslut 2026-12-13 (T223): ett ogiltigt event ger 422 även vid honeypot."""
    spam = _inskick(privat, prisforslag, postnummer="000 00", webbplats="https://spam.example")

    utfall = miljo.ta_emot(spam)

    assert utfall == OgiltigtEvent(fel=(Faltfel("postnummer", "fel.postnummer_finns_inte"),))


def test_ogiltigt_event_provas_fore_dubblettnyckeln(
    miljo: Miljo, inskick: Inskick, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    """Samma event, som var giltigt för en stund sedan, har nu ett passerat datum."""
    assert isinstance(miljo.ta_emot(inskick), Mottagen)
    miljo.prisberakning = RaknandePrisberakning(idag=date(2027, 7, 1))

    utfall = miljo.ta_emot(_inskick(privat, prisforslag))

    assert utfall == OgiltigtEvent(fel=(Faltfel("datum", "fel.datum_passerat"),))
    assert len(miljo.arkiv.sparade) == 1


# --- Möjlig dubblett (US2-9, FR-056) ---


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_samma_forfragan_inom_10_minuter_ger_fragan(miljo: Miljo, inskick: Inskick) -> None:
    forsta = miljo.ta_emot(inskick)
    assert isinstance(forsta, Mottagen)
    miljo.klocka.tid = NU + timedelta(minutes=3)

    utfall = miljo.ta_emot(inskick)

    assert utfall == MojligDubblett(referens=forsta.referens, skapad=NU)
    assert len(miljo.arkiv.sparade) == 1


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_andrade_ovriga_falt_ger_ocksa_fragan(
    miljo: Miljo, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    forsta = miljo.ta_emot(_inskick(privat, prisforslag))
    assert isinstance(forsta, Mottagen)
    rattad = _inskick(
        privat,
        prisforslag,
        namn="Testa Rättad",
        telefon="070-765 43 21",
        adress="Lillgatan 2, Linköping",
        fritext="Vi vill ha mycket disco.",
        epost="TESTA@Exempel.se",
    )

    utfall = miljo.ta_emot(rattad)

    assert utfall == MojligDubblett(referens=forsta.referens, skapad=NU)
    assert len(miljo.arkiv.sparade) == 1


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_ett_annat_event_ger_ingen_fraga(
    miljo: Miljo, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    miljo.ta_emot(_inskick(privat, prisforslag))

    utfall = miljo.ta_emot(_inskick(privat, prisforslag, starttid="21:00"))

    assert isinstance(utfall, Mottagen)
    assert len(miljo.arkiv.sparade) == 2


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_exakt_10_minuter_gammal_nyckel_ger_fragan(miljo: Miljo, inskick: Inskick) -> None:
    forsta = miljo.ta_emot(inskick)
    assert isinstance(forsta, Mottagen)
    miljo.klocka.tid = NU + TIO_MINUTER

    assert miljo.ta_emot(inskick) == MojligDubblett(referens=forsta.referens, skapad=NU)


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_nyckel_aldre_an_10_minuter_som_inte_ar_raderad_ger_ingen_fraga(
    miljo: Miljo, inskick: Inskick
) -> None:
    forsta = miljo.ta_emot(inskick)
    assert isinstance(forsta, Mottagen)
    miljo.klocka.tid = NU + TIO_MINUTER + timedelta(seconds=1)

    utfall = miljo.ta_emot(inskick)

    assert isinstance(utfall, Mottagen)
    assert utfall.referens != forsta.referens
    assert len(miljo.arkiv.sparade) == 2


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_ja_med_skicka_igen_sparar_en_ny_forfragan_med_ny_referens(
    miljo: Miljo, inskick: Inskick
) -> None:
    forsta = miljo.ta_emot(inskick)
    assert isinstance(forsta, Mottagen)
    miljo.klocka.tid = NU + timedelta(minutes=2)
    fraga = miljo.ta_emot(inskick)
    assert isinstance(fraga, MojligDubblett)

    utfall = miljo.ta_emot(_skicka_igen(inskick, fraga.referens))

    assert isinstance(utfall, Mottagen)
    assert utfall.referens != forsta.referens
    assert [f.referens for f in miljo.arkiv.sparade] == [forsta.referens, utfall.referens]
    assert miljo.arkiv.sparade[1].skapad == NU + timedelta(minutes=2)


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_skicka_igen_med_fel_referens_ger_fragan_igen(
    miljo: Miljo, inskick: Inskick
) -> None:
    forsta = miljo.ta_emot(inskick)
    assert isinstance(forsta, Mottagen)

    utfall = miljo.ta_emot(_skicka_igen(inskick, Referens("DP-ZZZZZZ")))

    assert utfall == MojligDubblett(referens=forsta.referens, skapad=NU)
    assert len(miljo.arkiv.sparade) == 1


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_ett_andra_ja_med_samma_referens_ger_fragan_om_den_nya(
    miljo: Miljo, inskick: Inskick
) -> None:
    forsta = miljo.ta_emot(inskick)
    assert isinstance(forsta, Mottagen)
    miljo.klocka.tid = NU + timedelta(minutes=1)
    ja = _skicka_igen(inskick, forsta.referens)
    andra = miljo.ta_emot(ja)
    assert isinstance(andra, Mottagen)

    utfall = miljo.ta_emot(ja)

    assert utfall == MojligDubblett(referens=andra.referens, skapad=NU + timedelta(minutes=1))
    assert len(miljo.arkiv.sparade) == 2


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_tva_samtidiga_inskick_ger_bara_en_forfragan(miljo: Miljo, inskick: Inskick) -> None:
    miljo.arkiv = HinnerInteLasa()

    forsta = miljo.ta_emot(inskick)
    andra = miljo.ta_emot(inskick)

    assert isinstance(forsta, Mottagen)
    assert andra == MojligDubblett(referens=forsta.referens, skapad=NU)
    assert len(miljo.arkiv.sparade) == 1


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_mojlig_dubblett_raknas_inte_mot_begransningarna(
    miljo: Miljo, inskick: Inskick
) -> None:
    miljo.ta_emot(inskick)
    raknade = len(miljo.begransning.anrop)

    for minut in range(1, 6):
        miljo.klocka.tid = NU + timedelta(minutes=minut)
        assert isinstance(miljo.ta_emot(inskick), MojligDubblett)

    assert len(miljo.begransning.anrop) == raknade


@pytest.mark.scenario("001", "us2_s9")
def test_us2_s9_ja_med_skicka_igen_raknas_mot_begransningarna(
    miljo: Miljo, inskick: Inskick
) -> None:
    forsta = miljo.ta_emot(inskick)
    assert isinstance(forsta, Mottagen)
    raknade = len(miljo.begransning.anrop)

    miljo.ta_emot(_skicka_igen(inskick, forsta.referens))

    # De tre gränserna per avsändare, och taket för bekräftelser när förfrågan sparas (FR-059).
    assert len(miljo.begransning.anrop) == raknade + 4


# --- Begränsningar (FR-018, research R7) ---


def test_den_fjarde_fran_samma_epost_samma_dygn_ar_begransad(
    miljo: Miljo, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    for starttid in ("18:00", "19:00", "20:00"):
        assert isinstance(miljo.ta_emot(_inskick(privat, prisforslag, starttid=starttid)), Mottagen)

    utfall = miljo.ta_emot(_inskick(privat, prisforslag, starttid="21:00"))

    assert utfall == Begransad(regel=EPOST_DYGN)
    assert len(miljo.arkiv.sparade) == 3


def test_begransad_lamnar_ingen_dubblettnyckel_efter_sig(
    miljo: Miljo, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    for i in range(5):
        andra = _inskick(privat, prisforslag, epost=f"person{i}@exempel.se")
        assert isinstance(miljo.ta_emot(andra), Mottagen)
    sjatte = _inskick(privat, prisforslag, epost="sjatte@exempel.se")

    utfall = miljo.ta_emot(sjatte)

    assert utfall == Begransad(regel=IP_TIMME)
    assert miljo.arkiv.gallande_dubblett(dubblettnyckel(sjatte.uppgifter), NU) is None
    assert len(miljo.arkiv.sparade) == 5


def test_begransningarna_provas_fore_jamforelsen_med_visad_summa(
    miljo: Miljo, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    for starttid in ("18:00", "19:00", "20:00"):
        miljo.ta_emot(_inskick(privat, prisforslag, starttid=starttid))
    fel_pris = _inskick(
        privat,
        prisforslag,
        starttid="21:00",
        visad_summa_inkl_moms=prisforslag.summa_inkl_moms + 100,
    )

    assert miljo.ta_emot(fel_pris) == Begransad(regel=EPOST_DYGN)


def test_raknaren_svarar_inte_ger_undantag_och_inget_sparas(miljo: Miljo, inskick: Inskick) -> None:
    with pytest.raises(RaknarenSvararInte):
        miljo.ta_emot(inskick, begransning=SvararInte())

    assert miljo.arkiv.sparade == []
    assert miljo.arkiv.gallande_dubblett(dubblettnyckel(inskick.uppgifter), NU) is None


# --- Ändrat pris (research R10) ---


def test_andrat_pris_ger_det_nya_priset_och_inget_sparas(
    miljo: Miljo, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    gammalt = _inskick(privat, prisforslag, visad_summa_inkl_moms=prisforslag.summa_inkl_moms - 500)

    utfall = miljo.ta_emot(gammalt)

    assert utfall == PrisAndrat(prisforslag=prisforslag)
    assert miljo.arkiv.sparade == []


def test_andrat_pris_lamnar_ingen_dubblettnyckel_och_nasta_inskick_ger_ingen_fraga(
    miljo: Miljo, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    gammalt = _inskick(privat, prisforslag, visad_summa_inkl_moms=prisforslag.summa_inkl_moms - 500)
    assert isinstance(miljo.ta_emot(gammalt), PrisAndrat)
    assert miljo.arkiv.gallande_dubblett(dubblettnyckel(gammalt.uppgifter), NU) is None

    utfall = miljo.ta_emot(_inskick(privat, prisforslag))

    assert isinstance(utfall, Mottagen)


def test_saknad_visad_summa_tas_emot_med_det_omraknade_priset(
    miljo: Miljo, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    """R10, förtydligat 2026-12-13: saknas den visade summan görs ingen jämförelse."""
    utan_summa = _inskick(privat, prisforslag, visad_summa_inkl_moms=None)
    assert utan_summa.visad_summa_inkl_moms is None

    utfall = miljo.ta_emot(utan_summa)

    assert isinstance(utfall, Mottagen)
    assert utfall.prisforslag == prisforslag
    assert miljo.arkiv.sparade[0].prisforslag == prisforslag


def test_samma_summa_med_annan_prisversion_tas_emot(
    miljo: Miljo, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    """R10, förtydligat 2026-12-13: bara totalsumman jämförs, inte prisversionen."""
    annan_version = _inskick(privat, prisforslag, prisversion="1999-01-01")
    assert annan_version.prisversion != prisforslag.prisversion

    utfall = miljo.ta_emot(annan_version)

    assert isinstance(utfall, Mottagen)
    assert utfall.prisforslag == prisforslag
    assert len(miljo.arkiv.sparade) == 1


def test_passerat_datum_ger_ogiltigt_event_och_inget_sparas(
    miljo: Miljo, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    passerat = _inskick(privat, prisforslag)
    miljo.prisberakning = RaknandePrisberakning(idag=date(2027, 7, 1))

    utfall = miljo.ta_emot(passerat)

    assert utfall == OgiltigtEvent(fel=(Faltfel("datum", "fel.datum_passerat"),))
    assert miljo.arkiv.sparade == []
    assert miljo.arkiv.gallande_dubblett(dubblettnyckel(passerat.uppgifter), NU) is None


# --- Priset och dubblettnyckeln räknas en gång (T220, T223) ---


def test_priset_raknas_ut_en_gang_nar_forfragan_tas_emot(miljo: Miljo, inskick: Inskick) -> None:
    assert isinstance(miljo.ta_emot(inskick), Mottagen)
    assert miljo.prisberakning.antal_utrakningar == 1


def test_priset_raknas_ut_en_gang_nar_priset_har_andrats(
    miljo: Miljo, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    visad = prisforslag.summa_inkl_moms - 500
    utfall = miljo.ta_emot(_inskick(privat, prisforslag, visad_summa_inkl_moms=visad))

    assert isinstance(utfall, PrisAndrat)
    assert miljo.prisberakning.antal_utrakningar == 1


def test_priset_raknas_ut_en_gang_vid_honeypot(
    miljo: Miljo, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    miljo.ta_emot(_inskick(privat, prisforslag, webbplats="https://spam.example"))

    assert miljo.prisberakning.antal_utrakningar == 1


def test_dubblettnyckeln_raknas_ut_en_gang_per_inskick(
    miljo: Miljo, inskick: Inskick, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Agentgranskningen av #84 (T220): sparningen får nyckeln från läsningen."""
    nycklar: list[str] = []

    def raknande_dubblettnyckel(uppgifter: Forfragningsuppgifter) -> str:
        nycklar.append(dubblettnyckel(uppgifter))
        return nycklar[-1]

    monkeypatch.setattr(ta_emot_modul, "dubblettnyckel", raknande_dubblettnyckel)

    assert isinstance(miljo.ta_emot(inskick), Mottagen)
    assert nycklar == [dubblettnyckel(inskick.uppgifter)]
    assert miljo.arkiv.gallande_dubblett(nycklar[0], NU) is not None


# --- Referenskrock (data-model §5 Bokningsforfragan.referens) ---


def test_referenskrock_ger_ett_nytt_forsok_med_ny_referens(
    miljo: Miljo, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    annan = _inskick(privat, prisforslag, epost="annan@exempel.se")
    forsta = miljo.ta_emot(annan, slump=_slump("DP-000000"))
    assert forsta == Mottagen(referens=Referens("DP-000000"), prisforslag=prisforslag)

    utfall = miljo.ta_emot(_inskick(privat, prisforslag), slump=_slump("DP-000000", "DP-111111"))

    assert isinstance(utfall, Mottagen)
    assert utfall.referens == Referens("DP-111111")
    assert [f.referens.varde for f in miljo.arkiv.sparade] == ["DP-000000", "DP-111111"]


def test_bara_krockar_ger_referenskrock(
    miljo: Miljo, privat: dict[str, Any], prisforslag: Prisforslag
) -> None:
    annan = _inskick(privat, prisforslag, epost="annan@exempel.se")
    miljo.ta_emot(annan, slump=_slump("DP-000000"))
    inskick = _inskick(privat, prisforslag)

    with pytest.raises(ReferensKrock):
        miljo.ta_emot(inskick, slump=_slump(*["DP-000000"] * 5))

    assert len(miljo.arkiv.sparade) == 1
    assert miljo.arkiv.gallande_dubblett(dubblettnyckel(inskick.uppgifter), NU) is None
