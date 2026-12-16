"""Organisationsnummer: ett värdeobjekt i den delade kärnan (ordlistan, data-model §8).

Används både för Zappiamo AB:s uppgifter och för företagskunders faktureringsuppgifter.
"""

import re
from dataclasses import dataclass

ORGANISATIONSNUMMER_MONSTER = r"\d{6}-?\d{4}"
"""Formen på ett organisationsnummer före kontrollsiffran. Webbformuläret skriver ut mönstret
som HTML-attribut, så att reglerna bara finns här (research R38 punkt 5)."""

_TIO_SIFFROR = re.compile(ORGANISATIONSNUMMER_MONSTER)


class OgiltigtOrganisationsnummer(ValueError):
    """Numret har fel form eller fel kontrollsiffra."""


class FelKontrollsiffra(OgiltigtOrganisationsnummer):
    """Formatet stämmer men kontrollsiffran gör det inte (T250)."""


def _kontrollsiffran_stammer(siffror: str) -> bool:
    """Luhn-algoritmen över alla tio siffror."""
    summa = 0
    for position, tecken in enumerate(siffror):
        varde = int(tecken) * (2 if position % 2 == 0 else 1)
        summa += varde - 9 if varde > 9 else varde
    return summa % 10 == 0


@dataclass(frozen=True)
class Organisationsnummer:
    """Ett giltigt organisationsnummer, alltid lagrat som `NNNNNN-NNNN`."""

    varde: str

    def __post_init__(self) -> None:
        if not re.fullmatch(r"\d{6}-\d{4}", self.varde):
            raise OgiltigtOrganisationsnummer("Organisationsnumret ska skrivas NNNNNN-NNNN.")
        if not _kontrollsiffran_stammer(self.varde.replace("-", "")):
            raise FelKontrollsiffra("Kontrollsiffran i organisationsnumret stämmer inte.")

    @classmethod
    def fran_text(cls, text: str) -> "Organisationsnummer":
        """Tolkar `NNNNNN-NNNN` eller tio siffror, med eller utan blanksteg runt om."""
        rensad = text.strip()
        if not _TIO_SIFFROR.fullmatch(rensad):
            raise OgiltigtOrganisationsnummer("Organisationsnumret ska ha tio siffror.")
        siffror = rensad.replace("-", "")
        return cls(f"{siffror[:6]}-{siffror[6:]}")

    def momsregistreringsnummer(self) -> str:
        """Svenskt momsregistreringsnummer: SE, de tio siffrorna och 01."""
        return f"SE{self.varde.replace('-', '')}01"

    def __str__(self) -> str:
        return self.varde
