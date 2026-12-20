"""Lagret importerar frakt bara under TYPE_CHECKING, vilket inte räknas (R42 punkt 10)."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from matpaket.frakt import boka


def saldo(vara: str) -> int:
    return len(vara)


class Lagret:
    """En publicerad klass med en vanlig metod, en staticmethod och en classmethod (T275)."""

    @classmethod
    def oppna(cls) -> "Lagret":
        return cls()

    @staticmethod
    def hylla(vara: str) -> str:
        return vara.upper()

    def reservera(self, vara: str) -> int:
        return len(vara)
