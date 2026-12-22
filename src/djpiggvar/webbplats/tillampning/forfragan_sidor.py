"""Sidorna som API:t svarar med på en förfrågan utan JavaScript (T070, T219, contracts/sajt.md).

Tack-sidan visar referensnumret, och över taket för bekräftelser att ingen bekräftelse kommer
via mejl (FR-059). Sidan för möjlig dubblett frågar om besökaren vill skicka förfrågan också
(FR-056). Knappen "Ja" skickar formuläret igen med alla fält dolda och `skicka_igen` satt till
den första förfrågans referens. Båda sidorna saknar egen URL och har därför `noindex`.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from jinja2 import Environment

from djpiggvar.gemensamt.adaptrar.sprak import Sprakfil
from djpiggvar.webbplats.tillampning import pris_och_boka
from djpiggvar.webbplats.tillampning.meta import Meta

TACK_MALL = "sidor/tack.html.j2"
MOJLIG_DUBBLETT_MALL = "sidor/mojlig_dubblett.html.j2"
SKICKA_IGEN = "skicka_igen"

Faltpar = tuple[str, str]


@dataclass(frozen=True)
class Dubblettfraga:
    """Den första förfrågan och fälten som skickas igen om besökaren svarar ja."""

    referens: str
    klockslag: str
    dolda_falt: tuple[Faltpar, ...]


@dataclass(frozen=True)
class Tack:
    """Kvittot på tack-sidan: referensen och om besökaren får en bekräftelse via mejl."""

    referens: str
    bekraftelse_skickas: bool = True


def rendera_tack(miljo: Environment, sprak: Sprakfil, tack: Tack) -> str:
    return miljo.get_template(TACK_MALL).render(
        meta=_meta(sprak, "tack"), tack=tack, senast_uppdaterad=None
    )


def rendera_mojlig_dubblett(miljo: Environment, sprak: Sprakfil, fraga: Dubblettfraga) -> str:
    return miljo.get_template(MOJLIG_DUBBLETT_MALL).render(
        meta=_meta(sprak, "mojlig_dubblett"),
        fraga=fraga,
        pris_och_boka=pris_och_boka.SOKVAG,
        senast_uppdaterad=None,
    )


def dolda_falt(formular: Mapping[str, object], referens: str) -> tuple[Faltpar, ...]:
    """Formulärets ifyllda fält som par, och sist `skicka_igen` med referensen.

    Ett fält med flera värden, som tillvalen, blir ett par per värde. Tomma fält och ett
    tidigare `skicka_igen` tas inte med.
    """
    ifyllda = [
        (namn, varde) for namn, varde in _alla_par(formular) if namn != SKICKA_IGEN and varde
    ]
    return (*ifyllda, (SKICKA_IGEN, referens))


def _alla_par(formular: Mapping[str, object]) -> list[Faltpar]:
    par: list[Faltpar] = []
    for namn, varde in formular.items():
        varden = varde if isinstance(varde, list) else [varde]
        par.extend((namn, str(enskilt)) for enskilt in varden)
    return par


def _meta(sprak: Sprakfil, sida: str) -> Meta:
    """Titel och beskrivning, utan sökväg: ingen kanonisk URL och `noindex`."""
    return Meta(sprak.text(f"{sida}.titel"), sprak.text(f"{sida}.beskrivning"), None)
