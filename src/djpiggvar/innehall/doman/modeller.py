"""Redaktionellt innehåll som värdeobjekt (contracts/innehallsmodell.md, data-model §7).

Fler dokumenttyper (omdome …) läggs till i sina user stories.
"""

import re
from dataclasses import dataclass, field
from datetime import date
from urllib.parse import urlsplit

SLUG = re.compile(r"[a-z0-9-]+")
"""En slug har bara `a-z`, `0-9` och `-` (contracts/innehallsmodell.md, `dj`)."""
FORSTA_ARET = 1970
"""Det tidigaste årtalet för `spelar_sedan` (contracts/innehallsmodell.md, `dj`)."""
DJNAMNETS_LANGD = 47
"""DJ-sidans titel är `<namn> | DJ Piggvar` och får ha högst 60 tecken (contracts/sajt.md, T412)."""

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
    storlek och ändelse; varianterna i olika format och bredder tas fram av bygget. `bredd` och
    `hojd` är bildens storlek i pixlar för en bild som visas hel i sina egna proportioner, som
    kundernas logotyper från CMS:et, och annars `None`."""

    fil: str
    alt: Text
    bredd: int | None = None
    hojd: int | None = None

    @property
    def proportioner(self) -> tuple[int, int] | None:
        """Bredd och höjd när bilden visas i sina egna proportioner, annars `None`."""
        if self.bredd is None or self.hojd is None:
            return None
        return (self.bredd, self.hojd)


@dataclass(frozen=True)
class Sektion:
    """En sektion på en sida. Bilden är valfri och visas under texten (T384)."""

    rubrik: Text
    stycken: tuple[Text, ...]
    bild: Bild | None = None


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

    @classmethod
    def dokumentets_namn(cls, id_: str) -> str:
        """Dokumentets namn i felen (contracts/innehallsmodell.md, *Vad bygget hämtar*)."""
        return f"Sidan '{id_}'"

    def _dokument(self) -> str:
        return self.dokumentets_namn(self.id)

    def _bilderna(self) -> tuple[Bild, ...]:
        """Sidans bild och sektionernas bilder, de som finns."""
        bilder = (self.bild, *(sektion.bild for sektion in self.sektioner))
        return tuple(bild for bild in bilder if bild is not None)

    def __post_init__(self) -> None:
        dokument = self._dokument()
        _langd(dokument, _Grans("Titel", 1, 60), self.titel)
        _langd(dokument, _Grans("Beskrivning", 50, 155), self.beskrivning)
        _langd(dokument, _Grans("Rubrik", 1, 80), self.rubrik)
        if self.ingress is not None:
            _langd(dokument, _Grans("Ingress", 0, 300), self.ingress)
        for bild in self._bilderna():
            _alternativtext(dokument, bild)


@dataclass(frozen=True, kw_only=True)
class Eventtyp(Sida):
    """En eventtypssida: fälten som `Sida` plus `kort_text` för listor och `llms.txt`.
    Id:t är samma som i prisreglerna, adressen styrs av koden."""

    kort_text: Text = field()

    @classmethod
    def dokumentets_namn(cls, id_: str) -> str:
        return f"Eventtypen '{id_}'"

    def __post_init__(self) -> None:
        super().__post_init__()
        _langd(self._dokument(), _Grans("Kort text", 1, 160), self.kort_text)


@dataclass(frozen=True, kw_only=True)
class Omrade(Sida):
    """En områdessida (FR-046): fälten som `Sida` plus `lokalt`, begränsad rik text om
    området. Id:t kopplas i koden till en adress och en zon i prisreglerna."""

    lokalt: Text | None = None

    @classmethod
    def dokumentets_namn(cls, id_: str) -> str:
        return f"Området '{id_}'"


@dataclass(frozen=True)
class Tillvalstext:
    """Beskrivningen och det valfria fotot för ett tillval i prisreglerna (FR-050).
    Priset finns aldrig här, det kommer från prisreglerna. `uppdaterad` är datumet texten
    senast ändrades, som sidorna som visar texten också dateras efter (FR-052, T355)."""

    tillval_id: str
    beskrivning: Text
    uppdaterad: date
    foto: Bild | None = None

    def __post_init__(self) -> None:
        dokument = f"Tillvalstexten '{self.tillval_id}'"
        _langd(dokument, _Grans("Beskrivning", 1, 300), self.beskrivning)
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
        _langd(dokument, _Grans("Fråga", 1, 150), self.fraga)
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

    @classmethod
    def dokumentets_namn(cls, namn: str) -> str:
        """Kundens namn i felen (contracts/innehallsmodell.md, *Vad bygget hämtar*)."""
        return f"Kunden '{namn}'"

    def __post_init__(self) -> None:
        _alternativtext(self.dokumentets_namn(self.namn), self.logotyp)


FAKTA = "Fakta"
"""Dokumentets namn i felen."""
HOGST_ANTAL_SIFFROR = 4


@dataclass(frozen=True)
class Fakta:
    """Verifierbara uppgifter om verksamheten (FR-051). Bara verkliga uppgifter, och utan
    innehåll visas avsnittet inte (research R55). `uppdaterad` är datumet uppgifterna senast
    ändrades, som sidorna som visar dem också dateras efter (FR-052, T355)."""

    siffror: tuple[Siffra, ...]
    kunder: tuple[Kund, ...]
    uppdaterad: date

    def __post_init__(self) -> None:
        antal = len(self.siffror)
        if antal > HOGST_ANTAL_SIFFROR:
            raise FelIInnehall(
                f"{FAKTA}: Siffror får vara högst {HOGST_ANTAL_SIFFROR}, är {antal}."
            )

    def har_innehall(self) -> bool:
        return bool(self.siffror or self.kunder)


TJANSTERNAS_DOMANER: dict[str, tuple[str, ...]] = {
    "instagram": ("instagram.com",),
    "facebook": ("facebook.com",),
    "tiktok": ("tiktok.com",),
    "youtube": ("youtube.com", "youtu.be"),
    "soundcloud": ("soundcloud.com",),
    "mixcloud": ("mixcloud.com",),
    "spotify": ("spotify.com",),
    "annan": (),
}
"""Tjänsterna för en social länk och deras domäner (contracts/innehallsmodell.md, *Social
länk*). `annan` har ingen domän, och dess adress behöver bara `https` och ett värdnamn."""


@dataclass(frozen=True)
class SocialLank:
    """En länk till en tjänst. Adressen är `https`, och värdnamnet är tjänstens domän eller en
    underdomän till den, utom för `annan` (contracts/innehallsmodell.md, *Social länk*)."""

    tjanst: str
    url: str

    def __post_init__(self) -> None:
        dokument = f"Social länk '{self.url}'"
        if self.tjanst not in TJANSTERNAS_DOMANER:
            tjansterna = ", ".join(TJANSTERNAS_DOMANER)
            raise FelIInnehall(
                f"{dokument}: Tjänst ska vara en av {tjansterna}, är '{self.tjanst}'."
            )
        vardnamn = _https_vardnamn(dokument, self.url)
        if not _matchar_tjansten(vardnamn, TJANSTERNAS_DOMANER[self.tjanst]):
            raise FelIInnehall(f"{dokument}: Adressen hör inte till tjänsten '{self.tjanst}'.")


def _https_vardnamn(dokument: str, url: str) -> str:
    """Adressens värdnamn. En adress utan `https` eller utan värdnamn är fel."""
    adress = urlsplit(url)
    if adress.scheme != "https" or not adress.hostname:
        raise FelIInnehall(f"{dokument}: Adressen ska börja med https:// och ha ett värdnamn.")
    return adress.hostname


def _matchar_tjansten(vardnamn: str, domaner: tuple[str, ...]) -> bool:
    """Sant när värdnamnet är en av domänerna eller en underdomän till den. Utan domäner
    (`annan`) matchar alla värdnamn."""
    if not domaner:
        return True
    return any(vardnamn == doman or vardnamn.endswith(f".{doman}") for doman in domaner)


@dataclass(frozen=True)
class DjProfil:
    """En DJ:s presentation (FR-034). Den har inga fält för pris, tillgänglighet eller bokning,
    eftersom kunden bokar DJ Piggvar och inte en enskild DJ (FR-035). `eventtyper` är
    eventtypernas id och `spelar_sedan` årtalet för "DJ sedan", eller `None` när det saknas."""

    namn: str
    slug: str
    uppdaterad: date
    kort_presentation: Text
    presentation: Text
    foto: Bild | None
    eventtyper: tuple[str, ...]
    genrer: tuple[str, ...]
    spelar_sedan: int | None
    sociala_lankar: tuple[SocialLank, ...]
    ordning: int

    def __post_init__(self) -> None:
        dokument = f"DJ:n '{self.namn}'"
        _prova_langden(dokument, _Grans("Namn", 1, DJNAMNETS_LANGD), Text(self.namn))
        if not SLUG.fullmatch(self.slug):
            raise FelIInnehall(f"{dokument}: Slug får bara ha a–z, 0–9 och -, är '{self.slug}'.")
        _prova_langden(dokument, _Grans("Kort presentation", 1, 155), self.kort_presentation)
        if not self.presentation.sv.strip():
            raise FelIInnehall(f"{dokument}: Presentation saknas.")
        _prova_genrerna(dokument, self.genrer)
        _prova_artalet(dokument, self.spelar_sedan, self.uppdaterad)
        if self.foto is not None:
            _alternativtext(dokument, self.foto)


def _prova_genrerna(dokument: str, genrer: tuple[str, ...]) -> None:
    """Högst 10 genrer med högst 30 tecken var (contracts/innehallsmodell.md, `dj`)."""
    if len(genrer) > 10:
        raise FelIInnehall(f"{dokument}: Genrer får vara högst 10, är {len(genrer)}.")
    for genre in genrer:
        _prova_langden(dokument, _Grans("Genrer", 1, 30), Text(genre))


def _prova_artalet(dokument: str, spelar_sedan: int | None, uppdaterad: date) -> None:
    """Årtalet ligger mellan 1970 och året då dokumentet senast ändrades, så att domänen
    inte behöver läsa klockan."""
    if spelar_sedan is None:
        return
    if not FORSTA_ARET <= spelar_sedan <= uppdaterad.year:
        raise FelIInnehall(
            f"{dokument}: Spelar sedan ska vara {FORSTA_ARET}–{uppdaterad.year}, är {spelar_sedan}."
        )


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


def _langd(dokument: str, grans: _Grans, text: Text) -> None:
    """`dokument` är dokumentets namn i felet, till exempel "Sidan 'start'".

    En text med platshållare prövas när platshållarna är ifyllda, eftersom gränserna gäller
    texten som visas (contracts/innehallsmodell.md)."""
    if PLATSHALLARE.search(text.sv):
        return
    _prova_langden(dokument, grans, text)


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
