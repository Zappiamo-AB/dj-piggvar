"""Kravmatrisens grind: avvikelser och nya luckor fäller den (T290, spec 002 US5 scenario
15–17, FR-019, research R43 punkt 16–19).

Grinden läser specarna och de märkta testerna som `scripts/kravmatris.py` och jämför luckorna,
scenarierna utan test, med de kända luckorna i `config/kravmatris-baslinje.json`. Den fallerar
vid varje avvikelse (ett test med ett scenario som inte finns, eller ett id i namnet som inte
stämmer med märkningen) och vid varje lucka som inte står i baslinjen, och namnger dem. En
lucka i baslinjen som har fått ett test är stängd: grinden säger det och lyckas, men ändrar
aldrig baslinjen själv. FR-krav utan scenario fäller inte grinden.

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
from kravmatris_data import las_specarna, samla_testerna
from tackning import tolken

UPPDATERA = "Uppdatera baslinjen med `make kravmatrisbaslinje` och motivera ändringen i PR:en."


@dataclass(frozen=True)
class Utfallet:
    """Raderna som fäller grinden, och de stängda luckorna."""

    forsamringar: list[str]
    stangda: list[str]


def utfallet(luckor: list[str], kanda: list[str], avvikelser: list[str]) -> Utfallet:
    """Jämför dagens luckor och avvikelser med de kända luckorna."""
    nya = [
        f"Försämring: {lucka} saknar ett märkt test och står inte bland luckorna i {BASLINJEN}."
        for lucka in luckor
        if lucka not in kanda
    ]
    avvikande = [f"Försämring: avvikelse i {rad.strip()}" for rad in avvikelser]
    stangda = [f"Bättre: luckan {lucka} är stängd." for lucka in kanda if lucka not in luckor]
    return Utfallet(avvikande + nya, stangda)


def raderna(resultat: Utfallet, antal_kanda: int) -> list[str]:
    """Det grinden skriver: försämringarna, de stängda luckorna och en sammanfattning."""
    rader = [*resultat.forsamringar, *resultat.stangda]
    if resultat.stangda:
        rader.append(UPPDATERA)
    if not resultat.forsamringar:
        rader.append(
            f"Kravmatrisgrinden: inga avvikelser och inga nya luckor ({antal_kanda} kända luckor)."
        )
    return rader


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
    resultat = utfallet(luckorna(specarna, insamlade.testerna), kanda, avvikelser)
    print("\n".join(raderna(resultat, len(kanda))))
    sys.exit(1 if resultat.forsamringar else 0)


if __name__ == "__main__":
    main()
