"""Täckningsgrinden: den totala täckningen jämförs med baslinjen (T288, spec 002 US5, R43).

Grinden räknar fram den totala täckningen för `make test` och `make sajttest`, med källorna
`src/djpiggvar/` och `scripts/`, och jämför den med `config/tackning-baslinje.json` med en
decimal (research R43 punkt 4). Täckningen från e2e räknas inte. Är totalen lägre fallerar
grinden och skriver båda värdena. Är den högre skriver grinden det, men ändrar aldrig
baslinjen själv. Saknas data för `make test` eller `make sajttest` fallerar grinden med ett
tydligt fel i stället för att jämföra en för låg siffra.

    uv run python scripts/tackningsgrind.py [--rot KATALOG] [--data KATALOG]
"""

from __future__ import annotations

import sys

from tackning import BASLINJEN, Andelen, datakatalogen, grindens_total, las_baslinjen, tolken

UPPDATERA = "Uppdatera baslinjen med `make tackningsbaslinje` och motivera ändringen i PR:en."


def _som_text(procent: float) -> str:
    return f"{procent:.1f} %".replace(".", ",")


def jamfor(total: Andelen, baslinjen: float) -> tuple[bool, str]:
    """Om grinden lyckas, och meningen som säger hur totalen står sig mot baslinjen."""
    varden = f"den totala täckningen är {total.text()} (baslinjen {_som_text(baslinjen)})"
    if total.procent < baslinjen:
        return False, f"Försämring: {varden}. Skriv tester för koden som inte körs."
    if total.procent > baslinjen:
        return True, f"Bättre: {varden}. {UPPDATERA}"
    return True, f"Täckningsgrinden: {varden}, som förut."


def main() -> None:
    args = tolken("Jämför den totala täckningen med baslinjen (research R43).").parse_args()
    baslinjen = las_baslinjen(args.rot).get("total")
    if not isinstance(baslinjen, (int, float)):
        raise SystemExit(f"{BASLINJEN} saknar totalen. Skriv den med make tackningsbaslinje.")
    lyckas, meningen = jamfor(grindens_total(args.rot, datakatalogen(args)), float(baslinjen))
    print(meningen)
    sys.exit(0 if lyckas else 1)


if __name__ == "__main__":
    main()
