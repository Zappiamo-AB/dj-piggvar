#!/usr/bin/env bash
# Kör Lighthouse på en sida per sidtyp i dist/, i mobilprofilen och med gränserna i
# lighthouserc.json (research R19 punkt 3, R57 punkt 3). Fallerar när en sida är under gränsen.
# publicera.yml och scripts/bygg_med_reserv.sh kör skriptet, så att det senaste innehållet klarar
# samma kontroll i en publicering och i en driftsättning (T409, research R61 punkt 2).
#
# Lighthouse mäter i Playwrights Chromium, som skriptet installerar. DJ-sidan är den första i
# dist/dj/, eftersom DJ:arna kommer och går. Är ingen DJ publicerad mäts bara de andra sidorna.
#
# Användning: scripts/lighthouse.sh
set -euo pipefail

uv run playwright install --with-deps chromium
CHROME_PATH=$(uv run python -c 'from playwright.sync_api import sync_playwright; p = sync_playwright().start(); print(p.chromium.executable_path); p.stop()')
export CHROME_PATH

DJ_SIDAN=$(cd dist && if [ -d dj ]; then find dj -name index.html | sort | head -n 1; fi)
SIDORNA="index.html pris-och-boka/index.html brollop/index.html
  dj-linkoping-och-ostergotland/index.html om-oss/index.html vanliga-fragor/index.html
  utrustning/index.html kontakt/index.html bokningsvillkor/index.html
  integritet/index.html 404.html $DJ_SIDAN"
ADRESSERNA=()
for sida in $SIDORNA; do
  ADRESSERNA+=("--collect.url=http://localhost/$sida")
done
npx --no-install lhci autorun "${ADRESSERNA[@]}"
