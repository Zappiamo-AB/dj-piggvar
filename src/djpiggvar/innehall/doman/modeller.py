"""Redaktionellt innehåll som värdeobjekt (contracts/innehallsmodell.md, data-model §7).

Fler dokumenttyper (dj, omdome …) läggs till i sina user stories.
"""

import re
from dataclasses import dataclass, field
from datetime import date

PLATSHALLARE = re.compile(r"\{[a-z_]+:[^{}]*\}")
"""Formen `{<sort>:<namn>}` för en platshållare (contracts/innehallsmodell.md). Vilka sorter
som finns och vad de fylls i med avgör webbplatsen, som fyller i dem när sidan byggs."""


class FelIInnehall(ValueError):
    """Innehållet bryter mot en regel. Meddelandet har dokumentets namn och fältets etikett."""


@dataclass(frozen=True)
class Text:
    """Ett språkfält: svenska är obligatoriskt, engelska valfritt (FR-024)."""

    sv: str
    en: str | None = None


@dataclass(frozen=True)
class Bild:
    """En bild med obligatorisk svensk alternativtext (FR-030). `fil` är bildens namn utan
    storlek och ändelse; varianterna i olika format och bredder tas fram av bygget."""

    fil: str
    alt: Text


@dataclass(frozen=True)
class Sektion:
    rubrik: Text
    stycken: tuple[Text, ...]


@dataclass(frozen=True)
class Sida:
    """En fast sida. Id:t styr adressen, inte redigerarna."""

    id: str
    uppdaterad: date
    titel: Text
    beskrivning: Text
    rubrik: Text
    ingress: Text | None
    sektioner: tuple[Sektion, ...]
    bild: Bild | None = None

    def _dokument(self) -> str:
        return f"Sidan '{self.id}'"

    def __post_init__(self) -> None:
        dokument = self._dokument()
        _langd(dokument, "Titel", self.titel, 1, 60)
        _langd(dokument, "Beskrivning", self.beskrivning, 50, 155)
        _langd(dokument, "Rubrik", self.rubrik, 1, 80)
        if self.ingress is not None:
            _langd(dokument, "Ingress", self.ingress, 0, 300)
        if self.bild is not None:
            _alternativtext(dokument, self.bild)


@dataclass(frozen=True, kw_only=True)
class Eventtyp(Sida):
    """En eventtypssida: fälten som `Sida` plus `kort_text` för listor och `llms.txt`.
    Id:t är samma som i prisreglerna, adressen styrs av koden."""

    kort_text: Text = field()

    def _dokument(self) -> str:
        return f"Eventtypen '{self.id}'"

    def __post_init__(self) -> None:
        super().__post_init__()
        _langd(self._dokument(), "Kort text", self.kort_text, 1, 160)


@dataclass(frozen=True, kw_only=True)
class Omrade(Sida):
    """En områdessida (FR-046): fälten som `Sida` plus `lokalt`, begränsad rik text om
    området. Id:t kopplas i koden till en adress och en zon i prisreglerna."""

    lokalt: Text | None = None

    def _dokument(self) -> str:
        return f"Området '{self.id}'"


@dataclass(frozen=True)
class Tillvalstext:
    """Beskrivningen och det valfria fotot för ett tillval i prisreglerna (FR-050).
    Priset finns aldrig här, det kommer från prisreglerna."""

    tillval_id: str
    beskrivning: Text
    foto: Bild | None = None

    def __post_init__(self) -> None:
        dokument = f"Tillvalstexten '{self.tillval_id}'"
        _langd(dokument, "Beskrivning", self.beskrivning, 1, 300)
        if self.foto is not None:
            _alternativtext(dokument, self.foto)


AMNEN = (
    "ingar",
    "uppsattning",
    "speltid",
    "musik",
    "formote",
    "framforhallning",
    "svarstid",
    "betalning",
    "avbokning",
    "reserv",
    "resor",
    "onskelatar",
    "ljus_och_ljud",
    "publiken",
    "forfragan",
    "ovrigt",
)
"""Ämnena för vanliga frågor i FR-047, och `ovrigt` för frågor utanför dem."""

OVRIGT = "ovrigt"


@dataclass(frozen=True)
class Fraga:
    """En vanlig fråga med svar (FR-047). Priser, svarstiden och F-skatten skrivs som
    platshållare i frågan och svaret, till exempel `{pris:grundpaket}`, `{kontakt:svarstid}`
    och `{foretag:f_skatt}`, och fylls i när sidan byggs (FR-032)."""

    fraga: Text
    svar: Text
    amne: str
    ordning: int
    omraden: tuple[str, ...] = ()
    """Områdena där frågan också visas, med områdets id (valfritt)."""

    def __post_init__(self) -> None:
        dokument = f"Frågan med ordning {self.ordning}"
        _langd(dokument, "Fråga", self.fraga, 1, 150)
        if not self.svar.sv.strip():
            raise FelIInnehall(f"{dokument}: Svar saknas.")
        if self.amne not in AMNEN:
            raise FelIInnehall(f"{dokument}: Ämne ska vara ett av {', '.join(AMNEN)}.")


BOKNINGSVILLKOREN = "Bokningsvillkoren"
"""Dokumentets namn i felen."""


@dataclass(frozen=True)
class Bokningsvillkor:
    """Bokningsvillkoren (FR-048): texten, som är begränsad rik text, datumet villkoren
    gäller från och datumet texten senast ändrades. Texten är obligatorisk, och källan
    kontrollerar den först, eftersom den är det redigeraren oftast har glömt."""

    text: Text
    galler_fran: date
    uppdaterad: date


@dataclass(frozen=True)
class Siffra:
    """En verklig, kontrollerbar siffra om verksamheten, till exempel "120" och "bröllop
    sedan 2015" (FR-051)."""

    varde: str
    etikett: Text


@dataclass(frozen=True)
class Kund:
    """En kund med logotyp. `tillstand` är sant när kunden har godkänt att logotypen visas."""

    namn: str
    logotyp: Bild
    tillstand: bool


@dataclass(frozen=True)
class Fakta:
    """Verifierbara uppgifter om verksamheten (FR-051). Bara verkliga uppgifter, och utan
    innehåll visas avsnittet inte (research R55)."""

    siffror: tuple[Siffra, ...]
    kunder: tuple[Kund, ...]

    def har_innehall(self) -> bool:
        return bool(self.siffror or self.kunder)


@dataclass(frozen=True)
class SocialLank:
    tjanst: str
    url: str


@dataclass(frozen=True)
class Installningar:
    sociala_lankar: tuple[SocialLank, ...]


@dataclass(frozen=True)
class _Grans:
    """Längdgränsen för ett fält. `etikett` är fältets namn i felet."""

    etikett: str
    minst: int
    hogst: int


ALTERNATIVTEXT = _Grans("Alternativtext", 10, 160)


def _langd(dokument: str, etikett: str, text: Text, minst: int, hogst: int) -> None:
    """`dokument` är dokumentets namn i felet, till exempel "Sidan 'start'".

    En text med platshållare prövas när platshållarna är ifyllda, eftersom gränserna gäller
    texten som visas (contracts/innehallsmodell.md)."""
    if PLATSHALLARE.search(text.sv):
        return
    _prova_langden(dokument, _Grans(etikett, minst, hogst), text)


def _alternativtext(dokument: str, bild: Bild) -> None:
    """Alternativtexten fylls aldrig i, så den prövas på längden som den står, och en
    platshållare i den ger fel (contracts/innehallsmodell.md)."""
    _prova_langden(dokument, ALTERNATIVTEXT, bild.alt)
    traff = PLATSHALLARE.search(bild.alt.sv)
    if traff is not None:
        raise FelIInnehall(
            f"{dokument}: {ALTERNATIVTEXT.etikett} får inte ha platshållare, "
            f"som {traff.group(0)}. Skriv texten utan platshållare."
        )


def _prova_langden(dokument: str, grans: _Grans, text: Text) -> None:
    antal = len(text.sv.strip())
    if not grans.minst <= antal <= grans.hogst:
        raise FelIInnehall(
            f"{dokument}: {grans.etikett} ska vara {grans.minst}–{grans.hogst} tecken, är {antal}."
        )
