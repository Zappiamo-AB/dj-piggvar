"""Prisreglerna som värdeobjekt med validering av hela regeluppsättningen (data-model §1).

Ett fel stoppar bygget och Lambdans start (FelIPrisreglerna). Texterna för raderna finns i
språkfilen. Id:n för dem byggs här, så att valideringen kan kontrollera att alla finns.
"""

from collections.abc import Callable
from dataclasses import dataclass

GRUNDPAKET_ID = "grundpaket"
EXTRA_TIMMAR_TEXT_ID = "prisrader.extra_timmar"
EXTRA_TIMME_TEXT_ID = "prisrader.extra_timme"
"""Texten för en enda extra timme, så att raden blir "1 extra timme" (US1-15)."""


class FelIPrisreglerna(ValueError):
    """Prisreglerna bryter mot en regel i data-model §1."""


@dataclass(frozen=True)
class Grundpaket:
    """Det som alltid ingår. En eventtyp med egna regler har ett eget id (FR-060)."""

    pris: int
    ingaende_timmar: int
    ingar: tuple[str, ...]
    id: str = GRUNDPAKET_ID

    @property
    def text_id(self) -> str:
        """Grundpaketets rad i prisförslaget, till exempel "Grundpaket: DJ och 4 timmar"."""
        return f"prisrader.{self.id}"


def grundpaket_id_for(eventtyp: str) -> str:
    """Id:t för grundpaketet i en eventtyps egna regler, till exempel `grundpaket_klubb`."""
    return f"{GRUNDPAKET_ID}_{eventtyp}"


@dataclass(frozen=True)
class Timmar:
    min: int
    max: int
    pris_per_extra_timme: int


@dataclass(frozen=True)
class Tillval:
    """Utrustning som kunden kan välja till. Utan pris gäller "pris på förfrågan"."""

    id: str
    pris: int | None
    utloser_frakt: bool
    kraver: tuple[str, ...] = ()

    @property
    def text_id(self) -> str:
        return f"prisrader.{self.id}"

    @property
    def markningsnamn_text_id(self) -> str:
        """Tillvalets namn i märkningen "exklusive <tillval>" när det saknar pris (US1-13)."""
        return f"tillval_i_markning.{self.id}"

    @property
    def kraver_text_id(self) -> str:
        """Felmeddelandet när tillvalet väljs utan det som det kräver."""
        return f"fel.kraver.{self.id}"


@dataclass(frozen=True)
class Zon:
    """En resezon. Den sista zonen har inga kommuner och fångar alla andra."""

    id: str
    kommuner: frozenset[str]
    rad_text_id: str
    pris: int | None = None
    pris_med_utrustning: int | None = None
    rad_text_id_med_utrustning: str | None = None
    visa_rad: bool = True


def _zon_for(zoner: tuple[Zon, ...], kommunkod: str) -> Zon:
    """Första zonen som har kommunen, annars den sista (Övriga Sverige)."""
    return next((z for z in zoner if kommunkod in z.kommuner), zoner[-1])


@dataclass(frozen=True)
class Eventtypregler:
    """Regler för en eventtyp som ersätter grundpaketet och zonerna (FR-060, research R52).

    Timmarna är gemensamma. `med_tillval` falskt betyder att tillval inte räknas med.
    """

    eventtyp: str
    grundpaket: Grundpaket
    med_tillval: bool
    zoner: tuple[Zon, ...]

    def zon_for(self, kommunkod: str) -> Zon:
        return _zon_for(self.zoner, kommunkod)


@dataclass(frozen=True)
class Prisregler:
    """Alla regler för priset. Skapas bara med giltiga värden."""

    valuta: str
    momssats_procent: int
    grundpaket: Grundpaket
    timmar: Timmar
    tillval: tuple[Tillval, ...]
    zoner: tuple[Zon, ...]
    eventtyper: tuple[str, ...]
    prisversion: str
    eventtypregler: tuple[Eventtypregler, ...] = ()

    def __post_init__(self) -> None:
        _kontrollera_grundvarden(self)
        _kontrollera_priser(self)
        _kontrollera_unika_id(self)
        _kontrollera_krav(self.tillval)
        _kontrollera_zoner(self.zoner)
        _kontrollera_eventtypregler(self)

    def inkl_moms(self, belopp: int) -> int:
        """Beloppet inklusive moms. Valideringen garanterar att det blir hela kronor (R9)."""
        return belopp * (100 + self.momssats_procent) // 100

    def tillval_med_id(self, tillvals_id: str) -> Tillval | None:
        return next((t for t in self.tillval if t.id == tillvals_id), None)

    def zon_for(self, kommunkod: str) -> Zon:
        """Första zonen som har kommunen, annars den sista (Övriga Sverige)."""
        return _zon_for(self.zoner, kommunkod)

    def for_eventtyp(self, eventtyp: str) -> Eventtypregler:
        """Eventtypens egna regler, annars de allmänna med tillval (FR-060)."""
        allmanna = Eventtypregler(eventtyp, self.grundpaket, med_tillval=True, zoner=self.zoner)
        return next((e for e in self.eventtypregler if e.eventtyp == eventtyp), allmanna)

    def ingaende_timmar(self, grundpaket_id: str) -> int:
        """Timmarna i grundpaketet med id:t, för radens text. Okänt id ger de allmänna."""
        egna = (e.grundpaket for e in self.eventtypregler if e.grundpaket.id == grundpaket_id)
        return next(egna, self.grundpaket).ingaende_timmar

    def text_id(self) -> frozenset[str]:
        """Alla text-id som prisreglerna använder."""
        id_ = {EXTRA_TIMMAR_TEXT_ID, EXTRA_TIMME_TEXT_ID}
        id_.update({self.grundpaket.text_id, *self.grundpaket.ingar})
        id_.update(t.text_id for t in self.tillval)
        id_.update(t.kraver_text_id for t in self.tillval if t.kraver)
        id_.update(t.markningsnamn_text_id for t in self.tillval if t.pris is None)
        id_.update(_zonernas_text_id(self.zoner))
        for egna in self.eventtypregler:
            id_.update({egna.grundpaket.text_id, *egna.grundpaket.ingar})
            id_.update(_zonernas_text_id(egna.zoner))
        return frozenset(id_)

    def saknade_text_id(self, finns: Callable[[str], bool]) -> list[str]:
        """De text-id som inte finns i språkfilen, i bokstavsordning."""
        return sorted(text_id for text_id in self.text_id() if not finns(text_id))


def _zonernas_text_id(zoner: tuple[Zon, ...]) -> set[str]:
    id_ = {z.rad_text_id for z in zoner}
    id_.update(z.rad_text_id_med_utrustning for z in zoner if z.rad_text_id_med_utrustning)
    return id_


# --- Valideringen -------------------------------------------------------------------


def _kontrollera_grundvarden(regler: Prisregler) -> None:
    if regler.valuta != "SEK":
        raise FelIPrisreglerna(f"valuta måste vara SEK, inte {regler.valuta!r}.")
    if not 0 <= regler.momssats_procent <= 100:
        raise FelIPrisreglerna("momssats_procent måste vara 0–100.")
    if regler.grundpaket.pris <= 0:
        raise FelIPrisreglerna("grundpaket.pris måste vara större än 0.")
    _kontrollera_timmar(regler)


def _kontrollera_timmar(regler: Prisregler) -> None:
    if regler.timmar.min != regler.grundpaket.ingaende_timmar:
        raise FelIPrisreglerna("timmar.min måste vara lika med grundpaket.ingaende_timmar.")
    if regler.timmar.max < regler.timmar.min:
        raise FelIPrisreglerna("timmar.max får inte vara mindre än timmar.min.")


def _alla_priser(regler: Prisregler) -> list[tuple[str, int | None]]:
    priser: list[tuple[str, int | None]] = [
        ("grundpaket.pris", regler.grundpaket.pris),
        ("timmar.pris_per_extra_timme", regler.timmar.pris_per_extra_timme),
    ]
    priser += [(f"tillval {t.id}", t.pris) for t in regler.tillval]
    priser += [(f"zon {z.id}", z.pris) for z in regler.zoner]
    priser += [(f"zon {z.id} med utrustning", z.pris_med_utrustning) for z in regler.zoner]
    for egna in regler.eventtypregler:
        priser += _eventtypens_priser(egna)
    return priser


def _eventtypens_priser(egna: Eventtypregler) -> list[tuple[str, int | None]]:
    plats = f"eventtypregler {egna.eventtyp}"
    priser: list[tuple[str, int | None]] = [(f"{plats} grundpaket.pris", egna.grundpaket.pris)]
    priser += [(f"{plats} zon {z.id}", z.pris) for z in egna.zoner]
    return priser


def _kontrollera_priser(regler: Prisregler) -> None:
    """Inga negativa priser, och varje pris ger hela kronor inklusive moms (R9)."""
    for var, pris in _alla_priser(regler):
        if pris is None:
            continue
        if pris < 0:
            raise FelIPrisreglerna(f"{var}: priset får inte vara negativt.")
        if pris * (100 + regler.momssats_procent) % 100:
            raise FelIPrisreglerna(f"{var}: {pris} kr ger inte hela kronor inklusive moms.")


def _forsta_dubblett(id_: list[str]) -> str | None:
    sedda: set[str] = set()
    for varde in id_:
        if varde in sedda:
            return varde
        sedda.add(varde)
    return None


def _kontrollera_unika_id(regler: Prisregler) -> None:
    for namn, id_ in (
        ("tillval", [t.id for t in regler.tillval]),
        ("zoner", [z.id for z in regler.zoner]),
        ("eventtyper", list(regler.eventtyper)),
        ("kommunkod", [kod for z in regler.zoner for kod in sorted(z.kommuner)]),
    ):
        dubblett = _forsta_dubblett(id_)
        if dubblett is not None:
            raise FelIPrisreglerna(f"{namn}: {dubblett} finns mer än en gång.")


def _kontrollera_krav(tillval: tuple[Tillval, ...]) -> None:
    """Varje krav pekar på ett tillval som finns, och kraven bildar inga cykler."""
    krav = {t.id: t.kraver for t in tillval}
    for tillvals_id, kravda in krav.items():
        for kravt in kravda:
            if kravt not in krav:
                raise FelIPrisreglerna(f"tillval {tillvals_id} kräver {kravt}, som inte finns.")
    for tillvals_id in krav:
        _sok_cykel(tillvals_id, krav, vag=())


def _sok_cykel(tillvals_id: str, krav: dict[str, tuple[str, ...]], vag: tuple[str, ...]) -> None:
    if tillvals_id in vag:
        raise FelIPrisreglerna(f"tillval: kraven bildar en cykel: {' → '.join(vag)}.")
    for kravt in krav[tillvals_id]:
        _sok_cykel(kravt, krav, (*vag, tillvals_id))


def _kontrollera_zoner(zoner: tuple[Zon, ...]) -> None:
    """Bara den sista zonen saknar kommuner, och pris med utrustning har en egen radtext."""
    _kontrollera_tomma_kommunlistor(zoner)
    utan_text = [z.id for z in zoner if _saknar_text_med_utrustning(z)]
    if utan_text:
        raise FelIPrisreglerna(
            f"zon {utan_text[0]}: pris_med_utrustning kräver rad_text_id_med_utrustning."
        )


def _kontrollera_tomma_kommunlistor(zoner: tuple[Zon, ...]) -> None:
    if not zoner or zoner[-1].kommuner:
        raise FelIPrisreglerna("Den sista zonen måste ha en tom lista med kommuner.")
    tomma = [zon.id for zon in zoner[:-1] if not zon.kommuner]
    if tomma:
        raise FelIPrisreglerna(f"zon {tomma[0]}: bara den sista zonen får sakna kommuner.")


def _saknar_text_med_utrustning(zon: Zon) -> bool:
    return zon.pris_med_utrustning is not None and not zon.rad_text_id_med_utrustning


def _kontrollera_eventtypregler(regler: Prisregler) -> None:
    """Varje post gäller en känd eventtyp, högst en gång, och följer de allmänna reglerna."""
    dubblett = _forsta_dubblett([e.eventtyp for e in regler.eventtypregler])
    if dubblett is not None:
        raise FelIPrisreglerna(f"eventtypregler: {dubblett} finns mer än en gång.")
    for egna in regler.eventtypregler:
        _kontrollera_eventtypens_regler(egna, regler)


def _kontrollera_eventtypens_regler(egna: Eventtypregler, regler: Prisregler) -> None:
    plats = f"eventtypregler {egna.eventtyp}"
    if egna.eventtyp not in regler.eventtyper:
        raise FelIPrisreglerna(f"{plats}: eventtypen finns inte i eventtyper.")
    _kontrollera_eventtypens_grundpaket(egna.grundpaket, regler.timmar, plats)
    _kontrollera_zoner(egna.zoner)
    _kontrollera_unika_kommunkoder(egna.zoner, plats)


def _kontrollera_eventtypens_grundpaket(grundpaket: Grundpaket, timmar: Timmar, plats: str) -> None:
    """Priset är större än 0, och de ingående timmarna går att välja (data-model §1)."""
    if grundpaket.pris <= 0:
        raise FelIPrisreglerna(f"{plats}: grundpaket.pris måste vara större än 0.")
    if not timmar.min <= grundpaket.ingaende_timmar <= timmar.max:
        raise FelIPrisreglerna(f"{plats}: ingaende_timmar måste vara inom timmar.min–max.")


def _kontrollera_unika_kommunkoder(zoner: tuple[Zon, ...], plats: str) -> None:
    dubblett = _forsta_dubblett([kod for z in zoner for kod in sorted(z.kommuner)])
    if dubblett is not None:
        raise FelIPrisreglerna(f"{plats}: kommunkod {dubblett} finns mer än en gång.")
