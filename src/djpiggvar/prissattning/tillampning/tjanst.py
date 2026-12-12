"""Användningsfallet "räkna ut ett prisförslag" (US1).

Kontrollerar prisförfrågan och räknar sedan ut prisförslaget. Används av API:t och av
förfrågningarna, som alltid räknar om priset på servern (constitution, regel 3).
"""

from collections.abc import Callable
from datetime import date

from djpiggvar.prissattning.doman.berakna import berakna_prisforslag
from djpiggvar.prissattning.doman.kontroll import kontrollera_forfragan
from djpiggvar.prissattning.doman.modeller import (
    OgiltigPrisforfragan,
    Prisforfragan,
    Prisforslag,
)
from djpiggvar.prissattning.doman.regler import Prisregler
from djpiggvar.prissattning.tillampning.portar import KommunKalla, PrisregelKalla


class Prisberakning:
    def __init__(
        self,
        regler: PrisregelKalla,
        kommuner: KommunKalla,
        idag: Callable[[], date],
    ) -> None:
        """`idag` ger dagens datum i tidszonen Europe/Stockholm."""
        self._regler = regler
        self._kommuner = kommuner
        self._idag = idag

    def prisregler(self) -> Prisregler:
        return self._regler.prisregler()

    def rakna_ut(self, forfragan: Prisforfragan) -> Prisforslag:
        """Prisförslaget för en giltig förfrågan. Kastar OgiltigPrisforfragan med alla fel."""
        regler = self._regler.prisregler()
        kommuner = self._kommuner.kommunkoppling()
        fel = kontrollera_forfragan(regler, kommuner, forfragan, self._idag())
        if fel:
            raise OgiltigPrisforfragan(fel)
        return berakna_prisforslag(regler, kommuner, forfragan)
