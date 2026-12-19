"""Kassan importerar lagrets publicerade modul: kassa -> lager."""

from matpaket.lager import saldo


def summa(vara: str) -> int:
    return saldo(vara) * 2
