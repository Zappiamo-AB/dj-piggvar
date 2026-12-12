"""Portar som prissättningen behöver. Adaptrarna i `prissattning.adaptrar` uppfyller dem."""

from typing import Protocol

from djpiggvar.prissattning.doman.kommuner import Kommunkoppling
from djpiggvar.prissattning.doman.regler import Prisregler


class PrisregelKalla(Protocol):
    """Ger de gällande prisreglerna (i dag från config/prisregler.toml)."""

    def prisregler(self) -> Prisregler: ...


class KommunKalla(Protocol):
    """Ger kommunkopplingen (i dag från data/postnummer.json)."""

    def kommunkoppling(self) -> Kommunkoppling: ...
