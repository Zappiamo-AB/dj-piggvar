"""Lambda-hanteraren för mejlutskicket (T076, T244, kompositionsrot, research R6).

DynamoDB Streams startar hanteraren med de nya förfrågningarna. För varje förfrågan skickas
de mejl som väntar (`skicka_bekraftelser`), och det användningsfallet ger tillbaka vad som
hände. Hanteraren loggar det (referens och SES-id, aldrig personuppgifter, contracts/mejl.md
Leverans) och kastar `UtskickKvarstar` så länge något mejl är `vantar` eller `misslyckat`, också
när det sista försöket satte `misslyckat` och när ett senare anrop hittar ett redan misslyckat
mejl. Strömmen gör då om anropet (10 gånger), och därefter lägger dess on-failure-mål posten i
kön för misslyckade utskick. Hanteraren skriver inte till kön själv (research R6 punkt 4).

Konfigurationen läses en gång när Lambdan startar (`starta`). Datumet bokningsvillkoren gäller
från läses ur webbplatsens `/bokningsvillkor.json` när bekräftelsen byggs (research R6 punkt 5).

Miljövariabler: DJPIGGVAR_TABELL och, i teststeget, DJPIGGVAR_DJ_MOTTAGARE (T268).
"""

import os
from functools import cache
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
from djpiggvar.utskick.adaptrar.webbplats_villkor import WebbplatsVillkor
from djpiggvar.utskick.tillampning.portar import VillkorsKalla
from djpiggvar.utskick.tillampning.skicka_bekraftelser import (
    Utskicksberoenden,
    Utskicksresultat,
    skicka_bekraftelser,
)

TABELL = "DJPIGGVAR_TABELL"
DJ_MOTTAGARE = "DJPIGGVAR_DJ_MOTTAGARE"
"""Mottagaren av DJ-mejlet i teststeget (SES-simulatorn, T268). Saknas den går mejlet till
företagets adress."""


class UtskickKvarstar(RuntimeError):
    """Minst ett mejl väntar på ett nytt försök eller har misslyckats. Strömmen gör om anropet."""


def _villkorskalla() -> VillkorsKalla:
    """Platsen att byta ut i tester, så att de slipper nätverk."""
    return WebbplatsVillkor(BAS_URL)


def skapa_byggare(villkor: VillkorsKalla) -> JinjaMejl:
    """Mejlbyggaren med företagets uppgifter, prisreglerna och språkfilen. Delas med den lokala
    servern, som läser villkorsdatumet ur den byggda katalogen."""
    rot = projektrot()
    foretag = Path(os.environ.get("DJPIGGVAR_FORETAG", rot / "config" / "foretag.toml"))
    underlag = Mejlunderlag(
        sprak=Sprakfil.las(rot / "content" / "sv" / "ui.toml"),
        foretag=las_foretagsuppgifter(foretag),
        regler=las_prisregler(rot / "config" / "prisregler.toml"),
        kommuner=las_kommunkoppling(rot / "data" / "postnummer.json"),
        bas_url=BAS_URL,
        villkor=villkor,
        dj_mottagare=os.environ.get(DJ_MOTTAGARE),
    )
    return JinjaMejl(rot / "templates", underlag)


@cache
def starta() -> Utskicksberoenden:
    """Läser konfigurationen en gång. Saknas en miljövariabel stoppas hanteraren direkt."""
    return Utskicksberoenden(
        arkiv=DynamoDbForfragningar(os.environ[TABELL]),
        byggare=skapa_byggare(_villkorskalla()),
        sandare=SesMejlSandare(),
    )


def hantera(strom: dict[str, Any], kontext: object) -> None:
    """Ingången för DynamoDB Streams."""
    del kontext
    beroenden = starta()
    kvar: list[Referens] = []
    for handelse in handelser_fran_strom(strom):
        resultat = skicka_bekraftelser(handelse, beroenden)
        logga_resultat(handelse.referens, resultat)
        if resultat.kvarstar or resultat.misslyckade:
            kvar.append(handelse.referens)
    if kvar:
        raise UtskickKvarstar(", ".join(referens.varde for referens in kvar))


def logga_resultat(referens: Referens, resultat: Utskicksresultat) -> None:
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
