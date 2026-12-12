"""Uppgifterna i sidans `<head>` (contracts/sajt.md, FR-021)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Meta:
    titel: str
    beskrivning: str
    sokvag: str | None  # None = ingen kanonisk URL och noindex (till exempel 404)
