"""Ett mejlutskick och dess statusövergångar (T075, data-model §5, ordlistan: Mejlutskick).

```text
vantar ──(SES ok)──> skickat
   └──(sista försöket misslyckades)──> misslyckat
```

`skickat` och `misslyckat` är slutliga. Därför kan ett mejl som redan är skickat inte skickas
igen, och ett omförsök rör bara mejl som fortfarande väntar. En bekräftelse som är
`over_taket` från början väntar aldrig och skickas inte (taket per dygn, FR-059).
"""

from dataclasses import dataclass
from typing import Literal

Mottagare = Literal["dj", "besokare"]
Status = Literal["vantar", "skickat", "misslyckat", "over_taket"]

MAX_FORSOK = 10
"""Antal försök att skicka ett mejl innan det räknas som misslyckat (research R6)."""


class OgiltigStatusovergang(ValueError):
    """Ett mejl som inte väntar går inte att skicka eller markera som misslyckat."""


def ar_sista_forsoket(forsok_hittills: int) -> bool:
    """Sant om nästa försök är det sista."""
    return forsok_hittills + 1 >= MAX_FORSOK


@dataclass(frozen=True)
class Mejlutskick:
    """Ett mejl till DJ Piggvar eller till besökaren, med sin status."""

    mottagare: Mottagare
    status: Status

    @property
    def vantar(self) -> bool:
        return self.status == "vantar"

    def skickat(self) -> "Mejlutskick":
        return self._till("skickat")

    def misslyckat(self) -> "Mejlutskick":
        return self._till("misslyckat")

    def _till(self, status: Status) -> "Mejlutskick":
        if not self.vantar:
            raise OgiltigStatusovergang(f"Mejlet är redan {self.status}, inte {status}.")
        return Mejlutskick(self.mottagare, status)
