"""Taket för bekräftelsemejl per dygn (T311, FR-059, US2-15, research R51, data-model §6).

Regeln `bekraftelser_dygn` tillåter högst 30 per dygn i UTC, med samma avsändare, `alla`, för
varje förfrågan. Den räknas bara när förfrågan sparas, efter de andra begränsningarna och
frågan om möjlig dubblett. Över taket stoppas inget: förfrågan sparas med
`mejl_besokare = over_taket`, och besökaren får ingen bekräftelse via mejl.

Att 30 förfrågningar redan har sparats i dag ställs in genom att regeln räknas 30 gånger med
avsändaren `alla`, som när användningsfallet sparar en förfrågan.
"""

import dataclasses
import hashlib
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.forfragningar import (
    BEKRAFTELSER_DYGN,
    EPOST_DYGN,
    Begransad,
    Bokningsforfragan,
    HoneypotIfylld,
    Inskick,
    MojligDubblett,
    Mottagen,
    OgiltigtEvent,
    PrisAndrat,
    las_bokningsforfragan,
    ta_emot_forfragan,
)
from djpiggvar.forfragningar.adaptrar.minne_forfragningar import MinnesForfragningar
from djpiggvar.forfragningar.tillampning.ta_emot import Beroenden
from djpiggvar.gemensamt.adaptrar.minne_begransning import MinnesBegransning
from djpiggvar.gemensamt.tillampning.begransning import Regel, inom_gransen
from djpiggvar.prissattning import JsonKommunKalla, Prisberakning, TomlPrisregelKalla

PROJEKTROT = Path(__file__).resolve().parents[3]
NU = datetime(2027, 3, 1, 12, 0, tzinfo=UTC)
TAK = 30
"""Högst 30 bekräftelser per dygn för hela sajten (FR-059, ägarens beslut 2026-12-21)."""


class FastKlocka:
    """En klocka som står still tills testet flyttar den."""

    def __init__(self, tid: datetime) -> None:
        self.tid = tid

    def nu(self) -> datetime:
        return self.tid


class RaknandeBegransning(MinnesBegransning):
    """Räknarna i minnet, som också noterar varje nyckel som räknades."""

    def __init__(self) -> None:
        super().__init__()
        self.anrop: list[str] = []

    def oka(self, nyckel: str, radera_efter: int) -> int:
        self.anrop.append(nyckel)
        return super().oka(nyckel, radera_efter)


@dataclasses.dataclass
class Miljo:
    """Användningsfallets beroenden. Varje inskick får en egen IP-adress, så att gränserna per
    IP-adress inte stoppar det, och miljön räknar de förfrågningar som sparades."""

    arkiv: MinnesForfragningar
    begransning: RaknandeBegransning
    klocka: FastKlocka
    prisberakning: Prisberakning
    antal_avsandare: int = 0
    antal_sparade: int = 0

    def ta_emot(self, inskick: Inskick) -> object:
        self.antal_avsandare += 1
        ip = f"198.51.100.{self.antal_avsandare}"
        beroenden = Beroenden(
            prisberakning=self.prisberakning,
            begransning=self.begransning,
            repository=self.arkiv,
            klocka=self.klocka,
        )
        utfall = ta_emot_forfragan(inskick, ip, beroenden)
        self.antal_sparade += isinstance(utfall, Mottagen)
        return utfall

    def sparad(self, utfall: object) -> Bokningsforfragan:
        """Den sparade förfrågan för ett utfall som ska vara `Mottagen`."""
        assert isinstance(utfall, Mottagen), f"förfrågan sparades inte: {utfall!r}"
        forfragan = self.arkiv.hamta(utfall.referens)
        assert forfragan is not None
        return forfragan

    def redan_sparade_i_dag(self, antal: int, nu: datetime = NU) -> None:
        """Räknar regeln `bekraftelser_dygn` som om `antal` förfrågningar redan hade sparats."""
        for _ in range(antal):
            inom_gransen(self.begransning, BEKRAFTELSER_DYGN, "alla", nu)


@pytest.fixture
def miljo() -> Miljo:
    return Miljo(
        arkiv=MinnesForfragningar(),
        begransning=RaknandeBegransning(),
        klocka=FastKlocka(NU),
        prisberakning=Prisberakning(
            TomlPrisregelKalla(PROJEKTROT / "config" / "prisregler.toml"),
            JsonKommunKalla(PROJEKTROT / "data" / "postnummer.json"),
            idag=lambda: date(2027, 3, 1),
        ),
    )


@pytest.fixture
def giltig(privat: dict[str, Any]) -> Callable[..., Inskick]:
    """Ett giltigt inskick från en egen e-postadress, med eventuella ändringar."""
    nummer = iter(range(1000))

    def skapa(**andringar: Any) -> Inskick:
        epost = f"besokare{next(nummer)}@exempel.se"
        return las_bokningsforfragan({**privat, "epost": epost, **andringar})

    return skapa


def _skicka_giltiga(miljo: Miljo, giltig: Callable[..., Inskick], antal: int) -> list[object]:
    return [miljo.ta_emot(giltig()) for _ in range(antal)]


def _besokarnas_status(miljo: Miljo, utfall: list[object]) -> set[str]:
    return {miljo.sparad(ett).mejl_besokare for ett in utfall}


# --- Regeln ----------------------------------------------------------------------------------


@pytest.mark.scenario("001", "us2_s15")
def test_us2_s15_regeln_ar_30_bekraftelser_per_dygn() -> None:
    assert Regel("bekraftelser_dygn", TAK, "dygn") == BEKRAFTELSER_DYGN


@pytest.mark.scenario("001", "us2_s15")
def test_us2_s15_taket_raknas_for_hela_sajten_med_avsandaren_alla(
    miljo: Miljo, giltig: Callable[..., Inskick]
) -> None:
    """Två besökare med olika IP-adress och e-post räknas på samma nyckel (data-model §6)."""
    _skicka_giltiga(miljo, giltig, 2)

    alla = hashlib.sha256(b"alla").hexdigest()
    nyckel = f"GRANS#bekraftelser_dygn#{alla}#2027-03-01"
    assert miljo.begransning.anrop.count(nyckel) == 2


# --- Över taket ------------------------------------------------------------------------------


@pytest.mark.scenario("001", "us2_s15")
def test_us2_s15_de_30_forsta_samma_dygn_far_bekraftelse(
    miljo: Miljo, giltig: Callable[..., Inskick]
) -> None:
    utfall = _skicka_giltiga(miljo, giltig, TAK)

    assert _besokarnas_status(miljo, utfall) == {"vantar"}
    assert all(ett.bekraftelse_skickas for ett in utfall if isinstance(ett, Mottagen))


@pytest.mark.scenario("001", "us2_s15")
def test_us2_s15_den_31_forfragan_samma_dygn_sparas_over_taket(
    miljo: Miljo, giltig: Callable[..., Inskick]
) -> None:
    _skicka_giltiga(miljo, giltig, TAK)

    utfall = miljo.ta_emot(giltig())

    assert isinstance(utfall, Mottagen)
    assert utfall.bekraftelse_skickas is False
    sparad = miljo.sparad(utfall)
    assert sparad.mejl_besokare == "over_taket"
    assert sparad.mejl_dj == "vantar"


@pytest.mark.scenario("001", "us2_s15")
def test_us2_s15_den_30_forfragan_far_bekraftelse(
    miljo: Miljo, giltig: Callable[..., Inskick]
) -> None:
    miljo.redan_sparade_i_dag(TAK - 1)

    utfall = miljo.ta_emot(giltig())

    assert isinstance(utfall, Mottagen)
    assert utfall.bekraftelse_skickas is True
    assert miljo.sparad(utfall).mejl_besokare == "vantar"


@pytest.mark.scenario("001", "us2_s15")
@pytest.mark.parametrize(
    ("tid", "mejl_besokare"),
    [
        (datetime(2027, 3, 1, 23, 59, 59, tzinfo=UTC), "over_taket"),
        (datetime(2027, 3, 2, 0, 0, tzinfo=UTC), "vantar"),
    ],
)
def test_us2_s15_nasta_dygn_i_utc_far_besokarna_bekraftelser_igen(
    miljo: Miljo, giltig: Callable[..., Inskick], tid: datetime, mejl_besokare: str
) -> None:
    miljo.redan_sparade_i_dag(TAK)
    miljo.klocka.tid = tid

    utfall = miljo.ta_emot(giltig())

    assert miljo.sparad(utfall).mejl_besokare == mejl_besokare


# --- Stoppade förfrågningar räknas inte (FR-059: inte de som stoppas av FR-018 eller FR-056) --


def _honeypot(miljo: Miljo, giltig: Callable[..., Inskick]) -> object:
    return miljo.ta_emot(giltig(webbplats="https://spam.example"))


def _begransad_per_epost(miljo: Miljo, giltig: Callable[..., Inskick]) -> object:
    """En e-postadress som redan har skickat 3 förfrågningar i dag (FR-018)."""
    epost = "flitig@exempel.se"
    for _ in range(EPOST_DYGN.max_antal):
        inom_gransen(miljo.begransning, EPOST_DYGN, epost, NU)
    return miljo.ta_emot(giltig(epost=epost))


def _mojlig_dubblett(miljo: Miljo, giltig: Callable[..., Inskick]) -> object:
    """Samma förfrågan två gånger inom 10 minuter (FR-056). Den första sparas och räknas."""
    forsta = giltig()
    miljo.sparad(miljo.ta_emot(forsta))
    return miljo.ta_emot(forsta)


def _andrat_pris(miljo: Miljo, giltig: Callable[..., Inskick]) -> object:
    return miljo.ta_emot(giltig(visad_summa_inkl_moms=1))


def _ogiltigt_event(miljo: Miljo, giltig: Callable[..., Inskick]) -> object:
    return miljo.ta_emot(giltig(postnummer="000 00"))


@pytest.mark.scenario("001", "us2_s15")
@pytest.mark.parametrize(
    ("stoppa", "utfallets_typ"),
    [
        (_honeypot, HoneypotIfylld),
        (_begransad_per_epost, Begransad),
        (_mojlig_dubblett, MojligDubblett),
        (_andrat_pris, PrisAndrat),
        (_ogiltigt_event, OgiltigtEvent),
    ],
    ids=["honeypot", "begransad", "mojlig_dubblett", "andrat_pris", "ogiltigt_event"],
)
def test_us2_s15_stoppad_forfragan_raknas_inte_mot_taket(
    miljo: Miljo,
    giltig: Callable[..., Inskick],
    stoppa: Callable[[Miljo, Callable[..., Inskick]], object],
    utfallets_typ: type,
) -> None:
    assert isinstance(stoppa(miljo, giltig), utfallets_typ)
    miljo.redan_sparade_i_dag(TAK - 1 - miljo.antal_sparade)

    utfall = miljo.ta_emot(giltig())

    assert miljo.sparad(utfall).mejl_besokare == "vantar", "den 30:e sparade får bekräftelse"
    assert miljo.sparad(miljo.ta_emot(giltig())).mejl_besokare == "over_taket"
