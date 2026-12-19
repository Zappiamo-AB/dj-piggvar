"""Lagret importerar frakt bara under TYPE_CHECKING, vilket inte räknas (R42 punkt 10)."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from matpaket.frakt import boka


def saldo(vara: str) -> int:
    return len(vara)
