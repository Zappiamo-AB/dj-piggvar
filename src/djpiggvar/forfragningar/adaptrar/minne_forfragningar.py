"""Förfrågningsarkivet i minnet, för den lokala servern och tester (T068, research R5).

Följer samma villkor som DynamoDB-adaptern. Ett lås gör att förfrågan och dubblettnyckeln
sparas tillsammans, som i en transaktion. Inget raderas, vilket räcker för en server som
körs en kort stund.
"""

import threading
from dataclasses import replace
from datetime import datetime

from djpiggvar.forfragningar.doman.bokningsforfragan import Bokningsforfragan, Mejlstatus
from djpiggvar.forfragningar.doman.referens import Referens
from djpiggvar.forfragningar.tillampning.portar import (
    Mejlmottagare,
    MojligDubblett,
    ReferensenFinns,
    Sparad,
    Sparresultat,
    Utskicksstatus,
)


class MinnesForfragningar:
    def __init__(self) -> None:
        self._forfragningar: dict[Referens, Bokningsforfragan] = {}
        self._nycklar: dict[str, MojligDubblett] = {}
        self._las = threading.Lock()

    def gallande_dubblett(self, dubblettnyckel: str, nu: datetime) -> MojligDubblett | None:
        with self._las:
            nyckel = self._nycklar.get(dubblettnyckel)
        if nyckel is not None and nyckel.galler_vid(nu):
            return nyckel
        return None

    def spara(
        self,
        forfragan: Bokningsforfragan,
        dubblettnyckel: str,
        skicka_igen: Referens | None,
    ) -> Sparresultat:
        with self._las:
            befintlig = self._nycklar.get(dubblettnyckel)
            if befintlig is not None and not befintlig.far_ersattas(forfragan.skapad, skicka_igen):
                return befintlig
            if forfragan.referens in self._forfragningar:
                return ReferensenFinns()
            self._forfragningar[forfragan.referens] = forfragan
            self._nycklar[dubblettnyckel] = MojligDubblett(forfragan.referens, forfragan.skapad)
        return Sparad()

    def hamta(self, referens: Referens) -> Bokningsforfragan | None:
        with self._las:
            return self._forfragningar.get(referens)

    def utskicksstatus(self, referens: Referens) -> Utskicksstatus | None:
        with self._las:
            forfragan = self._forfragningar.get(referens)
        if forfragan is None:
            return None
        return Utskicksstatus(forfragan.mejl_dj, forfragan.mejl_besokare, forfragan.forsok)

    def satt_mejlstatus(
        self, referens: Referens, mottagare: Mejlmottagare, status: Mejlstatus
    ) -> bool:
        with self._las:
            forfragan = self._forfragningar.get(referens)
            if forfragan is None:
                return False
            nuvarande = forfragan.mejl_dj if mottagare == "dj" else forfragan.mejl_besokare
            if nuvarande != "vantar":
                return False
            if mottagare == "dj":
                self._forfragningar[referens] = replace(forfragan, mejl_dj=status)
            else:
                self._forfragningar[referens] = replace(forfragan, mejl_besokare=status)
        return True

    def oka_forsok(self, referens: Referens) -> int:
        with self._las:
            forfragan = self._forfragningar.get(referens)
            if forfragan is None:
                raise LookupError(f"Förfrågan {referens.varde} finns inte.")
            uppdaterad = replace(forfragan, forsok=forfragan.forsok + 1)
            self._forfragningar[referens] = uppdaterad
        return uppdaterad.forsok
