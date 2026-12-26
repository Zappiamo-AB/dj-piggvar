"""Porten för innehållskällor: ögonblicksbilden i tester och Sanity i drift (research R18)."""

from collections.abc import Mapping
from typing import Protocol

from djpiggvar.innehall.doman.modeller import (
    Bokningsvillkor,
    DjProfil,
    Eventtyp,
    Fakta,
    Fraga,
    Installningar,
    Omrade,
    Sida,
    Tillvalstext,
)


class InnehallsKalla(Protocol):
    def sidor(self) -> Mapping[str, Sida]: ...

    def eventtyper(self) -> Mapping[str, Eventtyp]:
        """Innehållet för varje eventtyp, med eventtypens id som nyckel."""
        ...

    def fragor(self) -> tuple[Fraga, ...]:
        """Alla vanliga frågor, sorterade efter `ordning`."""
        ...

    def omraden(self) -> Mapping[str, Omrade]:
        """Innehållet för varje områdessida, med områdets id som nyckel."""
        ...

    def djar(self) -> tuple[DjProfil, ...]:
        """De publicerade DJ:arna, sorterade efter `ordning` (Om oss, contracts/sajt.md)."""
        ...

    def installningar(self) -> Installningar: ...

    def bokningsvillkor(self) -> Bokningsvillkor: ...

    def tillvalstexter(self) -> Mapping[str, Tillvalstext]:
        """Texten för varje tillval, med tillvalets id som nyckel."""
        ...

    def fakta(self) -> Fakta | None:
        """Verifierbara uppgifter om verksamheten, eller `None` när de saknas (FR-051)."""
        ...
