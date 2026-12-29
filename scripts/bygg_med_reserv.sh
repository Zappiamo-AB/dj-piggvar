#!/usr/bin/env bash
# Bygger sajten för en driftsättning av kod, från den första källan som fungerar (T409, FR-029,
# research R61 punkt 1 och 2):
#
#   sanity  det senaste innehållet från Sanity-projektet i SANITY_PROJEKT_ID. Fungerar när bygget,
#           sajttesterna och Lighthouse går igenom, samma kontroller som i publicera.yml
#   reserv  det senast fungerande innehållet, i filen som arbetsflödet hämtade. Fungerar när bygget
#           och sajttesterna går igenom, så att prestanda aldrig stoppar en brådskande rättelse
#   ingen   inget innehåll fungerar. Skriptet lyckas ändå, så att servern driftsätts
#
# Utan SANITY_PROJEKT_ID byggs ögonblicksbilden, och ett fel i det bygget stoppar driftsättningen.
# Källan skrivs som kallan=<källan> till $GITHUB_OUTPUT.
#
# Felmejlet skickar build/innehallsfel.txt (scripts/publiceringsfel.py). Filen har bara felet i det
# senaste innehållet, som redigeraren kan rätta. Ett fel i reserven syns i körningens logg.
#
# Bygget rensar bilder som innehållet inte använder ur bildcachen. Cachen kopieras därför före
# försöket med sanity och återställs före reserven, som kan ha en bild som är borttagen i Sanity
# (research R61 punkt 4).
#
# Användning: scripts/bygg_med_reserv.sh <filen med reserven>
set -euo pipefail

RESERVEN="$1"
INNEHALLSFELET="build/innehallsfel.txt"
SANITYS_FEL="build/innehallsfel-sanity.txt"
BILDCACHEN="build/bildcachen"
CACHENS_KOPIA="build/bildcachen-kopia"

bygg() {
  uv run python -m djpiggvar.ingangar.bygg --innehall "$@"
}

# Bygger från källan och kör sajttesterna på det som byggdes.
fungerar() {
  bygg "$@" && SAJT_DIST=dist uv run pytest tests/sajt
}

sanity_fungerar() {
  fungerar sanity && scripts/lighthouse.sh
}

reserven_fungerar() {
  [ -f "$RESERVEN" ] && fungerar reserv --reserv "$RESERVEN"
}

# Lägger undan felet i det senaste innehållet medan reserven byggs.
lagg_undan_felet() {
  if [ -f "$INNEHALLSFELET" ]; then mv "$INNEHALLSFELET" "$SANITYS_FEL"; fi
}

lagg_tillbaka_felet() {
  rm -f "$INNEHALLSFELET"
  if [ -f "$SANITYS_FEL" ]; then mv "$SANITYS_FEL" "$INNEHALLSFELET"; fi
}

kopiera_bildcachen() {
  rm -rf "$CACHENS_KOPIA"
  if [ -d "$BILDCACHEN" ]; then cp -R "$BILDCACHEN" "$CACHENS_KOPIA"; fi
}

# Utan kopia fanns ingen cache före försöket med sanity, och då rensades inget som reserven behöver.
aterstall_bildcachen() {
  if [ -d "$CACHENS_KOPIA" ]; then
    rm -rf "$BILDCACHEN"
    mv "$CACHENS_KOPIA" "$BILDCACHEN"
  fi
}

lamna_kallan() {
  echo "kallan=$1" >> "$GITHUB_OUTPUT"
}

# Ett fel från ett tidigare bygge ska inte hamna i felmejlet.
rm -f "$INNEHALLSFELET" "$SANITYS_FEL"

if [ -z "${SANITY_PROJEKT_ID:-}" ]; then
  bygg ogonblicksbild
  lamna_kallan ogonblicksbild
  exit 0
fi

kopiera_bildcachen
if sanity_fungerar; then
  rm -rf "$CACHENS_KOPIA"
  lamna_kallan sanity
  exit 0
fi

echo "::warning::Det senaste innehållet från Sanity fungerar inte. Provar reserven."
lagg_undan_felet
aterstall_bildcachen
if reserven_fungerar; then
  kallan=reserv
else
  kallan=ingen
  echo "::warning::Reserven fungerar inte heller, så bara servern driftsätts."
fi
lagg_tillbaka_felet
lamna_kallan "$kallan"
