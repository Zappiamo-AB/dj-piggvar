"""Frakten importerar kassans publicerade modul: frakt -> kassa (och indirekt lager)."""

from matpaket.kassa import summa


def boka(vara: str) -> int:
    return summa(vara) + 1
