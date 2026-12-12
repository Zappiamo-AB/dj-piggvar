"""Företagsuppgifter för Zappiamo AB (data-model §8, FR-041–FR-044)."""

from dataclasses import dataclass

from djpiggvar.gemensamt.doman.organisationsnummer import Organisationsnummer


class FelIForetagsuppgifter(ValueError):
    """En obligatorisk uppgift saknas eller är fel. Stoppar bygget och Lambdans start."""


@dataclass(frozen=True)
class Adress:
    gata: str
    postnummer: str
    ort: str

    def __post_init__(self) -> None:
        for falt in ("gata", "postnummer", "ort"):
            if not getattr(self, falt).strip():
                raise FelIForetagsuppgifter(f"Adressen saknar {falt}.")


@dataclass(frozen=True)
class Personuppgiftsbitrade:
    namn: str
    syfte: str
    land: str


@dataclass(frozen=True)
class Foretagsuppgifter:
    """Uppgifterna som visas i sidfoten, på Kontakt, på Integritet, i mejlen och i JSON-LD."""

    bolagsnamn: str
    varumarke: str
    organisationsnummer: Organisationsnummer
    momsregistreringsnummer: str
    f_skatt: bool
    postadress: Adress
    fakturaadress: Adress | None
    epost: str
    telefon: str | None
    faktura_epost: str
    personuppgiftsbitraden: tuple[Personuppgiftsbitrade, ...]

    def __post_init__(self) -> None:
        for falt in ("bolagsnamn", "varumarke", "epost", "faktura_epost"):
            if not getattr(self, falt).strip():
                raise FelIForetagsuppgifter(f"Företagsuppgifterna saknar {falt}.")
        if self.momsregistreringsnummer != self.organisationsnummer.momsregistreringsnummer():
            raise FelIForetagsuppgifter(
                "momsregistreringsnummer stämmer inte med organisationsnummer."
            )
        if not self.personuppgiftsbitraden:
            raise FelIForetagsuppgifter("Företagsuppgifterna saknar personuppgiftsbitraden.")
        if self.telefon is not None and not self.telefon.strip():
            raise FelIForetagsuppgifter("telefon är tomt. Ta bort raden tills numret är beslutat.")

    def saknas_infor_lansering(self) -> list[str]:
        """Uppgifter som får saknas under utvecklingen men måste finnas vid lansering (T098)."""
        return ["telefon"] if self.telefon is None else []
