"""Förfrågningsarkivet i minnet, för den lokala servern och tester (T068, research R5).

Följer samma villkor som DynamoDB-adaptern. Ett lås gör att förfrågan och dubblettnyckeln
sparas tillsammans, som i en transaktion. Inget raderas, vilket räcker för en server som
körs en kort stund.
"""

import threading
from datetime import datetime

from djpiggvar.forfragningar.doman.bokningsforfragan import Bokningsforfragan
from djpiggvar.forfragningar.doman.referens import Referens
from djpiggvar.forfragningar.tillampning.portar import (
    MojligDubblett,
    ReferensenFinns,
    Sparad,
    Sparresultat,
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
