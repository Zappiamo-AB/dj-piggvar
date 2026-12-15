"""Porten för innehållskällor: ögonblicksbilden i tester och Sanity i drift (research R18)."""

from collections.abc import Mapping
from typing import Protocol

from djpiggvar.innehall.doman.modeller import Bokningsvillkor, Installningar, Sida


class InnehallsKalla(Protocol):
    def sidor(self) -> Mapping[str, Sida]: ...

    def installningar(self) -> Installningar: ...

    def bokningsvillkor(self) -> Bokningsvillkor: ...
