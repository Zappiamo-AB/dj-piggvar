#!/usr/bin/env bash
# Skapar hemligheten som CloudFront skickar till API:t i headern x-djpiggvar-ursprung
# (T177, research R7). Lambdan svarar 403 på anrop utan den, så att ingen kan gå förbi
# CloudFront och skicka en egen CloudFront-Viewer-Address.
#
# Engångssteg (docs/drift.md) som måste vara gjort innan stackarna driftsätts. Värdet ligger
# i SSM Parameter Store i eu-north-1 och finns aldrig i repot. Skriptet gör inget om
# parametern redan finns. Med --byt får den ett nytt värde, som gäller efter nästa
# driftsättning (CloudFront och Lambdan läser det då).
#
# Användning: AWS_PROFILE=zappiamo scripts/skapa_ursprungshemlighet.sh [--byt]
set -euo pipefail

NAMN="/djpiggvar/ursprungshemlighet"
REGION="eu-north-1"

if [[ "${1:-}" != "--byt" ]] &&
  aws ssm get-parameter --region "$REGION" --name "$NAMN" >/dev/null 2>&1; then
  echo "Parametern $NAMN finns redan. Kör med --byt för ett nytt värde."
  exit 0
fi

# 32 slumpade byte som hex. Värdet skrivs inte ut.
VARDE=$(openssl rand -hex 32)
aws ssm put-parameter --region "$REGION" --name "$NAMN" --type String --overwrite \
  --description "Hemlig header från CloudFront till DJ Piggvars API (T177)" \
  --value "$VARDE" >/dev/null
echo "Sparade ett nytt värde i $NAMN. Driftsätt stackarna så att CloudFront och Lambdan får det."
