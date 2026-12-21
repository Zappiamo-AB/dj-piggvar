"""Ett inskick från formuläret, kontrollerat till formen men ännu inte mottaget (T064).

HTTP-adaptern skapar ett `Inskick`. Användningsfallet `ta_emot` (T069) räknar om priset,
jämför med den visade summan (research R10), kontrollerar honeypot och begränsningar
(research R7) och skapar sedan aggregatet.
"""

from dataclasses import dataclass, replace

from djpiggvar.forfragningar.doman.referens import Referens
from djpiggvar.forfragningar.doman.varden import Eventuppgifter, Forfragningsuppgifter
from djpiggvar.prissattning import Prisforfragan


@dataclass(frozen=True)
class Inskick:
    """Uppgifterna, prisförfrågan att räkna om och fälten som bara används för kontroller."""

    uppgifter: Forfragningsuppgifter
    prisforfragan: Prisforfragan
    visad_summa_inkl_moms: int | None
    """Summan besökaren såg. Jämförs med det omräknade priset, blir aldrig ett pris."""
    prisversion: str | None
    """Prisversionen besökaren såg. Används bara för att jämföra."""
    webbplats: str
    """Honeypot. Är den ifylld är inskicket spam."""
    skicka_igen: Referens | None = None
    """Referensen i frågan om möjlig dubblett som besökaren har svarat ja på (FR-056)."""

    def med_prisforfragan(self, prisforfragan: Prisforfragan) -> "Inskick":
        """Inskicket med en annan prisförfrågan, och eventet ändrat på samma sätt.

        Används när Prissättning har tagit bort tillval för en eventtyp utan tillval (FR-059).
        """
        event = self.uppgifter.event
        nytt_event = Eventuppgifter.fran_prisforfragan(
            prisforfragan,
            adress=event.adress,
            antal_gaster=event.antal_gaster,
            fritext=event.fritext,
        )
        uppgifter = replace(self.uppgifter, event=nytt_event)
        return replace(self, uppgifter=uppgifter, prisforfragan=prisforfragan)
