"""Kravmatrisens grind: avvikelser och nya luckor fäller den (T290, spec 002 US5 scenario
15–17, 19 och 20, FR-019, research R43 punkt 16–19, 21 och 22, T301, T306).

Grinden läser specarna och de märkta testerna som `scripts/kravmatris.py` och jämför luckorna,
scenarierna utan test, med de kända luckorna i `config/kravmatris-baslinje.json`. Den fallerar
vid varje avvikelse (ett test med ett scenario som inte finns, eller ett id i namnet som inte
stämmer med märkningen) och vid varje lucka som inte står i baslinjen, och namnger dem. En
lucka i baslinjen som har fått ett test är stängd: grinden säger det och lyckas, men ändrar
aldrig baslinjen själv. En lucka vars scenario inte längre finns i specen, till exempel efter en
omnumrering, är inte stängd: grinden skriver att scenariot har försvunnit, lyckas och ber om
baslinjen på nytt (scenario 19, T301). En lucka vars scenario nu kontrolleras för hand är inte
heller stängd: grinden skriver att scenariot kontrolleras för hand, lyckas och ber om baslinjen
på nytt (scenario 20, T306). FR-krav utan scenario fäller inte grinden.

    uv run python scripts/kravmatrisgrind.py [--rot KATALOG]
"""

from __future__ import annotations

import sys
from dataclasses import dataclass

from kravmatris import (
    BASLINJEN,
    avvikelsernas_rader,
    fel_vid_insamlingen,
    las_baslinjen,
    luckorna,
)
from kravmatris_data import Specen, las_specarna, samla_testerna
from tackning import tolken

UPPDATERA = "Uppdatera baslinjen med `make kravmatrisbaslinje` och motivera ändringen i PR:en."


@dataclass(frozen=True)
class Scenarierna:
    """Alla scenarier i specarna och de som kontrolleras för hand, som `<spec> <id>`."""

    alla: set[str]
    manuella: set[str]


@dataclass(frozen=True)
class Utfallet:
    """Raderna som fäller grinden, och raderna om de kända luckor som inte är luckor längre:
    de stängda, de försvunna (scenariot finns inte i specen) och de manuella (scenariot
    kontrolleras för hand)."""

    forsamringar: list[str]
    stangda: list[str]
    forsvunna: list[str]
    manuella: list[str]


def utfallet(
    luckor: list[str], kanda: list[str], avvikelser: list[str], scenarierna: Scenarierna
) -> Utfallet:
    """Jämför dagens luckor och avvikelser med de kända luckorna."""
    nya = [
        f"Försämring: {lucka} saknar ett märkt test och står inte bland luckorna i {BASLINJEN}."
        for lucka in luckor
        if lucka not in kanda
    ]
    avvikande = [f"Försämring: avvikelse i {rad.strip()}" for rad in avvikelser]
    atgardade = [lucka for lucka in kanda if lucka not in luckor]
    automatiska = scenarierna.alla - scenarierna.manuella
    stangda = [f"Bättre: luckan {lucka} är stängd." for lucka in atgardade if lucka in automatiska]
    forsvunna = [
        f"Bättre: scenariot {lucka} har försvunnit ur specen, så luckan finns inte längre."
        for lucka in atgardade
        if lucka not in scenarierna.alla
    ]
    manuella = [
        f"Bättre: scenariot {lucka} kontrolleras för hand, så luckan finns inte längre."
        for lucka in atgardade
        if lucka in scenarierna.manuella
    ]
    return Utfallet(avvikande + nya, stangda, forsvunna, manuella)


def raderna(resultat: Utfallet, antal_kanda: int) -> list[str]:
    """Det grinden skriver: försämringarna, de stängda, försvunna och manuella luckorna och en
    sammanfattning."""
    andrade = [*resultat.stangda, *resultat.forsvunna, *resultat.manuella]
    rader = [*resultat.forsamringar, *andrade]
    if andrade:
        rader.append(UPPDATERA)
    if not resultat.forsamringar:
        rader.append(
            f"Kravmatrisgrinden: inga avvikelser och inga nya luckor ({antal_kanda} kända luckor)."
        )
    return rader


def _scenarierna(specarna: list[Specen]) -> Scenarierna:
    """Alla scenarier i specarna och de manuella, som `<spec> <id>`."""
    alla = [(f"{spec.nummer} {s.id}", s.manuellt) for spec in specarna for s in spec.scenarier]
    return Scenarierna(
        alla={namn for namn, _ in alla}, manuella={namn for namn, manuellt in alla if manuellt}
    )


def main() -> None:
    args = tolken("Jämför kravmatrisens luckor med baslinjen (research R43).").parse_args()
    kanda = las_baslinjen(args.rot)
    if kanda is None:
        raise SystemExit(f"{BASLINJEN} saknas. Skriv den med make kravmatrisbaslinje.")
    specarna = las_specarna(args.rot)
    insamlade = samla_testerna(args.rot)
    if insamlade.fel:
        raise SystemExit(fel_vid_insamlingen(insamlade.fel))
    avvikelser = avvikelsernas_rader(insamlade.testerna, specarna)
    scenarierna = _scenarierna(specarna)
    resultat = utfallet(luckorna(specarna, insamlade.testerna), kanda, avvikelser, scenarierna)
    print("\n".join(raderna(resultat, len(kanda))))
    sys.exit(1 if resultat.forsamringar else 0)


if __name__ == "__main__":
    main()
