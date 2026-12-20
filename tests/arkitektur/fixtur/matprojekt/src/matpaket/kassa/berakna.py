"""Kassan importerar lagrets publicerade modul: kassa -> lager."""

from matpaket.lager import Lagret, saldo


def summa(vara: str) -> int:
    lagret = Lagret.oppna()
    Lagret.hylla(vara)
    return saldo(vara) + lagret.reservera(vara)
