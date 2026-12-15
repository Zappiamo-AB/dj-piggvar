"""Lambda-hanteraren för mejlutskicket (T076, kompositionsrot, research R6).

DynamoDB Streams startar hanteraren med de nya förfrågningarna. För varje förfrågan skickas
de mejl som väntar (`skicka_bekraftelser`), och det användningsfallet ger tillbaka vad som
hände. Hanteraren loggar det (referens och SES-id, aldrig personuppgifter, contracts/mejl.md
Leverans) och gör två saker utöver det:

- Väntar något mejl på ett nytt försök kastas `UtskickKvarstar`, så att strömmen gör om
  anropet (10 gånger, research R6).
- Fick ett mejl status `misslyckat` vid det sista försöket läggs referensen i kön för
  misslyckade utskick. Larmet på kön (T077) mejlar ägaren.

Miljövariabler: DJPIGGVAR_TABELL, DJPIGGVAR_MISSLYCKADE_KO (köns webbadress) och
DJPIGGVAR_VILLKOR_FRAN (datumet bokningsvillkoren gäller från, FR-048, ISO-format).
"""

import os
from datetime import date
from pathlib import Path
from typing import Any

from djpiggvar.foretaget import las_foretagsuppgifter
from djpiggvar.forfragningar import DynamoDbForfragningar, Referens
from djpiggvar.gemensamt.adaptrar.loggning import logga
from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.ingangar.sokvagar import BAS_URL, projektrot
from djpiggvar.prissattning import las_kommunkoppling, las_prisregler
from djpiggvar.utskick.adaptrar.dynamodb_strom import handelser_fran_strom
from djpiggvar.utskick.adaptrar.jinja_mejl import JinjaMejl, Mejlunderlag
from djpiggvar.utskick.adaptrar.ses import SesMejlSandare
from djpiggvar.utskick.adaptrar.sqs_misslyckade import SqsMisslyckade
from djpiggvar.utskick.tillampning.skicka_bekraftelser import (
    Utskicksberoenden,
    Utskicksresultat,
    skicka_bekraftelser,
)

TABELL = "DJPIGGVAR_TABELL"
MISSLYCKADE_KO = "DJPIGGVAR_MISSLYCKADE_KO"
VILLKOR_FRAN = "DJPIGGVAR_VILLKOR_FRAN"


class UtskickKvarstar(RuntimeError):
    """Minst ett mejl väntar på ett nytt försök. Strömmen gör om anropet."""


def _beroenden() -> Utskicksberoenden:
    """Saknas en miljövariabel stoppas hanteraren innan något skickas."""
    rot = projektrot()
    foretag = Path(os.environ.get("DJPIGGVAR_FORETAG", rot / "config" / "foretag.toml"))
    underlag = Mejlunderlag(
        sprak=Sprakfil.las(rot / "content" / "sv" / "ui.toml"),
        foretag=las_foretagsuppgifter(foretag),
        regler=las_prisregler(rot / "config" / "prisregler.toml"),
        kommuner=las_kommunkoppling(rot / "data" / "postnummer.json"),
        bas_url=BAS_URL,
        villkor_galler_fran=date.fromisoformat(os.environ[VILLKOR_FRAN]),
    )
    return Utskicksberoenden(
        arkiv=DynamoDbForfragningar(os.environ[TABELL]),
        byggare=JinjaMejl(rot / "templates", underlag),
        sandare=SesMejlSandare(),
    )


def hantera(strom: dict[str, Any], kontext: object) -> None:
    """Ingången för DynamoDB Streams."""
    del kontext
    beroenden = _beroenden()
    kon = SqsMisslyckade(os.environ[MISSLYCKADE_KO])
    kvar: list[Referens] = []
    for handelse in handelser_fran_strom(strom):
        resultat = skicka_bekraftelser(handelse, beroenden)
        _logga(handelse.referens, resultat)
        for mottagare in resultat.misslyckade:
            kon.rapportera(handelse.referens, mottagare)
        if resultat.kvarstar:
            kvar.append(handelse.referens)
    if kvar:
        raise UtskickKvarstar(", ".join(referens.varde for referens in kvar))


def _logga(referens: Referens, resultat: Utskicksresultat) -> None:
    for skickat in resultat.skickade:
        logga(
            "mejl_skickat",
            referens=referens.varde,
            mottagare=skickat.mottagare,
            ses_id=skickat.ses_id,
        )
    for fel in resultat.sandningsfel:
        logga(
            "mejl_sandningsfel", referens=referens.varde, mottagare=fel.mottagare, orsak=fel.orsak
        )
    for mottagare in resultat.dubbelutskick:
        logga("mejl_dubbelutskick", referens=referens.varde, mottagare=mottagare)
    for mottagare in resultat.misslyckade:
        logga("mejl_misslyckat", referens=referens.varde, mottagare=mottagare)
